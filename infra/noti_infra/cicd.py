"""Zero-SSH CI/CD construct mirroring the live CodePipeline V2 deployment flow.

Pipeline stages:
1. Source: GitHub (CodeConnections / GitHub App) on branch `main`.
2. Build:  CodeBuild (`buildspec-build.yml`) runs Ruff, pytest, Docker build & ECR push.
3. Deploy: CodeBuild (`buildspec-deploy.yml`) triggers SSM Run Command on EC2 to run
           Alembic migrations, swap container, verify `/health/ready`, or roll back.
"""

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_codebuild as codebuild
from aws_cdk import aws_codepipeline as codepipeline
from aws_cdk import aws_codepipeline_actions as cp_actions
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecr as ecr
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from cdk_nag import NagPackSuppression, NagSuppressions
from constructs import Construct


class CicdConstruct(Construct):
    """CodePipeline V2 (QUEUED) + KMS-encrypted CodeBuild build/deploy + artifact bucket."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        ecr_repo: ecr.IRepository,
        ec2_instance: ec2.IInstance,
        github_owner: str,
        github_repo: str,
        github_branch: str,
        github_connection_arn: str,
    ) -> None:
        super().__init__(scope, construct_id)

        stack = Stack.of(self)

        # Customer-managed KMS key for CodePipeline artifacts and CodeBuild (AwsSolutions-CB4)
        self.kms_key = kms.Key(
            self,
            "CicdEncryptionKey",
            description="KMS key encrypting noti-api CodePipeline artifacts and CodeBuild",
            enable_key_rotation=True,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # KMS-encrypted artifact bucket for CodePipeline stage hand-offs
        self.artifact_bucket = s3.Bucket(
            self,
            "PipelineArtifactBucket",
            encryption=s3.BucketEncryption.KMS,
            encryption_key=self.kms_key,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="ExpireOldPipelineArtifacts",
                    expiration=Duration.days(30),
                )
            ],
        )

        # Bounded CloudWatch LogGroups for CodeBuild (avoids infinite default retention)
        self.build_log_group = logs.LogGroup(
            self,
            "BuildLogGroup",
            retention=logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.DESTROY,
        )
        self.deploy_log_group = logs.LogGroup(
            self,
            "DeployLogGroup",
            retention=logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # Stage 2 project: lint, unit tests, Docker build, ECR push
        self.build_project = codebuild.PipelineProject(
            self,
            "BuildProject",
            description="Lint, test, build Docker image, and push to Amazon ECR",
            build_spec=codebuild.BuildSpec.from_source_filename("buildspec-build.yml"),
            timeout=Duration.minutes(60),
            encryption_key=self.kms_key,
            logging=codebuild.LoggingOptions(
                cloud_watch=codebuild.CloudWatchLoggingOptions(
                    log_group=self.build_log_group
                )
            ),
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_8_0,
                compute_type=codebuild.ComputeType.SMALL,
                privileged=True,
                environment_variables={
                    "ECR_REPOSITORY_URI": codebuild.BuildEnvironmentVariable(
                        value=ecr_repo.repository_uri
                    )
                },
            ),
        )
        ecr_repo.grant_pull_push(self.build_project)

        # Stage 3 project: Zero-SSH deploy via AWS Systems Manager Run Command
        self.deploy_project = codebuild.PipelineProject(
            self,
            "DeployProject",
            description="Zero-SSH deploy to EC2 via SSM Run Command (migrations + swap)",
            build_spec=codebuild.BuildSpec.from_source_filename("buildspec-deploy.yml"),
            timeout=Duration.minutes(60),
            encryption_key=self.kms_key,
            logging=codebuild.LoggingOptions(
                cloud_watch=codebuild.CloudWatchLoggingOptions(
                    log_group=self.deploy_log_group
                )
            ),
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_8_0,
                compute_type=codebuild.ComputeType.SMALL,
                privileged=False,
                environment_variables={
                    "EC2_INSTANCE_ID": codebuild.BuildEnvironmentVariable(
                        value=ec2_instance.instance_id
                    )
                },
            ),
        )

        # Scope SSM permissions strictly to the EC2 host and AWS-RunShellScript
        self.deploy_project.add_to_role_policy(
            iam.PolicyStatement(
                sid="AllowSsmSendCommandToApiHost",
                actions=["ssm:SendCommand"],
                resources=[
                    stack.format_arn(
                        service="ssm",
                        account="",
                        resource="document",
                        resource_name="AWS-RunShellScript",
                    ),
                    stack.format_arn(
                        service="ec2",
                        resource="instance",
                        resource_name=ec2_instance.instance_id,
                    ),
                ],
            )
        )
        self.deploy_project.add_to_role_policy(
            iam.PolicyStatement(
                sid="AllowSsmReadCommandStatus",
                actions=["ssm:GetCommandInvocation"],
                resources=["*"],
            )
        )

        source_output = codepipeline.Artifact("SourceArtifact")
        build_output = codepipeline.Artifact("BuildArtifact")

        # CodePipeline V2 with QUEUED execution mode to prevent concurrent EC2 deploys
        self.pipeline = codepipeline.Pipeline(
            self,
            "Pipeline",
            pipeline_type=codepipeline.PipelineType.V2,
            execution_mode=codepipeline.ExecutionMode.QUEUED,
            artifact_bucket=self.artifact_bucket,
            stages=[
                codepipeline.StageProps(
                    stage_name="Source",
                    actions=[
                        cp_actions.CodeStarConnectionsSourceAction(
                            action_name="GitHub_Source",
                            owner=github_owner,
                            repo=github_repo,
                            branch=github_branch,
                            connection_arn=github_connection_arn,
                            output=source_output,
                        )
                    ],
                ),
                codepipeline.StageProps(
                    stage_name="Build",
                    actions=[
                        cp_actions.CodeBuildAction(
                            action_name="Build_And_Push_ECR",
                            project=self.build_project,
                            input=source_output,
                            outputs=[build_output],
                        )
                    ],
                ),
                codepipeline.StageProps(
                    stage_name="Deploy",
                    actions=[
                        cp_actions.CodeBuildAction(
                            action_name="Deploy_EC2_ZeroSSH",
                            project=self.deploy_project,
                            input=build_output,
                        )
                    ],
                ),
            ],
        )

        # Documented cdk-nag suppressions for CDK-generated CI/CD policies & MVP artifact logs
        NagSuppressions.add_resource_suppressions(
            self.artifact_bucket,
            [
                NagPackSuppression(
                    id="AwsSolutions-S1",
                    reason=(
                        "Ephemeral CodePipeline artifact bucket (30-day TTL, KMS-encrypted, "
                        "SSL-only) omits S3 server access logs to keep MVP storage minimal."
                    ),
                )
            ],
        )
        NagSuppressions.add_resource_suppressions(
            self,
            [
                NagPackSuppression(
                    id="AwsSolutions-IAM5",
                    reason=(
                        "CDK-generated CodePipeline/CodeBuild grants require S3/KMS object "
                        "wildcards scoped to the pipeline artifact bucket, CodeBuild log/report "
                        "groups, and AWS-required '*' for ecr:GetAuthorizationToken and "
                        "ssm:GetCommandInvocation."
                    ),
                )
            ],
            apply_to_children=True,
        )
