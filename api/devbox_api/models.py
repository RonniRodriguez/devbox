from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class DevboxStatus(str, Enum):
    pending = "pending"
    creating = "creating"
    running = "running"
    stopping = "stopping"
    stopped = "stopped"
    failed = "failed"
    destroying = "destroying"
    destroyed = "destroyed"


class CreateDevboxRequest(BaseModel):
    devbox_id: str | None = Field(None, description="Optional name; random if omitted")
    engineer: str
    region: str = "us-west-2"
    instance_type: str = "t3.micro"
    use_golden_ami: bool = False
    golden_ami_id: str | None = None
    enable_auto_stop: bool = False
    public_key: str | None = None


class DevboxRecord(BaseModel):
    devbox_id: str
    engineer: str
    region: str = "us-west-2"
    instance_type: str = "t3.micro"
    status: DevboxStatus = DevboxStatus.pending
    instance_id: str | None = None
    public_ip: str | None = None
    use_golden_ami: bool = False
    enable_auto_stop: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    error: str | None = None


class DevboxResponse(DevboxRecord):
    ssh_hint: str | None = None
    ssm_command: str | None = None
