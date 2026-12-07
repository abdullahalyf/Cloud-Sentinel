"""Queue one synthetic alert using the configured webhook settings."""
from datetime import datetime, timezone

from shared.config import settings
from .emitter import emit, flush


def main() -> None:
    if not settings.alerts_enabled or not settings.webhook_url or not settings.webhook_secret:
        raise SystemExit("Enable alerts and configure the webhook URL and secret first")
    emit({"event": "agent.paused", "agent_id": "demo-beta", "severity": "warn",
          "reason": "Synthetic demo: repeated order API retries", "dollars_saved": 1.23,
          "dashboard_url": "https://example.invalid/agents/demo-beta",
          "ts": datetime.now(timezone.utc).isoformat()})
    if not flush(10):
        raise SystemExit("Alert queue did not finish before the timeout")
    print("Synthetic alert processing completed; check the receiver for delivery.")


if __name__ == "__main__":
    main()
