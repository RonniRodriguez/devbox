from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .config import PLATFORM_TERRAFORM_DIR, TERRAFORM_DIR, DevboxState, get_golden_ami_id


class DevboxError(Exception):
    pass


def _run(cmd: list[str], cwd: Path | None = None, capture: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, cwd=cwd, capture_output=capture, text=True)
    if result.returncode != 0:
        stderr = result.stderr.strip() if result.stderr else "unknown error"
        raise DevboxError(f"Command failed: {' '.join(cmd)}\n{stderr}")
    return result


def check_aws_credentials() -> None:
    _run(["aws", "sts", "get-caller-identity"])


def terraform_apply(devbox: DevboxState, public_key_path: Path) -> dict:
    public_key = public_key_path.read_text().strip()
    tfvars_data: dict = {
        "devbox_id": devbox.devbox_id,
        "engineer_name": devbox.engineer,
        "aws_region": devbox.region,
        "instance_type": devbox.instance_type,
        "public_key": public_key,
        "use_golden_ami": devbox.use_golden_ami,
        "enable_auto_stop": devbox.enable_auto_stop,
    }
    if devbox.use_golden_ami:
        golden_id = get_golden_ami_id()
        if not golden_id:
            raise DevboxError("Golden AMI not found. Run: devbox ami build")
        tfvars_data["devbox_ami_id"] = golden_id
    tfvars = TERRAFORM_DIR / f"devbox-{devbox.devbox_id}.auto.tfvars.json"
    tfvars.write_text(json.dumps(tfvars_data))

    _run(["terraform", "init", "-input=false"], cwd=TERRAFORM_DIR)
    _run(
        [
            "terraform",
            "apply",
            "-auto-approve",
            "-input=false",
            f"-var-file={tfvars.name}",
            "-state",
            f"devbox-{devbox.devbox_id}.tfstate",
        ],
        cwd=TERRAFORM_DIR,
    )

    result = _run(
        [
            "terraform",
            "output",
            "-json",
            "-state",
            f"devbox-{devbox.devbox_id}.tfstate",
        ],
        cwd=TERRAFORM_DIR,
    )
    outputs = json.loads(result.stdout)
    return {k: v["value"] for k, v in outputs.items()}


def terraform_destroy(devbox_id: str) -> None:
    state_file = f"devbox-{devbox_id}.tfstate"
    if not (TERRAFORM_DIR / state_file).exists():
        return
    _run(
        ["terraform", "destroy", "-auto-approve", "-input=false", "-state", state_file],
        cwd=TERRAFORM_DIR,
    )


def ec2_start(instance_id: str, region: str) -> None:
    _run(["aws", "ec2", "start-instances", "--instance-ids", instance_id, "--region", region])


def ec2_stop(instance_id: str, region: str) -> None:
    _run(["aws", "ec2", "stop-instances", "--instance-ids", instance_id, "--region", region])


def ec2_status(instance_id: str, region: str) -> str:
    result = _run(
        [
            "aws",
            "ec2",
            "describe-instances",
            "--instance-ids",
            instance_id,
            "--region",
            region,
            "--query",
            "Reservations[0].Instances[0].State.Name",
            "--output",
            "text",
        ]
    )
    return result.stdout.strip()


def platform_deploy(region: str = "us-west-2") -> dict:
    """Deploy shared platform: auto-stop Lambdas + DynamoDB."""
    _run(["terraform", "init", "-input=false"], cwd=PLATFORM_TERRAFORM_DIR)
    _run(
        [
            "terraform",
            "apply",
            "-auto-approve",
            "-input=false",
            f"-var=aws_region={region}",
        ],
        cwd=PLATFORM_TERRAFORM_DIR,
    )
    result = _run(["terraform", "output", "-json"], cwd=PLATFORM_TERRAFORM_DIR)
    return {k: v["value"] for k, v in json.loads(result.stdout).items()}


def ec2_public_ip(instance_id: str, region: str) -> str | None:
    result = _run(
        [
            "aws",
            "ec2",
            "describe-instances",
            "--instance-ids",
            instance_id,
            "--region",
            region,
            "--query",
            "Reservations[0].Instances[0].PublicIpAddress",
            "--output",
            "text",
        ]
    )
    ip = result.stdout.strip()
    return ip if ip and ip != "None" else None
