from __future__ import annotations

import json
import logging
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .config import PROJECT_ROOT, TERRAFORM_DIR
from .keys import ensure_ssh_keys
from .models import CreateDevboxRequest, DevboxRecord, DevboxStatus
from .store import DevboxStore

logger = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=4)


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)


def _resolve_golden_ami_id(request: CreateDevboxRequest) -> str | None:
    if request.golden_ami_id:
        return request.golden_ami_id
    if not request.use_golden_ami:
        return None
    for path in (
        PROJECT_ROOT / ".golden-ami-id",
        Path.home() / ".devbox" / "golden-ami-id",
    ):
        if path.exists():
            return path.read_text().strip()
    raise RuntimeError(
        "Golden AMI not found. Run: devbox ami build   OR uncheck 'Use golden AMI' in the UI."
    )


def _resolve_public_key(request: CreateDevboxRequest) -> str:
    if request.public_key:
        return request.public_key.strip()
    return ensure_ssh_keys()


def _terraform_apply(record: DevboxRecord, public_key: str, golden_ami_id: str | None) -> dict:
    tfvars = {
        "devbox_id": record.devbox_id,
        "engineer_name": record.engineer,
        "aws_region": record.region,
        "instance_type": record.instance_type,
        "public_key": public_key,
        "use_golden_ami": record.use_golden_ami,
        "enable_auto_stop": record.enable_auto_stop,
    }
    if golden_ami_id:
        tfvars["devbox_ami_id"] = golden_ami_id

    tfvars_path = TERRAFORM_DIR / f"devbox-{record.devbox_id}.auto.tfvars.json"
    tfvars_path.write_text(json.dumps(tfvars))
    state = f"devbox-{record.devbox_id}.tfstate"

    init = _run(["terraform", "init", "-input=false"], cwd=TERRAFORM_DIR)
    if init.returncode != 0:
        raise RuntimeError(init.stderr)

    apply = _run(
        [
            "terraform", "apply", "-auto-approve", "-input=false",
            f"-var-file={tfvars_path.name}", "-state", state,
        ],
        cwd=TERRAFORM_DIR,
    )
    if apply.returncode != 0:
        raise RuntimeError(apply.stderr)

    out = _run(["terraform", "output", "-json", "-state", state], cwd=TERRAFORM_DIR)
    if out.returncode != 0:
        raise RuntimeError(out.stderr)
    return {k: v["value"] for k, v in json.loads(out.stdout).items()}


def _terraform_destroy(devbox_id: str) -> None:
    state = TERRAFORM_DIR / f"devbox-{devbox_id}.tfstate"
    if not state.exists():
        return
    _run(["terraform", "destroy", "-auto-approve", "-input=false", "-state", state.name], cwd=TERRAFORM_DIR)


def _ec2_action(instance_id: str, region: str, action: str) -> None:
    cmd = ["aws", "ec2", f"{action}-instances", "--instance-ids", instance_id, "--region", region]
    result = _run(cmd)
    if result.returncode != 0:
        raise RuntimeError(result.stderr)


def create_devbox_async(store: DevboxStore, request: CreateDevboxRequest) -> DevboxRecord:
    devbox_id = request.devbox_id or str(uuid.uuid4())[:8]
    if store.get(devbox_id):
        raise ValueError(f"Devbox '{devbox_id}' already exists")

    record = DevboxRecord(
        devbox_id=devbox_id,
        engineer=request.engineer,
        region=request.region,
        instance_type=request.instance_type,
        status=DevboxStatus.creating,
        use_golden_ami=request.use_golden_ami,
        enable_auto_stop=request.enable_auto_stop,
    )
    store.put(record)

    # Resolve prerequisites synchronously so failures are clear and keys exist before Terraform.
    try:
        public_key = _resolve_public_key(request)
        golden_ami_id = _resolve_golden_ami_id(request)
    except Exception as e:
        record.status = DevboxStatus.failed
        record.error = str(e)
        store.put(record)
        return record

    def _work() -> None:
        try:
            outputs = _terraform_apply(record, public_key, golden_ami_id)
            record.instance_id = outputs.get("instance_id")
            record.public_ip = outputs.get("public_ip")
            record.status = DevboxStatus.running
            record.error = None
        except Exception as e:
            logger.exception("Provision failed for %s", devbox_id)
            record.status = DevboxStatus.failed
            record.error = str(e)
        store.put(record)

    _executor.submit(_work)
    return record


def destroy_devbox_async(store: DevboxStore, devbox_id: str) -> DevboxRecord:
    record = store.get(devbox_id)
    if not record:
        raise ValueError(f"Devbox '{devbox_id}' not found")

    record.status = DevboxStatus.destroying
    store.put(record)

    def _work() -> None:
        try:
            _terraform_destroy(devbox_id)
            store.delete(devbox_id)
        except Exception as e:
            record.status = DevboxStatus.failed
            record.error = str(e)
            store.put(record)

    _executor.submit(_work)
    return record


def start_devbox(store: DevboxStore, devbox_id: str) -> DevboxRecord:
    record = store.get(devbox_id)
    if not record or not record.instance_id:
        raise ValueError("Devbox not found or not provisioned")
    _ec2_action(record.instance_id, record.region, "start")
    record.status = DevboxStatus.pending
    return store.put(record)


def stop_devbox(store: DevboxStore, devbox_id: str) -> DevboxRecord:
    record = store.get(devbox_id)
    if not record or not record.instance_id:
        raise ValueError("Devbox not found or not provisioned")
    _ec2_action(record.instance_id, record.region, "stop")
    record.status = DevboxStatus.stopping
    return store.put(record)
