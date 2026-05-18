from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import uuid

from . import __version__
from .api_client import ApiError, api_create, api_destroy, api_get, api_list, api_start, api_stop, record_to_state
from .aws_ops import (
    DevboxError,
    check_aws_credentials,
    ec2_public_ip,
    ec2_start,
    ec2_status,
    ec2_stop,
    platform_deploy,
    terraform_apply,
    terraform_destroy,
)
from .config import (
    DEVBOX_DIR,
    KEY_PRIVATE,
    KEY_PUBLIC,
    PROJECT_ROOT,
    DevboxState,
    ensure_devbox_dir,
    get_engineer_name,
    get_golden_ami_id,
    load_state,
    save_state,
    use_api,
)


def cmd_init(_: argparse.Namespace) -> None:
    ensure_devbox_dir()
    if KEY_PRIVATE.exists():
        print(f"SSH keys already exist at {DEVBOX_DIR}")
        return

    subprocess.run(
        ["ssh-keygen", "-t", "ed25519", "-f", str(KEY_PRIVATE), "-N", "", "-C", "devbox"],
        check=True,
    )
    KEY_PRIVATE.chmod(0o600)
    print(f"Generated SSH keys in {DEVBOX_DIR}")


def cmd_create(args: argparse.Namespace) -> None:
    cmd_init(args)
    check_aws_credentials()

    devbox_id = args.name or str(uuid.uuid4())[:8]
    use_golden = args.golden_ami or bool(get_golden_ami_id())
    engineer = get_engineer_name()

    if use_api():
        print(f"Creating devbox '{devbox_id}' via control plane API...")
        public_key = KEY_PUBLIC.read_text().strip() if KEY_PUBLIC.exists() else None
        record = api_create(
            name=devbox_id,
            engineer=engineer,
            region=args.region,
            instance_type=args.instance_type,
            use_golden_ami=use_golden,
            golden_ami_id=get_golden_ami_id() if use_golden else None,
            enable_auto_stop=args.auto_stop,
            public_key=public_key,
        )
        _wait_for_api_devbox(devbox_id)
        record = api_get(devbox_id)
        box = record_to_state(record)
        state = load_state()
        state[devbox_id] = box
        save_state(state)
        _print_devbox_ready(box, record.get("ssm_command"))
        return

    state = load_state()
    if devbox_id in state:
        raise DevboxError(f"Devbox '{devbox_id}' already exists.")

    devbox = DevboxState(
        devbox_id=devbox_id,
        engineer=engineer,
        region=args.region,
        instance_type=args.instance_type,
        status="creating",
        use_golden_ami=use_golden,
        enable_auto_stop=args.auto_stop,
    )

    boot_msg = "~2 min with golden AMI" if use_golden else "~5-10 min full bootstrap"
    print(f"Creating devbox '{devbox_id}' for {devbox.engineer} ({boot_msg})...")
    if args.auto_stop:
        print("  Auto-stop enabled (nightly 8pm PT + idle detection)")

    outputs = terraform_apply(devbox, KEY_PUBLIC)
    devbox.instance_id = outputs["instance_id"]
    devbox.public_ip = outputs["public_ip"]
    devbox.status = "running"
    state[devbox_id] = devbox
    save_state(state)
    _print_devbox_ready(devbox, outputs.get("ssm_connect_command"))


def _wait_for_api_devbox(devbox_id: str, timeout: int = 900) -> None:
    print("  Waiting for provisioning...", end="", flush=True)
    start = time.time()
    while time.time() - start < timeout:
        record = api_get(devbox_id)
        status = record.get("status")
        if status == "running":
            print(" done")
            return
        if status == "failed":
            raise DevboxError(record.get("error", "Provisioning failed"))
        print(".", end="", flush=True)
        time.sleep(10)
    print()
    raise DevboxError("Timeout waiting for devbox to become running")


def _print_devbox_ready(devbox: DevboxState, ssm_command: str | None) -> None:
    print(f"\nDevbox '{devbox.devbox_id}' is ready!")
    print(f"  Instance:  {devbox.instance_id}")
    print(f"  Public IP: {devbox.public_ip}")
    print(f"  SSH:       devbox ssh {devbox.devbox_id}")
    if ssm_command:
        print(f"  SSM:       {ssm_command}")
    if devbox.use_golden_ami:
        print("  Boot:      golden AMI (configure-only user-data)")


def cmd_list(_: argparse.Namespace) -> None:
    if use_api():
        records = api_list()
        if not records:
            print("No devboxes.")
            return
        print(f"{'NAME':<12} {'ENGINEER':<16} {'STATUS':<12} {'IP':<16} {'INSTANCE'}")
        print("-" * 72)
        for r in records:
            print(
                f"{r['devbox_id']:<12} {r['engineer']:<16} {r.get('status','?'):<12} "
                f"{r.get('public_ip') or '-':<16} {r.get('instance_id') or '-'}"
            )
        return

    state = load_state()
    if not state:
        print("No devboxes. Run: devbox create <name>")
        return

    print(f"{'NAME':<12} {'ENGINEER':<16} {'STATUS':<12} {'IP':<16} {'INSTANCE'}")
    print("-" * 72)
    for box in state.values():
        status = box.status
        if box.instance_id:
            try:
                status = ec2_status(box.instance_id, box.region)
                box.status = status
                ip = ec2_public_ip(box.instance_id, box.region)
                if ip:
                    box.public_ip = ip
            except DevboxError:
                pass
        save_state(state)
        print(
            f"{box.devbox_id:<12} {box.engineer:<16} {status:<12} "
            f"{box.public_ip or '-':<16} {box.instance_id or '-'}"
        )


def cmd_start(args: argparse.Namespace) -> None:
    if use_api():
        name = args.name or _require_single_name()
        api_start(name)
        print(f"Starting devbox '{name}'...")
        return
    box = _get_devbox(args.name)
    if not box.instance_id:
        raise DevboxError("No instance ID")
    ec2_start(box.instance_id, box.region)
    box.status = "pending"
    save_state(load_state() | {box.devbox_id: box})
    print(f"Starting devbox '{box.devbox_id}'...")


def cmd_stop(args: argparse.Namespace) -> None:
    if use_api():
        name = args.name or _require_single_name()
        api_stop(name)
        print(f"Stopping devbox '{name}'...")
        return
    box = _get_devbox(args.name)
    if not box.instance_id:
        raise DevboxError("No instance ID")
    ec2_stop(box.instance_id, box.region)
    box.status = "stopping"
    save_state(load_state() | {box.devbox_id: box})
    print(f"Stopping devbox '{box.devbox_id}'...")


def cmd_destroy(args: argparse.Namespace) -> None:
    box = _get_devbox(args.name) if not use_api() else None
    devbox_id = box.devbox_id if box else (args.name or _require_single_name())

    if not args.yes:
        confirm = input(f"Destroy devbox '{devbox_id}' and all AWS resources? [y/N] ")
        if confirm.lower() != "y":
            print("Aborted.")
            return

    if use_api():
        api_destroy(devbox_id)
    else:
        terraform_destroy(devbox_id)
        state = load_state()
        del state[devbox_id]
        save_state(state)
    print(f"Destroyed '{devbox_id}'.")


def cmd_ssh(args: argparse.Namespace) -> None:
    box = _get_devbox(args.name)
    if not box.public_ip and box.instance_id:
        box.public_ip = ec2_public_ip(box.instance_id, box.region)
    if not box.public_ip:
        raise DevboxError("Devbox has no public IP. Is it running?")

    ssh_cmd = [
        "ssh", "-i", str(KEY_PRIVATE),
        "-o", "StrictHostKeyChecking=accept-new",
        f"ec2-user@{box.public_ip}",
    ]
    if args.remote_command:
        ssh_cmd.append(args.remote_command)
    subprocess.run(ssh_cmd, check=True)


def cmd_status(args: argparse.Namespace) -> None:
    if use_api():
        record = api_get(args.name or _require_single_name())
        box = record_to_state(record)
    else:
        box = _get_devbox(args.name)
        if box.instance_id:
            box.status = ec2_status(box.instance_id, box.region)
            box.public_ip = ec2_public_ip(box.instance_id, box.region)
            save_state(load_state() | {box.devbox_id: box})

    print(f"Devbox:      {box.devbox_id}")
    print(f"Engineer:    {box.engineer}")
    print(f"Status:      {box.status}")
    print(f"Region:      {box.region}")
    print(f"Type:        {box.instance_type}")
    print(f"Golden AMI:  {box.use_golden_ami}")
    print(f"Auto-stop:   {box.enable_auto_stop}")
    print(f"Instance:    {box.instance_id or 'N/A'}")
    print(f"IP:          {box.public_ip or 'N/A'}")


def cmd_platform_deploy(args: argparse.Namespace) -> None:
    check_aws_credentials()
    print("Deploying Devbox platform (auto-stop + DynamoDB)...")
    outputs = platform_deploy(args.region)
    print("\nPlatform deployed:")
    for k, v in outputs.items():
        print(f"  {k}: {v}")
    print("\nSet for API: DEVBOX_STORE=dynamodb")
    print(f"             DEVBOX_DYNAMODB_TABLE={outputs.get('dynamodb_table_name', 'devbox-devboxes')}")


def cmd_ami_build(args: argparse.Namespace) -> None:
    check_aws_credentials()
    script = PROJECT_ROOT / "scripts" / "build-ami.sh"
    env = os.environ.copy()
    env["AWS_REGION"] = args.region
    env["DEVBOX_AMI_VERSION"] = args.version
    subprocess.run(["bash", str(script)], env=env, check=True)


def cmd_api_serve(args: argparse.Namespace) -> None:
    try:
        import uvicorn
    except ImportError:
        raise DevboxError("Install API deps: pip install -e '.[api]'") from None

    from devbox_api.static import web_dist_exists

    os.environ.setdefault("DEVBOX_STORE", "sqlite")
    if args.dynamodb:
        os.environ["DEVBOX_STORE"] = "dynamodb"
    host = args.host
    port = args.port
    url = f"http://{host}:{port}" if host != "0.0.0.0" else f"http://localhost:{port}"
    print(f"Starting Devbox at {url}")
    if web_dist_exists():
        print(f"  Dashboard: {url}")
    else:
        print("  Dashboard: run 'devbox web build' first, or use scripts/dev.sh for dev mode")
    uvicorn.run("devbox_api.main:app", host=host, port=port, reload=args.reload)


def cmd_web_build(_: argparse.Namespace) -> None:
    web_dir = PROJECT_ROOT / "web"
    if not (web_dir / "package.json").exists():
        raise DevboxError("Web app not found")
    if not (web_dir / "node_modules").exists():
        subprocess.run(["npm", "install"], cwd=web_dir, check=True)
    subprocess.run(["npm", "run", "build"], cwd=web_dir, check=True)
    print(f"Built dashboard → {web_dir / 'dist'}")
    print("Run: devbox api serve  →  open http://localhost:8080")


def cmd_web_dev(_: argparse.Namespace) -> None:
    script = PROJECT_ROOT / "scripts" / "dev.sh"
    subprocess.run(["bash", str(script)], check=True)


def cmd_up(args: argparse.Namespace) -> None:
    """Build UI (if needed) and start API + dashboard on :8080."""
    from devbox_api.static import web_dist_exists

    if not web_dist_exists():
        print("Building dashboard…")
        cmd_web_build(args)
    print("\nStarting Devbox at http://127.0.0.1:{}/".format(args.port))
    print("Press Ctrl+C to stop\n")
    cmd_api_serve(
        argparse.Namespace(
            host="127.0.0.1",
            port=args.port,
            reload=False,
            dynamodb=False,
        )
    )


def _get_devbox(name: str | None) -> DevboxState:
    state = load_state()
    if not state:
        raise DevboxError("No devboxes found. Run: devbox create <name>")
    if name is None:
        if len(state) == 1:
            return next(iter(state.values()))
        names = ", ".join(state.keys())
        raise DevboxError(f"Multiple devboxes. Specify one: {names}")
    if name not in state:
        raise DevboxError(f"Devbox '{name}' not found")
    return state[name]


def _require_single_name() -> str:
    state = load_state()
    if len(state) == 1:
        return next(iter(state))
    raise DevboxError("Specify devbox name")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="devbox",
        description="Bootstrap cloud development environments on AWS",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init").set_defaults(func=cmd_init)

    p_create = sub.add_parser("create", help="Provision a new devbox")
    p_create.add_argument("name", nargs="?", help="Devbox name")
    p_create.add_argument("--region", default="us-west-2")
    p_create.add_argument("--instance-type", default="t3.micro")
    p_create.add_argument("--golden-ami", action="store_true", help="Use Packer golden AMI")
    p_create.add_argument("--auto-stop", action="store_true", help="Enable nightly + idle auto-stop")
    p_create.set_defaults(func=cmd_create)

    sub.add_parser("list").set_defaults(func=cmd_list)

    for name, handler in [("start", cmd_start), ("stop", cmd_stop), ("status", cmd_status)]:
        p = sub.add_parser(name)
        p.add_argument("name", nargs="?")
        p.set_defaults(func=handler)

    p_ssh = sub.add_parser("ssh")
    p_ssh.add_argument("name", nargs="?")
    p_ssh.add_argument("remote_command", nargs="?")
    p_ssh.set_defaults(func=cmd_ssh)

    p_destroy = sub.add_parser("destroy")
    p_destroy.add_argument("name", nargs="?")
    p_destroy.add_argument("-y", "--yes", action="store_true")
    p_destroy.set_defaults(func=cmd_destroy)

    p_platform = sub.add_parser("platform", help="Platform operations")
    p_platform_sub = p_platform.add_subparsers(dest="platform_cmd", required=True)
    p_deploy = p_platform_sub.add_parser("deploy", help="Deploy auto-stop + DynamoDB")
    p_deploy.add_argument("--region", default="us-west-2")
    p_deploy.set_defaults(func=cmd_platform_deploy)

    p_ami = sub.add_parser("ami", help="Golden AMI operations")
    p_ami_sub = p_ami.add_subparsers(dest="ami_cmd", required=True)
    p_build = p_ami_sub.add_parser("build", help="Build golden AMI with Packer")
    p_build.add_argument("--region", default="us-west-2")
    p_build.add_argument("--version", default="v1")
    p_build.set_defaults(func=cmd_ami_build)

    p_api = sub.add_parser("api", help="Control plane API")
    p_api_sub = p_api.add_subparsers(dest="api_cmd", required=True)
    p_serve = p_api_sub.add_parser("serve", help="Run API server locally")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=8080)
    p_serve.add_argument("--reload", action="store_true")
    p_serve.add_argument("--dynamodb", action="store_true", help="Use DynamoDB store")
    p_serve.set_defaults(func=cmd_api_serve)

    p_web = sub.add_parser("web", help="Web dashboard")
    p_web_sub = p_web.add_subparsers(dest="web_cmd", required=True)
    p_web_sub.add_parser("build", help="Build dashboard for production").set_defaults(func=cmd_web_build)
    p_web_sub.add_parser("dev", help="API + Vite dev servers").set_defaults(func=cmd_web_dev)

    p_up = sub.add_parser("up", help="Start dashboard + API (recommended)")
    p_up.add_argument("--port", type=int, default=8080)
    p_up.set_defaults(func=cmd_up)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except (DevboxError, ApiError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(130)


if __name__ == "__main__":
    main()
