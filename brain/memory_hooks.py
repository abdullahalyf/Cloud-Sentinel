"""Best-effort bridge from completed brain events to incident memory."""
import json
import logging
from dataclasses import asdict

from shared.config import settings
from shared.contracts import postmortem_markdown, utc_now_iso

log = logging.getLogger(__name__)


def start() -> None:
    """Recover locally persisted indexing events when the brain starts."""
    if not getattr(settings, "memory_enabled", False):
        return
    try:
        from telemetry.memory.events import start as start_worker
        start_worker()
    except Exception:
        log.exception("Could not start memory event recovery")


start()


def verdict(verdict_id, row, symptoms: str, config=None) -> None:
    cfg = config or settings
    if not getattr(cfg, "memory_enabled", False) or not verdict_id or row.action not in ("PAUSE", "KILL"):
        return
    try:
        from telemetry.memory import MemoryDoc, on_event

        text = f"Symptoms: {symptoms}\nReason: {row.reason}"
        if row.suggested_fix:
            text += f"\nSuggested fix (not yet applied): {row.suggested_fix}"
        doc = MemoryDoc(f"verdict:{verdict_id}", "verdict", row.agent_id, row.pattern,
                        text, None, None, row.created_at)
        on_event({"event": "verdict", "action": row.action, "doc": doc})
    except Exception:
        log.warning("Could not queue verdict memory")


def healed(verdict_id, patch, config=None) -> None:
    cfg = config or settings
    if not getattr(cfg, "memory_enabled", False) or not verdict_id or not patch:
        return
    try:
        from telemetry.memory import on_event

        fix = json.dumps(patch, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        on_event({"event": "heal.applied", "doc_id": f"verdict:{verdict_id}", "fix": fix})
    except Exception:
        log.warning("Could not queue heal memory")


def request_postmortem(incident_id: int, store, config=None) -> None:
    cfg = config or settings
    if not getattr(cfg, "memory_enabled", False):
        return
    try:
        store.request_postmortem_memory(incident_id)
        from telemetry.memory.events import start as start_worker
        start_worker()._wake.set()
    except Exception as exc:
        raise RuntimeError("Postmortem memory event was not durably accepted") from exc


def postmortem_doc(report: dict):
    from telemetry.memory import MemoryDoc
    root = report.get("root_cause") or {}
    return MemoryDoc(f"postmortem:{report['incident_id']}", "postmortem", report.get("agent_id"),
                     root.get("pattern"), postmortem_markdown(report), None, None, utc_now_iso())


def postmortem(report: dict, store, config=None) -> None:
    cfg = config or settings
    if not getattr(cfg, "memory_enabled", False) or not report or not report.get("incident_id"):
        return
    try:
        from telemetry.memory.events import start as start_worker
        doc = postmortem_doc(report)
        store.write_postmortem_with_memory_event(report, asdict(doc))
        # The durable transaction already committed. A worker can recover it
        # on startup even if this process exits before waking the worker.
        try:
            start_worker()._wake.set()
        except Exception:
            log.warning("Postmortem saved; worker will recover its event on restart")
    except Exception as exc:
        log.warning("Could not queue postmortem memory")
        raise RuntimeError("Postmortem memory event was not durably accepted") from exc
