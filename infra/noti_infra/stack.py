"""Main AWS CDK stack mirroring the live Noti API backend MVP deployment."""

from aws_cdk import CfnOutput, CfnParameter, Stack, Tags
from cdk_nag import NagPackSuppression, NagSuppressions
from constructs import Construct

from noti_infra.cicd import CicdConstruct
from noti_infra.compute_data import ComputeDataConstruct
from noti_infra.network import NetworkConstruct


class NotiMvpStack(Stack):
    """Backend-only Single-AZ AWS MVP stack for `noti-api`."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs: object) -> None:
        super().__init__(scope, construct_id, **kwargs)

        github_owner = self.node.try_get_context("github_owner") or "DavidAlvaradoEspe"
        github_repo = self.node.try_get_context("github_repo") or "noti-api"
        github_branch = self.node.try_get_context("github_branch") or "main"
        ses_sender_email = (
            self.node.try_get_context("ses_sender_email") or "noreply@mysitepage.me"
        )
        cors_allowed_origins = (
            self.node.try_get_context("cors_allowed_origins") or "https://mysitepage.me"
        )

        # Parameterized so no real AWS CodeConnections ARN is hardcoded in Git
        github_connection_param = CfnParameter(
            self,
            "GitHubConnectionArn",
            type="String",
            default=(
                "arn:aws:codeconnections:us-east-1:123456789012:"
                "connection/replace-with-your-connection-id"
            ),
            description="ARN of the AWS CodeConnections GitHub App connection",
        )

        self.network = NetworkConstruct(self, "Network")

        self.compute_data = ComputeDataConstruct(
            self,
            "ComputeData",
            vpc=self.network.vpc,
            ec2_sg=self.network.ec2_sg,
            rds_sg=self.network.rds_sg,
            ses_sender_email=ses_sender_email,
            cors_allowed_origins=cors_allowed_origins,
        )

        self.cicd = CicdConstruct(
            self,
            "Cicd",
            ecr_repo=self.compute_data.ecr_repo,
            ec2_instance=self.compute_data.ec2_instance,
            github_owner=github_owner,
            github_repo=github_repo,
            github_branch=github_branch,
            github_connection_arn=github_connection_param.value_as_string,
        )

        # Suppress cdk-nag on CDK's internal S3 autoDeleteObjects custom resource Lambda
        NagSuppressions.add_stack_suppressions(
            self,
            [
                NagPackSuppression(
                    id="AwsSolutions-IAM4",
                    applies_to=[
                        "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
                    ],
                    reason=(
                        "Managed by AWS CDK Custom::S3AutoDeleteObjects provider "
                        "for cleaning up ephemeral CodePipeline artifacts on stack destroy."
                    ),
                ),
            ],
        )

        # Standard resource tagging across the entire stack
        Tags.of(self).add("Project", "noti-api")
        Tags.of(self).add("Environment", "mvp")
        Tags.of(self).add("ManagedBy", "aws-cdk")

        # Key stack outputs
        CfnOutput(
            self,
            "Ec2InstanceId",
            value=self.compute_data.ec2_instance.instance_id,
            description="EC2 instance ID hosting noti-api + Nginx",
        )
        CfnOutput(
            self,
            "Ec2PublicIp",
            value=self.compute_data.ec2_instance.instance_public_ip,
            description="Public IPv4 of the EC2 host (point api.mysitepage.me here)",
        )
        CfnOutput(
            self,
            "RdsEndpoint",
            value=self.compute_data.db_instance.db_instance_endpoint_address,
            description="Private RDS PostgreSQL 18.3 endpoint hostname",
        )
        if self.compute_data.db_instance.secret is not None:
            CfnOutput(
                self,
                "RdsSecretArn",
                value=self.compute_data.db_instance.secret.secret_arn,
                description="Secrets Manager ARN holding generated RDS credentials",
            )
        CfnOutput(
            self,
            "EcrRepositoryUri",
            value=self.compute_data.ecr_repo.repository_uri,
            description="Amazon ECR repository URI for noti-api images",
        )
        CfnOutput(
            self,
            "CodePipelineName",
            value=self.cicd.pipeline.pipeline_name,
            description="AWS CodePipeline V2 name for Zero-SSH deployments",
        )
