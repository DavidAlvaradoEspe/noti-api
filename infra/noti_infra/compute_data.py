"""Compute, container registry, and database construct for the Noti API MVP.

Mirrors the live single-AZ MVP backend deployment:
- Amazon ECR repository with IMMUTABLE tags and lifecycle cleanup.
- Private Amazon RDS PostgreSQL 18.3 (db.t4g.micro, Single-AZ, encrypted, Secrets Manager).
- EC2 t3.micro (Amazon Linux 2023, 20 GB encrypted gp3, IMDSv2 enforced, Zero-SSH).
- Least-privilege EC2 IAM role (SSM + ECR grant_pull + RDS secret read + scoped SES).
- Automated host bootstrap configuring Nginx reverse proxy (127.0.0.1:8000) and
  generating `/home/ec2-user/noti-api/.env` securely from AWS Secrets Manager.
"""

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecr as ecr
from aws_cdk import aws_iam as iam
from aws_cdk import aws_rds as rds
from cdk_nag import NagPackSuppression, NagSuppressions
from constructs import Construct


class ComputeDataConstruct(Construct):
    """ECR repository, private RDS PostgreSQL 18.3, EC2 API host, and IAM role."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        vpc: ec2.IVpc,
        ec2_sg: ec2.ISecurityGroup,
        rds_sg: ec2.ISecurityGroup,
        ses_sender_email: str,
        cors_allowed_origins: str,
    ) -> None:
        super().__init__(scope, construct_id)

        stack = Stack.of(self)

        # Immutable ECR repository for FastAPI container images (CDK-generated name)
        self.ecr_repo = ecr.Repository(
            self,
            "EcrRepository",
            image_tag_mutability=ecr.TagMutability.IMMUTABLE,
            image_scan_on_push=True,
            removal_policy=RemovalPolicy.RETAIN,
            lifecycle_rules=[
                ecr.LifecycleRule(
                    description="Keep only the 10 most recent container images",
                    max_image_count=10,
                )
            ],
        )

        # Private Amazon RDS PostgreSQL 18.3 (Single-AZ MVP, auto-generated secret)
        self.db_instance = rds.DatabaseInstance(
            self,
            "PostgresDatabase",
            engine=rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.VER_18_3
            ),
            instance_type=ec2.InstanceType.of(
                ec2.InstanceClass.T4G, ec2.InstanceSize.MICRO
            ),
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
            ),
            security_groups=[rds_sg],
            credentials=rds.Credentials.from_generated_secret(
                "noti",
                exclude_characters='"@/\\:?#%',
            ),
            database_name="noti",
            port=5432,
            multi_az=False,
            publicly_accessible=False,
            allocated_storage=20,
            max_allocated_storage=1000,
            storage_type=rds.StorageType.GP2,
            storage_encrypted=True,
            backup_retention=Duration.days(1),
            deletion_protection=False,
            removal_policy=RemovalPolicy.SNAPSHOT,
        )

        # Least-privilege EC2 IAM role (Zero-SSH via SSM, grant_pull ECR, scoped SES)
        self.ec2_role = iam.Role(
            self,
            "Ec2Role",
            assumed_by=iam.ServicePrincipal("ec2.amazonaws.com"),
            description="Least-privilege role for noti-api EC2 (SSM, ECR pull, SES, RDS secret)",
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "AmazonSSMManagedInstanceCore"
                )
            ],
            inline_policies={
                "NotiApiSesSendEmail": iam.PolicyDocument(
                    statements=[
                        iam.PolicyStatement(
                            sid="AllowSendEmailFromVerifiedSender",
                            actions=["ses:SendEmail"],
                            resources=[
                                stack.format_arn(
                                    service="ses",
                                    resource="identity",
                                    resource_name="*",
                                ),
                                stack.format_arn(
                                    service="ses",
                                    resource="configuration-set",
                                    resource_name="*",
                                ),
                            ],
                            conditions={
                                "StringEquals": {"ses:FromAddress": ses_sender_email}
                            },
                        )
                    ]
                ),
            },
        )
        self.ecr_repo.grant_pull(self.ec2_role)
        if self.db_instance.secret is not None:
            self.db_instance.secret.grant_read(self.ec2_role)

        # Bootstrap Docker, Nginx reverse proxy (-> 127.0.0.1:8000), and secure .env
        secret_arn = (
            self.db_instance.secret.secret_arn if self.db_instance.secret else ""
        )
        db_host = self.db_instance.db_instance_endpoint_address

        user_data = ec2.UserData.for_linux()
        user_data.add_commands(
            "set -euo pipefail",
            "dnf update -y",
            "dnf install -y docker nginx jq openssl",
            "usermod -aG docker ec2-user",
            "mkdir -p /home/ec2-user/noti-api /etc/ssl/noti-api",
            "chown -R ec2-user:ec2-user /home/ec2-user/noti-api",
            # Generate placeholder origin TLS cert until replaced with Cloudflare Origin Cert
            "if [ ! -f /etc/ssl/noti-api/origin.pem ]; then",
            "  umask 077",
            "  openssl req -x509 -nodes -newkey rsa:2048 -days 30 "
            '-subj "/CN=api.mysitepage.me" '
            "-keyout /etc/ssl/noti-api/origin.key "
            "-out /etc/ssl/noti-api/origin.pem",
            "  chmod 600 /etc/ssl/noti-api/origin.key",
            "fi",
            # Replace AL2023 nginx.conf to avoid packaged inline port-80 default_server collision
            "cat <<'EOF' > /etc/nginx/nginx.conf",
            "user nginx;",
            "worker_processes auto;",
            "error_log /var/log/nginx/error.log notice;",
            "pid /run/nginx.pid;",
            "events {",
            "    worker_connections 1024;",
            "}",
            "http {",
            "    include /etc/nginx/mime.types;",
            "    default_type application/octet-stream;",
            "    sendfile on;",
            "    keepalive_timeout 65;",
            "    include /etc/nginx/conf.d/*.conf;",
            "}",
            "EOF",
            "rm -f /etc/nginx/conf.d/default.conf",
            # Nginx: redirect HTTP 80 -> HTTPS 443 (no cleartext credentials),
            # rate-limit auth endpoints at 5 req/min honoring CF-Connecting-IP
            "cat <<'EOF' > /etc/nginx/conf.d/noti-api.conf",
            "map $http_cf_connecting_ip $noti_client_ip {",
            "    default $http_cf_connecting_ip;",
            '    ""      $binary_remote_addr;',
            "}",
            "limit_req_zone $noti_client_ip zone=noti_auth:10m rate=5r/m;",
            "limit_req_status 429;",
            "",
            "server {",
            "    listen 80 default_server;",
            "    listen [::]:80 default_server;",
            "    server_name _;",
            "    return 301 https://$host$request_uri;",
            "}",
            "",
            "server {",
            "    listen 443 ssl default_server;",
            "    listen [::]:443 ssl default_server;",
            "    server_name _;",
            "",
            "    ssl_certificate /etc/ssl/noti-api/origin.pem;",
            "    ssl_certificate_key /etc/ssl/noti-api/origin.key;",
            "    ssl_protocols TLSv1.2 TLSv1.3;",
            "",
            "    location ~ ^/v1/auth(/(login|token|register))?/?$ {",
            "        limit_req zone=noti_auth burst=5 nodelay;",
            "        proxy_pass http://127.0.0.1:8000;",
            "        proxy_http_version 1.1;",
            "        proxy_set_header Host $host;",
            "        proxy_set_header X-Real-IP $remote_addr;",
            "        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;",
            "        proxy_set_header X-Forwarded-Proto https;",
            "    }",
            "",
            "    location / {",
            "        proxy_pass http://127.0.0.1:8000;",
            "        proxy_http_version 1.1;",
            "        proxy_set_header Host $host;",
            "        proxy_set_header X-Real-IP $remote_addr;",
            "        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;",
            "        proxy_set_header X-Forwarded-Proto https;",
            "    }",
            "}",
            "EOF",
            "nginx -t",
            "systemctl enable --now docker nginx",
            # Provision /home/ec2-user/noti-api/.env securely from Secrets Manager
            "ENV_FILE=/home/ec2-user/noti-api/.env",
            'if [ ! -f "$ENV_FILE" ]; then',
            "  umask 077",
            f'  SECRET_JSON=$(aws secretsmanager get-secret-value --region "{stack.region}" '
            f'--secret-id "{secret_arn}" --query SecretString --output text)',
            '  DB_USER=$(printf "%s" "$SECRET_JSON" | jq -r .username)',
            '  DB_PASS=$(printf "%s" "$SECRET_JSON" | jq -r .password '
            "| python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.stdin.read().strip(), safe=\"\"))')",
            "  APP_SECRET_KEY=$(openssl rand -hex 32)",
            '  cat <<EOF > "$ENV_FILE"',
            "SECRET_KEY=${APP_SECRET_KEY}",
            "ALGORITHM=HS256",
            "ACCESS_TOKEN_EXPIRE_MINUTES=30",
            f"DATABASE_URL=postgresql+asyncpg://${{DB_USER}}:${{DB_PASS}}@{db_host}:5432/noti",
            f"SES_FROM_EMAIL={ses_sender_email}",
            f"AWS_REGION={stack.region}",
            f"CORS_ALLOWED_ORIGINS={cors_allowed_origins}",
            "EOF",
            '  chown ec2-user:ec2-user "$ENV_FILE"',
            '  chmod 600 "$ENV_FILE"',
            "fi",
        )

        self.ec2_instance = ec2.Instance(
            self,
            "ApiHost",
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            security_group=ec2_sg,
            role=self.ec2_role,
            instance_type=ec2.InstanceType.of(
                ec2.InstanceClass.T3, ec2.InstanceSize.MICRO
            ),
            machine_image=ec2.MachineImage.latest_amazon_linux2023(
                cpu_type=ec2.AmazonLinuxCpuType.X86_64
            ),
            require_imdsv2=True,
            user_data=user_data,
            block_devices=[
                ec2.BlockDevice(
                    device_name="/dev/xvda",
                    volume=ec2.BlockDeviceVolume.ebs(
                        volume_size=20,
                        volume_type=ec2.EbsDeviceVolumeType.GP3,
                        encrypted=True,
                        delete_on_termination=True,
                    ),
                )
            ],
        )
        # Ensure RDS instance and Secrets Manager secret exist before EC2 bootstraps .env
        self.ec2_instance.node.add_dependency(self.db_instance)

        # Documented cdk-nag suppressions for intentional MVP trade-offs & AWS wildcards
        NagSuppressions.add_resource_suppressions(
            self.ec2_role,
            [
                NagPackSuppression(
                    id="AwsSolutions-IAM4",
                    applies_to=[
                        "Policy::arn:<AWS::Partition>:iam::aws:policy/AmazonSSMManagedInstanceCore"
                    ],
                    reason=(
                        "AWS-recommended managed policy required for Zero-SSH "
                        "Systems Manager Session Manager and Run Command deployments."
                    ),
                ),
                NagPackSuppression(
                    id="AwsSolutions-IAM5",
                    applies_to=[
                        f"Resource::arn:<AWS::Partition>:ses:{stack.region}:{stack.account}:identity/*",
                        f"Resource::arn:<AWS::Partition>:ses:{stack.region}:{stack.account}:configuration-set/*",
                    ],
                    reason=(
                        "SES SendEmail requires identity and configuration-set ARNs; "
                        "restricted strictly via StringEquals condition on ses:FromAddress."
                    ),
                ),
            ],
        )
        NagSuppressions.add_resource_suppressions(
            self.ec2_role,
            [
                NagPackSuppression(
                    id="AwsSolutions-IAM5",
                    applies_to=["Resource::*"],
                    reason=(
                        "ecr:GetAuthorizationToken does not support resource-level "
                        "scoping in AWS IAM; image pulls are scoped to this ECR repo."
                    ),
                )
            ],
            apply_to_children=True,
        )
        NagSuppressions.add_resource_suppressions(
            self.ec2_instance,
            [
                NagPackSuppression(
                    id="AwsSolutions-EC28",
                    reason=(
                        "Detailed 1-minute CloudWatch monitoring omitted to minimize "
                        "MVP cost; standard 5-minute EC2 metrics are enabled."
                    ),
                ),
                NagPackSuppression(
                    id="AwsSolutions-EC29",
                    reason=(
                        "Single-AZ MVP EC2 host intentionally omits termination "
                        "protection so demo environments can be torn down cleanly."
                    ),
                ),
            ],
        )
        NagSuppressions.add_resource_suppressions(
            self.db_instance,
            [
                NagPackSuppression(
                    id="AwsSolutions-RDS3",
                    reason=(
                        "Single-AZ RDS mirrors the live low-cost MVP deployment; "
                        "Multi-AZ Standby is specified in the production proposal."
                    ),
                ),
                NagPackSuppression(
                    id="AwsSolutions-RDS10",
                    reason=(
                        "Deletion protection disabled for MVP demo teardown; "
                        "RemovalPolicy.SNAPSHOT preserves data on stack deletion."
                    ),
                ),
                NagPackSuppression(
                    id="AwsSolutions-RDS11",
                    reason=(
                        "RDS is in PRIVATE_ISOLATED subnets with PubliclyAccessible=False "
                        "and SG-chained to EC2 only; standard port 5432 matches live MVP."
                    ),
                ),
                NagPackSuppression(
                    id="AwsSolutions-SMG4",
                    reason=(
                        "Automatic secret rotation omitted on single-host MVP to avoid "
                        "extra Lambda + VPC networking cost; enabled in production proposal."
                    ),
                ),
            ],
            apply_to_children=True,
        )
