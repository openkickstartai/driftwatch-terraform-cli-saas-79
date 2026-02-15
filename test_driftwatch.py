import json
from unittest.mock import patch, MagicMock

import pytest
from click.testing import CliRunner

from engine import parse_drift, store_drifts, get_history, notify_slack
from driftwatch import cli

PLAN_DRIFT = {"resource_changes": [
    {"address": "aws_security_group.web", "type": "aws_security_group",
     "change": {"actions": ["update"],
                "before": {"ingress": [22]}, "after": {"ingress": [22, 80]}}},
    {"address": "aws_s3_bucket.data", "type": "aws_s3_bucket",
     "change": {"actions": ["delete"],
                "before": {"bucket": "data"}, "after": None}},
    {"address": "aws_iam_role.app", "type": "aws_iam_role",
     "change": {"actions": ["no-op"], "before": {}, "after": {}}},
]}

PLAN_CLEAN = {"resource_changes": [
    {"address": "aws_vpc.main", "type": "aws_vpc",
     "change": {"actions": ["no-op"], "before": {}, "after": {}}},
]}


def test_parse_drift_detects_updates_and_deletes():
    drifts = parse_drift(PLAN_DRIFT)
    assert len(drifts) == 2
    assert drifts[0].address == "aws_security_group.web"
    assert drifts[0].action == "update"
    assert drifts[1].address == "aws_s3_bucket.data"
    assert drifts[1].action == "delete"


def test_parse_drift_ignores_noop_and_empty():
    assert parse_drift(PLAN_CLEAN) == []
    assert parse_drift({}) == []
    assert parse_drift({"resource_changes": []}) == []


def test_parse_drift_handles_read_action():
    plan = {"resource_changes": [
        {"address": "data.aws_ami.latest", "type": "aws_ami",
         "change": {"actions": ["read"], "before": {}, "after": {}}},
    ]}
    assert parse_drift(plan) == []


def test_store_and_retrieve_history(tmp_path):
    db = tmp_path / "test.db"
    drifts = parse_drift(PLAN_DRIFT)
    store_drifts(drifts, "staging", db)
    rows = get_history("staging", 10, db)
    assert len(rows) == 2
    assert rows[0][0] == "aws_s3_bucket.data"  # newest first
    assert rows[1][0] == "aws_security_group.web"


def test_history_isolates_workspaces(tmp_path):
    db = tmp_path / "test.db"
    drifts = parse_drift(PLAN_DRIFT)
    store_drifts(drifts, "prod", db)
    store_drifts(drifts, "staging", db)
    assert len(get_history("prod", 50, db)) == 2
    assert len(get_history("staging", 50, db)) == 2
    assert len(get_history("dev", 50, db)) == 0


def test_cli_scan_no_drift(tmp_path):
    f = tmp_path / "plan.json"
    f.write_text(json.dumps(PLAN_CLEAN))
    result = CliRunner().invoke(cli, ["scan", "-f", str(f)])
    assert "No drift" in result.output
    assert result.exit_code == 0


def test_cli_scan_drift_exits_2(tmp_path):
    f = tmp_path / "plan.json"
    f.write_text(json.dumps(PLAN_DRIFT))
    result = CliRunner().invoke(cli, ["scan", "-f", str(f)])
    assert result.exit_code == 2
    assert "2 drift" in result.output


def test_cli_json_output(tmp_path):
    f = tmp_path / "plan.json"
    f.write_text(json.dumps(PLAN_DRIFT))
    result = CliRunner().invoke(cli, ["scan", "-f", str(f), "-o", "json"])
    data = json.loads(result.output)
    assert len(data) == 2
    assert data[0]["address"] == "aws_security_group.web"
    assert data[1]["action"] == "delete"


def test_notify_slack_sends_correct_payload():
    drifts = parse_drift(PLAN_DRIFT)
    with patch("engine.requests.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=200)
        assert notify_slack("https://hooks.slack.com/test", drifts, "prod")
        mock_post.assert_called_once()
        payload = mock_post.call_args.kwargs["json"]
        assert "2 drift" in payload["text"]
        assert "prod" in payload["text"]
        assert "aws_security_group.web" in payload["text"]


def test_notify_slack_returns_false_on_empty():
    assert notify_slack("https://hooks.slack.com/test", [], "prod") is False
