# Devbox Architecture — Prototype to Production

## Problem statement

Engineering teams face recurring pain:

- **Onboarding friction:** New hires spend 1-3 days installing toolchains, cloning repos, configuring AWS creds
- **Environment drift:** "Works on my machine" across macOS/Linux/ARM/x86
- **Security:** Production secrets and broad IAM creds on laptops
- **Resource constraints:** Laptops can't run full microservice stacks locally

Devbox solves this by giving each engineer a **personal cloud VM** with a standardized, pre-bootstrapped environment.

---

## Prototype architecture (this repo)

```
┌──────────────┐     ┌─────────────┐     ┌─────────────────────────┐
│ devbox CLI   │────▶│ Terraform   │────▶│ Per-devbox AWS stack:   │
│ (Python)     │     │ (per state) │     │ VPC, EC2, IAM, SG, EIP  │
└──────────────┘     └─────────────┘     └─────────────────────────┘
       │                                           │
       │ ssh / ssm                                 │ user-data
       ▼                                           ▼
┌──────────────┐                          ┌─────────────────────────┐
│ Engineer     │                          │ bootstrap.sh            │
│ workstation  │                          │ node, python, docker... │
└──────────────┘                          └─────────────────────────┘
```

**Design choices in the prototype:**

| Decision | Rationale |
|----------|-----------|
| Terraform per devbox | Isolated state; easy destroy; no shared control plane needed |
| Amazon Linux 2023 | AWS-native, SSM support, long-term support |
| SSM + SSH | SSM for corp networks without open SSH; SSH for simplicity |
| EBS `delete_on_termination = false` | Data survives stop/start; mimics persistent dev disk |
| IMDSv2 required | Security best practice for instance metadata |

---

## Production architecture (80+ engineers)

At scale, per-devbox VPCs are too expensive and hard to manage. Production systems evolve to:

```
                    ┌─────────────────────────────────────┐
                    │         Control Plane               │
                    │  API + DB + Okta auth + Web UI      │
                    └──────────────┬──────────────────────┘
                                   │
          ┌────────────────────────┼────────────────────────┐
          ▼                        ▼                        ▼
   ┌─────────────┐         ┌─────────────┐         ┌─────────────┐
   │ Devbox ASG  │         │ Devbox ASG  │         │ Devbox ASG  │
   │ engineer-a  │         │ engineer-b  │         │ engineer-n  │
   └─────────────┘         └─────────────┘         └─────────────┘
          │                        │                        │
          └────────────────────────┼────────────────────────┘
                                   ▼
                    ┌─────────────────────────────────────┐
                    │     Shared VPC (10.0.0.0/8)         │
                    │  Private subnets + NAT + VPC endpoints│
                    └─────────────────────────────────────┘
```

### Key production components

#### 1. Shared networking

- Single VPC with private subnets for devboxes
- VPC endpoints for S3, ECR, Secrets Manager (no internet egress for pulls)
- Security group per engineer: allow SSH/SSM from corp VPN CIDR only

#### 2. Golden AMI pipeline

```
Packer build → AMI with base tools → weekly refresh via CI
```

- Bootstrap time drops from ~10 min to ~2 min
- Version pinning: `devbox-ami-2025-05-16`
- Engineers can opt into latest or stay on known-good AMI

#### 3. Control plane API

```http
POST /v1/devboxes          { "engineer": "jane", "size": "large" }
GET  /v1/devboxes/:id
POST /v1/devboxes/:id/stop
POST /v1/devboxes/:id/start
DELETE /v1/devboxes/:id
```

- Replaces local Terraform + state files
- DynamoDB for devbox registry (instance_id, engineer, status, created_at)
- Lambda or ECS worker runs Terraform/CloudFormation asynchronously

#### 4. Auto-stop / cost controls

```hcl
# EventBridge rule: stop instances tagged AutoStop=true at 8pm PT
resource "aws_cloudwatch_event_rule" "devbox_auto_stop" {
  schedule_expression = "cron(0 4 * * ? *)"  # 8pm PT = 4am UTC
}
```

- Idle detection: stop if CPU < 5% for 2 hours
- Finance dashboards: cost per engineer via `Engineer` tag
- Default instance type: `t3.large`; GPU types require approval

#### 5. Secrets and config injection

At boot, devbox pulls:

- `s3://company-devbox-config/dotfiles/` → `~/.zshrc`, git config
- `secretsmanager:dev/github-pat` → git credential helper
- `ssm:/devbox/npm-token` → npm auth

Never bake secrets into AMI or user-data.

#### 6. Access patterns

| Method | Use case |
|--------|----------|
| SSM Session Manager | Default; no SSH keys; full audit log |
| SSH + key | Power users, port forwarding |
| VS Code Remote SSH | IDE in cloud |
| port-forward script | Access RDS/ElastiCache via devbox jump |

---

## Security model

```
Engineer ──▶ Okta SSO ──▶ IAM Identity Center ──▶ devbox instance role
                                                      │
                                                      ▼
                                              Scoped policies:
                                              - dev/* secrets read
                                              - staging S3 read
                                              - NO production write
```

- Instance roles, not long-lived access keys on the box
- Session Manager logs all shell sessions to S3
- Encrypted EBS volumes (KMS per team optional)

---

## Implemented in this prototype (v0.2)

| Component | Location |
|-----------|----------|
| Packer golden AMI | `packer/devbox.pkr.hcl`, `scripts/packer-provision.sh` |
| Slim user-data | `scripts/configure-devbox.sh` |
| Auto-stop (nightly + idle) | `terraform/modules/autostop/`, `terraform/platform/` |
| Control plane API | `api/devbox_api/` (FastAPI + SQLite/DynamoDB) |
| Web dashboard | `web/` (React + Vite, served at `/` by API) |

## Migration path: prototype → production

| Phase | What | Status |
|-------|------|--------|
| 1 | Shared VPC module; extract from per-devbox VPC | TODO |
| 2 | Packer golden AMI; slim user-data to config only | **Done** |
| 3 | DynamoDB registry + API provisioner | **Done** |
| 4 | Web UI + Okta | TODO |
| 5 | Auto-stop, cost dashboards | **Done** (auto-stop) |
| 6 | Internal docs + onboarding runbook | ongoing |

---

## Metrics that matter

Track these to justify and improve the platform:

- **Time to first PR** — median hours from hire to merged PR
- **Adoption** — % of engineers with active devbox (target: 80+)
- **Cost per engineer** — monthly AWS spend / active devboxes
- **Uptime** — % of work hours devbox is running when needed
- **Support tickets** — dev environment issues per month (should decrease)
