"""CDK assertion and cdk-nag compliance tests for NotiMvpStack (backend-only)."""

import json

import aws_cdk as cdk
from aws_cdk import assertions
from aws_cdk.assertions import Annotations, Match
from cdk_nag import AwsSolutionsChecks
from noti_infra.stack import NotiMvpStack


def _synth_stack() -> tuple[NotiMvpStack, assertions.Template]:
    app = cdk.App()
    stack = NotiMvpStack(
        app,
        "TestNotiMvpStack",
        env=cdk.Environment(account="123456789012", region="us-east-1"),
    )
    cdk.Aspects.of(app).add(AwsSolutionsChecks(verbose=True))
    return stack, assertions.Template.from_stack(stack)


def test_no_unsuppressed_cdk_nag_errors_or_warnings() -> None:
    stack, _ = _synth_stack()
    ann = Annotations.from_stack(stack)
    errors = ann.find_error("*", Match.string_like_regexp("AwsSolutions-.*"))
    warnings = ann.find_warning("*", Match.string_like_regexp("AwsSolutions-.*"))
    assert errors == [], (
        f"Unsuppressed cdk-nag errors: {[e.entry.data for e in errors]}"
    )
    assert warnings == [], (
        f"Unsuppressed cdk-nag warnings: {[w.entry.data for w in warnings]}"
    )


def test_vpc_has_zero_nat_gateways_four_subnets_and_flow_logs() -> None:
    _, template = _synth_stack()
    template.resource_count_is("AWS::EC2::VPC", 1)
    template.resource_count_is("AWS::EC2::NatGateway", 0)
    template.resource_count_is("AWS::EC2::Subnet", 4)
    template.resource_count_is("AWS::EC2::FlowLog", 1)
    # Backend-only stack must not provision CloudFront frontend resources
    template.resource_count_is("AWS::CloudFront::Distribution", 0)


def test_ec2_security_group_is_zero_ssh() -> None:
    _, template = _synth_stack()
    sgs = template.find_resources(
        "AWS::EC2::SecurityGroup",
        {
            "Properties": {
                "GroupDescription": (
                    "Public HTTPS/HTTP access for noti-api reverse proxy (Zero-SSH)"
                )
            }
        },
    )
    assert len(sgs) == 1
    sg_props = next(iter(sgs.values()))["Properties"]
    ingress_ports = {rule["FromPort"] for rule in sg_props["SecurityGroupIngress"]}
    assert ingress_ports == {80, 443}
    assert 22 not in ingress_ports


def test_ec2_instance_has_imdsv2_encrypted_gp3_nginx_and_env_bootstrap() -> None:
    _, template = _synth_stack()
    template.has_resource_properties(
        "AWS::EC2::Instance",
        {
            "InstanceType": "t3.micro",
            "BlockDeviceMappings": Match.array_with(
                [
                    Match.object_like(
                        {
                            "DeviceName": "/dev/xvda",
                            "Ebs": {
                                "VolumeSize": 20,
                                "VolumeType": "gp3",
                                "Encrypted": True,
                            },
                        }
                    )
                ]
            ),
        },
    )
    template.has_resource_properties(
        "AWS::EC2::LaunchTemplate",
        {
            "LaunchTemplateData": {
                "MetadataOptions": {"HttpTokens": "required"},
            }
        },
    )
    instances = template.find_resources("AWS::EC2::Instance")
    user_data_blob = json.dumps(
        next(iter(instances.values()))["Properties"]["UserData"]
    )
    assert "return 301 https://$host$request_uri;" in user_data_blob
    assert "listen 443 ssl default_server;" in user_data_blob
    assert "rate=5r/m;" in user_data_blob
    assert "http_cf_connecting_ip" in user_data_blob
    assert "location ~ ^/v1/auth(/(login|token|register))?/?$" in user_data_blob
    assert "proxy_pass http://127.0.0.1:8000;" in user_data_blob
    assert "/home/ec2-user/noti-api/.env" in user_data_blob
    assert "secretsmanager get-secret-value" in user_data_blob


def test_rds_postgres_18_is_private_encrypted_and_single_az() -> None:
    _, template = _synth_stack()
    template.has_resource_properties(
        "AWS::RDS::DBInstance",
        {
            "DBInstanceClass": "db.t4g.micro",
            "Engine": "postgres",
            "EngineVersion": "18.3",
            "MultiAZ": False,
            "PubliclyAccessible": False,
            "StorageEncrypted": True,
            "AllocatedStorage": "20",
            "MaxAllocatedStorage": 1000,
            "BackupRetentionPeriod": 1,
        },
    )


def test_rds_security_group_allows_postgres_only_from_ec2_sg() -> None:
    _, template = _synth_stack()
    template.has_resource_properties(
        "AWS::EC2::SecurityGroupIngress",
        {
            "IpProtocol": "tcp",
            "FromPort": 5432,
            "ToPort": 5432,
            "SourceSecurityGroupId": Match.any_value(),
        },
    )


def test_ecr_repository_enforces_immutable_tags_and_scan_on_push() -> None:
    _, template = _synth_stack()
    template.has_resource_properties(
        "AWS::ECR::Repository",
        {
            "ImageTagMutability": "IMMUTABLE",
            "ImageScanningConfiguration": {"ScanOnPush": True},
        },
    )


def test_codepipeline_v2_queued_with_kms_and_bounded_codebuild_logs() -> None:
    _, template = _synth_stack()
    template.has_resource_properties(
        "AWS::CodePipeline::Pipeline",
        {
            "PipelineType": "V2",
            "ExecutionMode": "QUEUED",
            "Stages": [
                Match.object_like({"Name": "Source"}),
                Match.object_like({"Name": "Build"}),
                Match.object_like({"Name": "Deploy"}),
            ],
        },
    )
    template.resource_count_is("AWS::KMS::Key", 1)
    # 1 VPC Flow LogGroup (7 days) + 2 CodeBuild LogGroups (30 days)
    template.resource_count_is("AWS::Logs::LogGroup", 3)
    template.has_resource_properties(
        "AWS::Logs::LogGroup",
        {"RetentionInDays": 30},
    )
