"""Stop running EC2 instances tagged DevboxAutoStop=true (scheduled nightly)."""
import os

import boto3

ec2 = boto3.client("ec2")
TAG_KEY = os.environ.get("TAG_KEY", "DevboxAutoStop")
TAG_VALUE = os.environ.get("TAG_VALUE", "true")


def handler(event, context):
    paginator = ec2.get_paginator("describe_instances")
    to_stop = []

    for page in paginator.paginate(
        Filters=[
            {"Name": f"tag:{TAG_KEY}", "Values": [TAG_VALUE]},
            {"Name": "instance-state-name", "Values": ["running", "pending"]},
        ]
    ):
        for reservation in page["Reservations"]:
            for instance in reservation["Instances"]:
                to_stop.append(instance["InstanceId"])

    if not to_stop:
        return {"stopped": 0, "message": "No devboxes to stop"}

    ec2.stop_instances(InstanceIds=to_stop)
    return {"stopped": len(to_stop), "instance_ids": to_stop}
