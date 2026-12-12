"""Network construct for the live Noti API MVP architecture.

Provisions a dedicated VPC with zero NAT Gateways ($0 NAT cost):
- Public subnets (2 AZs) hosting the EC2 FastAPI + Nginx host.
- Private isolated subnets (2 AZs) hosting the private RDS PostgreSQL 18 instance.
- VPC Flow Logs to CloudWatch Logs (7-day retention) for network auditing.
- Security Group chaining: HTTP/HTTPS only on EC2 (Zero-SSH), TCP 5432 on RDS
  strictly from the EC2 Security Group.
"""

from aws_cdk import RemovalPolicy
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_logs as logs
from cdk_nag import NagPackSuppression, NagSuppressions
from constructs import Construct


class NetworkConstruct(Construct):
    """VPC, Flow Logs, and chained Security Groups for the Noti API MVP."""

    def __init__(self, scope: Construct, construct_id: str) -> None:
        super().__init__(scope, construct_id)

        self.vpc = ec2.Vpc(
            self,
            "Vpc",
            ip_addresses=ec2.IpAddresses.cidr("10.0.0.0/16"),
            max_azs=2,
            nat_gateways=0,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="PrivateData",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24,
                ),
            ],
        )

        # VPC Flow Logs with bounded retention (AwsSolutions-VPC7)
        self.flow_log_group = logs.LogGroup(
            self,
            "VpcFlowLogGroup",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY,
        )
        self.vpc.add_flow_log(
            "FlowLog",
            destination=ec2.FlowLogDestination.to_cloud_watch_logs(self.flow_log_group),
            traffic_type=ec2.FlowLogTrafficType.REJECT,
        )

        # Zero-SSH Security Group: only HTTP (80) and HTTPS (443) for Nginx / Cloudflare
        self.ec2_sg = ec2.SecurityGroup(
            self,
            "Ec2SecurityGroup",
            vpc=self.vpc,
            description="Public HTTPS/HTTP access for noti-api reverse proxy (Zero-SSH)",
            allow_all_outbound=True,
        )
        self.ec2_sg.add_ingress_rule(
            peer=ec2.Peer.any_ipv4(),
            connection=ec2.Port.tcp(80),
            description="Allow HTTP (reverse proxy / HTTPS redirect)",
        )
        self.ec2_sg.add_ingress_rule(
            peer=ec2.Peer.any_ipv4(),
            connection=ec2.Port.tcp(443),
            description="Allow HTTPS traffic (Cloudflare Full Strict TLS)",
        )

        NagSuppressions.add_resource_suppressions(
            self.ec2_sg,
            [
                NagPackSuppression(
                    id="AwsSolutions-EC23",
                    reason=(
                        "EC2 hosts the public Nginx reverse proxy for api.mysitepage.me "
                        "and intentionally opens only TCP 80 and 443 (Zero-SSH; port 22 "
                        "is never exposed). Production proposal places WAF + ALB in front."
                    ),
                )
            ],
        )

        # Database Security Group: PostgreSQL 5432 strictly from the EC2 Security Group
        self.rds_sg = ec2.SecurityGroup(
            self,
            "RdsSecurityGroup",
            vpc=self.vpc,
            description="PostgreSQL access only from noti-api EC2",
            allow_all_outbound=False,
        )
        self.rds_sg.add_ingress_rule(
            peer=self.ec2_sg,
            connection=ec2.Port.tcp(5432),
            description="Allow PostgreSQL from noti-api EC2 Security Group only",
        )
