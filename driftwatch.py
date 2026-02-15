import json
import sys

import click

from engine import run_plan, parse_drift, store_drifts, get_history, notify_slack


@click.group()
@click.version_option("0.1.0", prog_name="driftwatch")
def cli():
    """DriftWatch — Terraform infrastructure drift detection engine."""


@cli.command()
@click.option("--dir", "-d", default=".", help="Terraform working directory")
@click.option("--workspace", "-w", default="default", help="Workspace name")
@click.option("--slack-webhook", envvar="DRIFTWATCH_SLACK_WEBHOOK", help="Slack webhook URL")
@click.option("--json-file", "-f", help="Read plan JSON from file (skip terraform plan)")
@click.option("--output", "-o", type=click.Choice(["text", "json"]), default="text")
def scan(dir, workspace, slack_webhook, json_file, output):
    """Scan for infrastructure drift."""
    if json_file:
        with open(json_file) as fh:
            plan_data = json.load(fh)
    else:
        click.echo("⏳ Running terraform plan (read-only)...")
        plan_data = run_plan(dir)

    drifts = parse_drift(plan_data)
    store_drifts(drifts, workspace)

    if output == "json":
        click.echo(json.dumps(
            [{"address": d.address, "action": d.action, "type": d.resource_type}
             for d in drifts], indent=2))
    elif not drifts:
        click.secho("✅ No drift detected.", fg="green")
    else:
        click.secho(f"🚨 {len(drifts)} drift(s) detected:", fg="red")
        for d in drifts:
            click.echo(f"  • {d.address} → {d.action}")

    if slack_webhook and drifts:
        notify_slack(slack_webhook, drifts, workspace)
        click.echo("📨 Slack notification sent.")

    sys.exit(2 if drifts else 0)


@cli.command()
@click.option("--workspace", "-w", default="default")
@click.option("--limit", "-n", default=20, help="Max records to show")
def history(workspace, limit):
    """Show drift history."""
    rows = get_history(workspace, limit)
    if not rows:
        click.echo("No drift history found.")
        return
    for addr, rtype, action, ts in rows:
        click.echo(f"  [{ts}] {addr} ({rtype}) → {action}")


if __name__ == "__main__":
    cli()
