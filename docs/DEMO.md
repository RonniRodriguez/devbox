# Devbox demo script

Use this to record a **30–60 second portfolio demo** or walk through in an interview.

## Before you record

```bash
cd Devbox
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[api]"
devbox init
export DEVBOX_ENGINEER=your-name

# Build the dashboard (no AWS required for UI demo)
devbox web build
devbox api serve
# Open http://localhost:8080
```

For a **full AWS demo**, also run (costs ~$1–2 for a short session):

```bash
devbox platform deploy    # optional: auto-stop
devbox ami build          # optional: ~15 min, ~$0.10
```

## Demo flow (with AWS)

| Step | Action | What to say |
|------|--------|-------------|
| 1 | Open dashboard `http://localhost:8080` | "This is our internal Devbox portal — engineers manage cloud dev environments here." |
| 2 | Click **Create devbox**, enable golden AMI + auto-stop | "One click provisions a standardized AWS environment." |
| 3 | Show card status `creating` → `running` | "Golden AMI cuts boot from ten minutes to about two." |
| 4 | Click **Copy SSH** | "They connect the same way as any EC2 box — or SSM in corp networks." |
| 5 | Click **Stop** | "Stop saves compute; disk persists. Auto-stop handles forgetful Fridays." |
| 6 | Click **Destroy** | "Destroy tears down the whole stack via Terraform." |

## Demo flow (UI only, no AWS)

1. Start API: `devbox api serve`
2. Open dashboard — show empty state
3. Explain: "Create would call the API, which runs Terraform in the background"
4. Show sidebar engineer field + architecture in README

## Screenshot checklist

- [ ] Dashboard with 1+ devbox cards
- [ ] Create modal open
- [ ] README architecture diagram
- [ ] Terminal showing `devbox create` success (optional)

## Tear down

```bash
devbox destroy <name> -y
# If you ran platform deploy and want to remove it:
cd terraform/platform && terraform destroy
```
