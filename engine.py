import json
import subprocess
import sqlite3
import datetime
from pathlib import Path
from dataclasses import dataclass

import requests


@dataclass
class DriftResource:
    address: str
    resource_type: str
    action: str
    before: dict
    after: dict
    detected_at: str = ""


DB_PATH = Path.home() / ".driftwatch" / "history.db"


def init_db(db_path=None):
    p = db_path or DB_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    conn.execute(
        "CREATE TABLE IF NOT EXISTS drift_events ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, address TEXT,"
        "resource_type TEXT, action TEXT, before_json TEXT,"
        "after_json TEXT, workspace TEXT, detected_at TEXT)"
    )
    conn.commit()
    return conn


def run_plan(workdir="."):
    proc = subprocess.run(
        ["terraform", "plan", "-out=tfplan", "-detailed-exitcode"],
        cwd=workdir, capture_output=True, text=True,
    )
    if proc.returncode == 0:
        return {"resource_changes": []}
    show = subprocess.run(
        ["terraform", "show", "-json", "tfplan"],
        cwd=workdir, capture_output=True, text=True,
    )
    return json.loads(show.stdout)


def parse_drift(plan_json):
    drifts = []
    now = datetime.datetime.utcnow().isoformat() + "Z"
    for rc in plan_json.get("resource_changes", []):
        actions = rc.get("change", {}).get("actions", [])
        if set(actions) <= {"no-op", "read"}:
            continue
        change = rc.get("change", {})
        drifts.append(DriftResource(
            address=rc.get("address", ""),
            resource_type=rc.get("type", ""),
            action="+".join(actions),
            before=change.get("before") or {},
            after=change.get("after") or {},
            detected_at=now,
        ))
    return drifts


def store_drifts(drifts, workspace="default", db_path=None):
    conn = init_db(db_path)
    for d in drifts:
        conn.execute(
            "INSERT INTO drift_events "
            "(address,resource_type,action,before_json,after_json,workspace,detected_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (d.address, d.resource_type, d.action,
             json.dumps(d.before), json.dumps(d.after), workspace, d.detected_at),
        )
    conn.commit()
    conn.close()


def get_history(workspace="default", limit=20, db_path=None):
    conn = init_db(db_path)
    rows = conn.execute(
        "SELECT address, resource_type, action, detected_at "
        "FROM drift_events WHERE workspace=? ORDER BY id DESC LIMIT ?",
        (workspace, limit),
    ).fetchall()
    conn.close()
    return rows


def notify_slack(webhook_url, drifts, workspace="default"):
    if not drifts:
        return False
    items = [f"• `{d.address}` → *{d.action}*" for d in drifts[:10]]
    text = f"🚨 DriftWatch: {len(drifts)} drift(s) in *{workspace}*\n" + "\n".join(items)
    resp = requests.post(webhook_url, json={"text": text}, timeout=10)
    return resp.status_code == 200
