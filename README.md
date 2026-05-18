# Devbox

**Cloud development environments for engineering teams** — one place to provision, manage, and connect to personal AWS dev boxes.

Inspired by internal platforms at companies like Zip, where dozens of engineers rely on standardized cloud environments instead of fragile local setups.

---

## Problem → Solution → Tradeoffs

| | |
|---|---|
| **Problem** | Onboarding takes days; toolchains drift across laptops; production secrets end up on local machines; laptops cannot run full stacks. |
| **Solution** | One-command (or one-click) personal EC2 devbox: pre-installed toolchain, IAM-scoped AWS access, persistent disk, optional auto-stop. |
| **Tradeoffs** | Adds network latency vs local; AWS cost without auto-stop; requires VPN/SSM for some corp resources. Mitigated by golden AMI (fast boot) and nightly idle stop. |

---

## What you get

| Layer | Description |
|-------|-------------|
| **Web dashboard** | Internal-style UI — list, create, start/stop, destroy, copy SSH |
| **Control plane API** | FastAPI + SQLite (local) or DynamoDB (prod) |
| **CLI** | `devbox` for automation and power users |
| **Infrastructure** | Terraform per devbox; platform stack for auto-stop |
| **Golden AMI** | Packer image — ~2 min boot vs ~10 min |

---

## Quick start (dashboard)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[api]"

devbox up                 # builds UI if needed, starts API → open http://localhost:8080
```

Or step by step: `devbox web build` then `devbox api serve`.

You'll see the **Devbox dashboard**. Creating a devbox from the UI calls the API, which provisions real AWS resources (needs credentials).

**"Connection failed"?** The dashboard needs the API running. Use `devbox up` or `devbox api serve` first — don't open `web/dist/index.html` directly in the browser.

**Dev mode** (hot reload UI):

```bash
devbox web dev            # API :8080 + Vite :5173
```

---

## Quick start (full AWS path)

```bash
devbox init
export DEVBOX_ENGINEER=your-name

devbox platform deploy    # auto-stop Lambdas + DynamoDB (once)
devbox ami build          # golden AMI (~15 min, optional)

devbox web build && devbox api serve
# Create from UI or CLI:
devbox create my-box --golden-ami --auto-stop
devbox ssh my-box
devbox destroy my-box -y
```

See **[docs/DEMO.md](docs/DEMO.md)** for a portfolio recording script.

---

## Architecture

```mermaid
flowchart TB
  subgraph clients [Engineers]
    UI[Web Dashboard]
    CLI[devbox CLI]
  end

  subgraph control [Control Plane]
    API[FastAPI]
    DB[(SQLite / DynamoDB)]
  end

  subgraph aws [AWS]
    TF[Terraform per devbox]
    EC2[EC2 + EBS]
    AS[Auto-stop Lambdas]
  end

  UI --> API
  CLI --> API
  CLI --> TF
  API --> DB
  API --> TF
  TF --> EC2
  AS --> EC2
```

---

## Commands

| Command | Description |
|---------|-------------|
| `devbox web build` | Build dashboard → served at `/` |
| `devbox api serve` | API + dashboard on `:8080` |
| `devbox web dev` | Dev servers (API + Vite) |
| `devbox create` | Provision devbox (CLI) |
| `devbox ami build` | Packer golden AMI |
| `devbox platform deploy` | Auto-stop + DynamoDB |

---

## Project structure

```
Devbox/
├── web/                 # React dashboard (Vite)
├── api/devbox_api/      # Control plane API
├── cli/devbox/          # CLI
├── packer/              # Golden AMI
├── terraform/           # Per-devbox + platform
├── scripts/
└── docs/
    ├── ARCHITECTURE.md  # Scaling to 80+ engineers
    └── DEMO.md          # Portfolio demo script
```

---

## Interview talking points

1. **Product:** Internal portal + API, not just scripts — engineers self-serve.
2. **Speed:** Packer golden AMI separates image build from per-user config.
3. **Cost:** EventBridge + Lambda auto-stop (nightly + idle CPU).
4. **Scale path:** Shared VPC, Okta, DynamoDB registry — documented in ARCHITECTURE.md.

---

## Cost

~$25–35/mo per active devbox (8h/day) with auto-stop on a `t3.large`. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for details.
