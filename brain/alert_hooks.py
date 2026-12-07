"""Translate brain events into best-effort C4 alert webhooks."""
import logging

from integrations.alerts.emitter import emit
from shared.config import settings
from shared.contracts import utc_now_iso


log = logging.getLogger(__name__)


def notify(event: str, agent_id: str, severity: str, reason: str,
           dollars_saved: float = 0.0, *, config=None) -> None:
    """Queue an event without letting alert failures interrupt the brain."""
    config = config or settings
    try:
        # The emitter owns the runtime enable/disable setting. An API update may
        # change it after this engine's immutable startup config was created.
        emit({"event": event, "agent_id": agent_id, "severity": severity,
              "reason": reason, "dollars_saved": dollars_saved,
              "dashboard_url": getattr(config, "dashboard_url", ""), "ts": utc_now_iso()})
    except Exception:
        log.warning("Could not queue a brain alert webhook")
