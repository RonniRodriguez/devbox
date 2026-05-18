from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

DEVBOX_DIR = Path.home() / ".devbox"
STATE_FILE = DEVBOX_DIR / "state.json"
KEY_PRIVATE = DEVBOX_DIR / "devbox"
KEY_PUBLIC = DEVBOX_DIR / "devbox.pub"
TERRAFORM_DIR = Path(__file__).resolve().parents[2] / "terraform"


PLATFORM_TERRAFORM_DIR = Path(__file__).resolve().parents[2] / "terraform" / "platform"
GOLDEN_AMI_FILE = DEVBOX_DIR / "golden-ami-id"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class DevboxState:
    devbox_id: str
    engineer: str
    instance_id: str | None = None
    public_ip: str | None = None
    status: str = "unknown"
    region: str = "us-west-2"
    instance_type: str = "t3.large"
    use_golden_ami: bool = False
    enable_auto_stop: bool = False


def get_golden_ami_id() -> str | None:
    import os

    if os.environ.get("DEVBOX_GOLDEN_AMI_ID"):
        return os.environ["DEVBOX_GOLDEN_AMI_ID"]
    if GOLDEN_AMI_FILE.exists():
        return GOLDEN_AMI_FILE.read_text().strip()
    project_ami = PROJECT_ROOT / ".golden-ami-id"
    if project_ami.exists():
        return project_ami.read_text().strip()
    return None


def use_api() -> bool:
    import os

    return bool(os.environ.get("DEVBOX_API_URL"))


def ensure_devbox_dir() -> None:
    DEVBOX_DIR.mkdir(parents=True, exist_ok=True)
    DEVBOX_DIR.chmod(0o700)


def load_state() -> dict[str, DevboxState]:
    if not STATE_FILE.exists():
        return {}
    data = json.loads(STATE_FILE.read_text())
    return {k: DevboxState(**v) for k, v in data.items()}


def save_state(state: dict[str, DevboxState]) -> None:
    ensure_devbox_dir()
    STATE_FILE.write_text(json.dumps({k: asdict(v) for k, v in state.items()}, indent=2))


def get_engineer_name() -> str:
    return os.environ.get("DEVBOX_ENGINEER", os.environ.get("USER", "engineer"))
