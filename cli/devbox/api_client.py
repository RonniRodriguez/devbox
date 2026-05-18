from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from .config import DevboxState


class ApiError(Exception):
    pass


def _api_url() -> str:
    url = os.environ.get("DEVBOX_API_URL", "http://localhost:8080")
    return url.rstrip("/")


def _headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    token = os.environ.get("DEVBOX_API_TOKEN", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _request(method: str, path: str, body: dict | None = None) -> Any:
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        f"{_api_url()}{path}",
        data=data,
        headers=_headers(),
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read().decode()) if resp.length != 0 else None
    except urllib.error.HTTPError as e:
        detail = e.read().decode()
        raise ApiError(f"API {e.code}: {detail}") from e


def api_create(
    name: str | None,
    engineer: str,
    region: str,
    instance_type: str,
    use_golden_ami: bool,
    golden_ami_id: str | None,
    enable_auto_stop: bool,
    public_key: str | None,
) -> dict:
    body: dict[str, Any] = {
        "devbox_id": name,
        "engineer": engineer,
        "region": region,
        "instance_type": instance_type,
        "use_golden_ami": use_golden_ami,
        "enable_auto_stop": enable_auto_stop,
    }
    if golden_ami_id:
        body["golden_ami_id"] = golden_ami_id
    if public_key:
        body["public_key"] = public_key
    return _request("POST", "/v1/devboxes", body)


def api_list(engineer: str | None = None) -> list[dict]:
    path = "/v1/devboxes"
    if engineer:
        path += f"?engineer={engineer}"
    return _request("GET", path)


def api_get(devbox_id: str) -> dict:
    return _request("GET", f"/v1/devboxes/{devbox_id}")


def api_start(devbox_id: str) -> dict:
    return _request("POST", f"/v1/devboxes/{devbox_id}/start")


def api_stop(devbox_id: str) -> dict:
    return _request("POST", f"/v1/devboxes/{devbox_id}/stop")


def api_destroy(devbox_id: str) -> dict:
    return _request("DELETE", f"/v1/devboxes/{devbox_id}")


def record_to_state(record: dict) -> DevboxState:
    return DevboxState(
        devbox_id=record["devbox_id"],
        engineer=record["engineer"],
        instance_id=record.get("instance_id"),
        public_ip=record.get("public_ip"),
        status=record.get("status", "unknown"),
        region=record.get("region", "us-west-2"),
        instance_type=record.get("instance_type", "t3.large"),
        use_golden_ami=record.get("use_golden_ami", False),
        enable_auto_stop=record.get("enable_auto_stop", False),
    )
