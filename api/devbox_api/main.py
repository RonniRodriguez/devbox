from __future__ import annotations

import secrets
import uuid
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import API_TOKEN
from .models import CreateDevboxRequest, DevboxRecord, DevboxResponse
from .keys import ensure_ssh_keys, keys_exist, public_key_path
from .provisioner import create_devbox_async, destroy_devbox_async, start_devbox, stop_devbox
from .static import WEB_DIST, web_dist_exists
from .store import DevboxStore, get_store

store: DevboxStore


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global store
    store = get_store()
    try:
        ensure_ssh_keys()
    except Exception as exc:
        import logging

        logging.getLogger(__name__).warning("SSH keys not ready at startup: %s", exc)
    yield


app = FastAPI(
    title="Devbox Control Plane",
    description="API and dashboard for cloud development environments",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def verify_token(authorization: Annotated[str | None, Header()] = None) -> None:
    if not API_TOKEN:
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    if not secrets.compare_digest(token, API_TOKEN):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid token")


def _to_response(record: DevboxRecord) -> DevboxResponse:
    resp = DevboxResponse(**record.model_dump())
    if record.instance_id:
        resp.ssm_command = f"aws ssm start-session --target {record.instance_id}"
    if record.public_ip:
        resp.ssh_hint = f"ssh -i ~/.devbox/devbox ec2-user@{record.public_ip}"
    return resp


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": __version__,
        "ui": web_dist_exists(),
        "ssh_keys": keys_exist(),
        "ssh_keys_path": str(public_key_path()),
    }


@app.get("/v1/ssh-keys", dependencies=[Depends(verify_token)])
def ssh_keys_status():
    return {"exists": keys_exist(), "public_key_path": str(public_key_path())}


@app.post("/v1/ssh-keys", dependencies=[Depends(verify_token)])
def ssh_keys_generate():
    ensure_ssh_keys()
    return {"exists": True, "public_key_path": str(public_key_path()), "message": "SSH keys ready at ~/.devbox/"}


@app.get("/v1/devboxes", dependencies=[Depends(verify_token)])
def list_devboxes(engineer: str | None = None):
    return [_to_response(r) for r in store.list(engineer)]


@app.get("/v1/devboxes/{devbox_id}", dependencies=[Depends(verify_token)])
def get_devbox(devbox_id: str):
    record = store.get(devbox_id)
    if not record:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Devbox not found")
    return _to_response(record)


@app.post("/v1/devboxes", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(verify_token)])
def create_devbox_endpoint(request: CreateDevboxRequest):
    if not request.devbox_id:
        request.devbox_id = str(uuid.uuid4())[:8]
    try:
        record = create_devbox_async(store, request)
    except ValueError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e)) from e
    return _to_response(record)


@app.post("/v1/devboxes/{devbox_id}/start", dependencies=[Depends(verify_token)])
def start(devbox_id: str):
    try:
        return _to_response(start_devbox(store, devbox_id))
    except ValueError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(e)) from e


@app.post("/v1/devboxes/{devbox_id}/stop", dependencies=[Depends(verify_token)])
def stop(devbox_id: str):
    try:
        return _to_response(stop_devbox(store, devbox_id))
    except ValueError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(e)) from e


@app.delete("/v1/devboxes/{devbox_id}", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(verify_token)])
def destroy(devbox_id: str):
    try:
        record = destroy_devbox_async(store, devbox_id)
        return _to_response(record)
    except ValueError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(e)) from e


def _mount_ui() -> None:
    if not web_dist_exists():
        return
    assets = WEB_DIST / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/", include_in_schema=False)
    async def spa_index():
        return FileResponse(WEB_DIST / "index.html")

    # Only used for client-side routes — API paths are registered above and take priority.
    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        if full_path.startswith(("v1", "health", "docs", "openapi", "redoc")):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
        file_path = WEB_DIST / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(WEB_DIST / "index.html")


_mount_ui()


def run():
    import uvicorn

    from .config import API_HOST, API_PORT

    if not web_dist_exists():
        print("Tip: run 'devbox web build' then open http://localhost:8080")
    uvicorn.run("devbox_api.main:app", host=API_HOST, port=API_PORT, reload=False)


if __name__ == "__main__":
    run()
