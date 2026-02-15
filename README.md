# 🔍 DriftWatch

**Terraform infrastructure drift detection engine.** Catch manual changes before they cause outages.

DriftWatch wraps `terraform plan` (read-only), parses the output, detects resource drift, sends alerts, and keeps a history — all from a single CLI.

## 🚀 Quick Start

```bash
pip install -r requirements.txt

# Scan a Terraform directory
python driftwatch.py scan --dir ./infra

# Scan from a pre-generated plan JSON
terraform -chdir=./infra plan -out=tfplan
terraform -chdir=./infra show -json tfplan > plan.json
python driftwatch.py scan -f plan.json

# JSON output for CI pipelines
python driftwatch.py scan -f plan.json -o json

# With Slack alerts
export DRIFTWATCH_SLACK_WEBHOOK=https://hooks.slack.com/services/T.../B.../xxx
python driftwatch.py scan --dir ./infra -w production

# View drift history
python driftwatch.py history -w production
```

Exit codes: `0` = no drift, `2` = drift detected (use in CI gates).

## 📊 Why Teams Pay for DriftWatch

| Pain | Cost without DriftWatch |
|---|---|
| One drift-caused production outage | $2,000 – $50,000 |
| Engineer time to build in-house detection | $5,000+ (2-4 weeks) |
| SOC2 audit finding for untracked changes | $10,000+ remediation |
| **DriftWatch Team plan** | **$79/month** |

## 💰 Pricing

| Feature | Free (CLI) | Team $79/mo | Enterprise $299/mo |
|---|:---:|:---:|:---:|
| Drift detection & terminal output | ✅ | ✅ | ✅ |
| JSON output for CI | ✅ | ✅ | ✅ |
| Workspaces | 1 | 20 | Unlimited |
| Slack / PagerDuty alerts | ❌ | ✅ | ✅ |
| Auto-create fix PRs | ❌ | ✅ | ✅ |
| Drift history & trends | 7 days | 30 days | 90 days |
| GitHub Action scheduler | ❌ | ✅ | ✅ |
| SOC2/ISO27001 compliance PDF | ❌ | ❌ | ✅ |
| SSO / SAML | ❌ | ❌ | ✅ |
| OPA policy engine | ❌ | ❌ | ✅ |
| Support | Community | Email | Priority |

## 🔧 GitHub Action

```yaml
name: Drift Check
on:
  schedule:
    - cron: '0 */4 * * *'
jobs:
  drift:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
      - run: pip install click requests
      - run: |
          terraform init
          terraform plan -out=tfplan
          terraform show -json tfplan > plan.json
          python driftwatch.py scan -f plan.json -w ${{ github.repository }}
        env:
          DRIFTWATCH_SLACK_WEBHOOK: ${{ secrets.SLACK_WEBHOOK }}
```

## License

MIT — Free CLI forever. Paid plans unlock team features.
