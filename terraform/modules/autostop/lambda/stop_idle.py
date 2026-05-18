"""Stop devboxes with sustained low CPU (idle detection)."""
import os
from datetime import datetime, timedelta, timezone

import boto3

ec2 = boto3.client("ec2")
cw = boto3.client("cloudwatch")

TAG_KEY = os.environ.get("TAG_KEY", "DevboxAutoStop")
TAG_VALUE = os.environ.get("TAG_VALUE", "true")
CPU_THRESHOLD = float(os.environ.get("CPU_THRESHOLD", "5.0"))
IDLE_HOURS = int(os.environ.get("IDLE_HOURS", "2"))


def _avg_cpu(instance_id: str) -> float | None:
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=IDLE_HOURS)
    resp = cw.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=start,
        EndTime=end,
        Period=3600,
        Statistics=["Average"],
    )
    dps = resp.get("Datapoints", [])
    if not dps:
        return None
    return sum(dp["Average"] for dp in dps) / len(dps)


def handler(event, context):
    paginator = ec2.get_paginator("describe_instances")
    to_stop = []

    for page in paginator.paginate(
        Filters=[
            {"Name": f"tag:{TAG_KEY}", "Values": [TAG_VALUE]},
            {"Name": "instance-state-name", "Values": ["running"]},
        ]
    ):
        for reservation in page["Reservations"]:
            for instance in reservation["Instances"]:
                iid = instance["InstanceId"]
                avg = _avg_cpu(iid)
                if avg is not None and avg < CPU_THRESHOLD:
                    to_stop.append(iid)

    if not to_stop:
        return {"stopped": 0, "message": "No idle devboxes"}

    ec2.stop_instances(InstanceIds=to_stop)
    return {"stopped": len(to_stop), "instance_ids": to_stop, "reason": "idle"}
