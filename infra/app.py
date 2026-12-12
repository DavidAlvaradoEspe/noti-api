#!/usr/bin/env python3
"""AWS CDK entrypoint for the Noti API backend MVP infrastructure."""

import os

import aws_cdk as cdk
from cdk_nag import AwsSolutionsChecks
from noti_infra.stack import NotiMvpStack

app = cdk.App()

NotiMvpStack(
    app,
    "NotiMvpStack",
    description="AWS CDK backend stack mirroring the live noti-api MVP deployment",
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION", "us-east-1"),
    ),
)

# Enforce AWS Solutions compliance checks at synth time (`cdk synth --strict`)
cdk.Aspects.of(app).add(AwsSolutionsChecks(verbose=True))

app.synth()
