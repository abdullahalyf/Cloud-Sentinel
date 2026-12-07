import json
from pathlib import Path
import shutil
import subprocess

import pytest


WORKFLOW = Path("integrations/n8n/cloudsentinel-alerts.workflow.json")


def test_workflow_is_inactive_and_wires_signature_before_slack():
    workflow = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    assert workflow["active"] is False
    nodes = {node["name"]: node for node in workflow["nodes"]}
    assert nodes["Webhook"]["parameters"]["options"]["rawBody"] is True
    assert workflow["connections"]["Webhook"]["main"][0][0]["node"] == "Verify signature"
    assert workflow["connections"]["Verify signature"]["main"][0][0]["node"] == "Valid signature"
    assert "credentials" not in nodes["Critical Slack"]
    assert "credentials" not in nodes["Warning Slack"]
    email = nodes["Optional email"]
    assert email["disabled"] is True and "credentials" not in email
    assert email["type"] == "n8n-nodes-base.emailSend"
    assert email["onError"] == "continueRegularOutput"
    severity = workflow["connections"]["Critical severity"]["main"]
    assert all("Optional email" in {node["node"] for node in branch} for branch in severity)
    assert {node["node"] for node in workflow["connections"]["Valid signature"]["main"][1]} == {"Rejected"}


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is needed to check workflow JavaScript")
def test_workflow_verifies_exact_bytes_and_rejects_tampering():
    workflow = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    code = next(node["parameters"]["jsCode"] for node in workflow["nodes"] if node["name"] == "Verify signature")
    harness = r"""
const crypto = require('crypto');
const AsyncFunction = Object.getPrototypeOf(async function(){}).constructor;
const fn = new AsyncFunction('require', '$json', '$env', process.argv[1]);
const raw = Buffer.from('{ "reason": "বাংলা" }', 'utf8');
const sig = crypto.createHmac('sha256', 'secret').update(raw).digest('hex');
const context = {helpers: {getBinaryDataBuffer: async () => raw}};
(async () => {
  for (const [signature, expected] of [[sig, true], ['0'.repeat(64), false], ['', false]]) {
    const out = await fn.call(context, require, {headers: {'x-cs-signature': signature}}, {CS_WEBHOOK_SECRET:'secret'});
    if (out[0].json.valid !== expected) process.exit(1);
  }
})().catch(() => process.exit(1));
"""
    result = subprocess.run(["node", "-e", harness, code], capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
