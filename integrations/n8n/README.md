# Signed alert workflow

The workflow receives C4 webhooks, checks HMAC-SHA256 over the raw request body,
and routes valid critical and warning alerts to a Slack channel. Invalid signatures
receive HTTP 401. The workflow is shipped inactive and its Slack nodes require a
Slack credential to be selected in n8n. No credential or webhook URL is bundled.

The workflow also includes a disabled optional SMTP email node for both severity
branches. To enable it, configure `CS_ALERT_EMAIL_FROM` and `CS_ALERT_EMAIL_TO`,
select an SMTP credential in n8n, enable the node, and republish the workflow.
Email delivery requires a real SMTP service and recipient; it has not been
verified against one. Slack remains the tested delivery path.

## Local setup

1. Install and start Docker Desktop. Set `CS_WEBHOOK_SECRET` and
   `CS_ALERT_SLACK_CHANNEL` in your shell, using a test Slack channel ID.
2. From the repository root run
   `docker compose -f integrations/n8n/docker-compose.n8n.yml up -d`.
   Open `http://localhost:5678` and complete n8n's first-run setup.
3. Import `cloudsentinel-alerts.workflow.json`. Connect a Slack credential to
   both Slack nodes, verify their channel selection, then publish the workflow.
4. In the application's local `.env`, set `CS_ALERTS_ENABLED=true`,
   `CS_WEBHOOK_URL` to the n8n production webhook URL and `CS_WEBHOOK_SECRET`
   to the same secret. Run `python -m integrations.alerts.demo`. Check Slack
   and n8n execution history for the synthetic alert.

The n8n service binds to localhost. The Code node reads the shared secret from
the container environment and requires the built-in `crypto` module. The compose
file enables environment access for workflow nodes. Use this configuration only
for a trusted local development instance. If task runners are moved to a
separate container, pass the necessary settings and secret to that runner too.

## Publish local environment to the internet

For a short development test, use the webhook-only filter before cloudflared.
The filter accepts only `POST /webhook/cloudsentinel`, limits the request body
to 16 KiB, and forwards the signature and raw body to n8n. Other routes,
including the n8n UI, return 404. The n8n workflow verifies the HMAC; a tunnel
URL is public and is not itself an authentication mechanism.

With Docker running, start the n8n service from the repository root using a
fixed project name and the same environment variables as above:

```bash
docker compose -p fj6-slack-test -f integrations/n8n/docker-compose.n8n.yml up -d
docker run -d --rm --name fj6-webhook-filter --network fj6-slack-test_default \
  --entrypoint node -v "$(pwd)/integrations/n8n/webhook-filter.cjs:/tmp/webhook-filter.cjs:ro" \
  n8nio/n8n:1.123.106 /tmp/webhook-filter.cjs
docker run -d --rm --name fj6-cloudflared --network fj6-slack-test_default \
  cloudflare/cloudflared:latest tunnel --no-autoupdate --url http://fj6-webhook-filter:5679
docker logs fj6-cloudflared
```

Set the sender's `CS_WEBHOOK_URL` to the generated HTTPS URL followed by
`/webhook/cloudsentinel`; keep `CS_WEBHOOK_SECRET` the same as in n8n. These
commands use a POSIX shell. Keep the tunnel open only during testing, then run
`docker stop fj6-cloudflared fj6-webhook-filter`. Do not commit the URL or secret.

## Delivery verification

On 2026-12-01, the headless `brain.demo_runner.run_demo()` ran with alerts enabled
against a temporary Cloudflare Quick Tunnel, the filter above, the pinned local
n8n container, and a dedicated Slack test channel. It detected beta's semantic
loop and paused beta. Both `incident.opened` (WARN) and `agent.paused` (CRITICAL)
appeared in Slack. Measured from demo invocation to the n8n webhook responses,
the two requests completed in 0.688 s and 1.235 s respectively; Slack messages
were separately observed in the channel. This is one local test, not a latency
guarantee or a test of the hosted Render backend. The demo runs on a virtual
clock and reported 6 virtual seconds; the numbers above are wall-clock times.

The tunnel returned 404 for the n8n UI path and 401 for an invalid webhook
signature. The tunnel and filter were stopped after the test. The current demo
messages have an empty dashboard link because a public dashboard URL is not
configured in the shared settings.

![Slack warning and critical alerts from the 3 AM demo](slack-delivery.jpg)

The exported workflow imported successfully into the pinned n8n version in an
isolated local container. Invalid signatures returned 401. A valid synthetic
request returned 200 when the Slack nodes were replaced with no-ops in that test.
The sender retries one timeout or 5xx response. A timeout after Slack receives a
message can produce a duplicate. Queue processing finishes without guaranteeing
Slack delivery; inspect n8n and Slack to confirm it. Validate the workflow again
in the target n8n and Slack environment before relying on it.
# Runtime alert configuration

`integrations.alerts.emitter.configure(enabled=None, webhook_url=None, min_severity=None)`
updates only the specified settings in the running process. An empty webhook URL
disables delivery; the signing secret remains in `CS_WEBHOOK_SECRET` and is never
accepted by this function. Overrides are lost when the process restarts.
`send_test(timeout=3.0)` sends one signed synthetic event immediately, even when
alerts are disabled, and returns `{"ok": bool, "status": int | None, "error": str}`.
It does not expose the URL or secret in error messages.
