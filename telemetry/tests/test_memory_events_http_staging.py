"""Opt-in synthetic FJ-3 event test against an explicitly designated staging project."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4
import time

import pytest

from telemetry import memory
from telemetry.memory import MemoryDoc, SupabaseMemoryStore, events
from telemetry.memory.embed import Embedder
from shared.contracts import HealProposalRow, VerdictRow
from shared.store import SupabaseStore


def test_memory_events_http_staging(monkeypatch):
    url = os.environ.get("CS_TEST_SUPABASE_URL", "")
    key = os.environ.get("CS_TEST_SUPABASE_KEY", "")
    ref = os.environ.get("CS_TEST_SUPABASE_REF", "")
    if not (url and key and ref):
        pytest.skip("Supabase staging URL, service key and project ref are required")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname != f"{ref}.supabase.co"
            or parsed.username or parsed.password or parsed.port
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        pytest.fail("Staging URL does not match the explicitly selected project ref")

    from supabase import create_client

    _exercise_snapshot_events(create_client(url, key), monkeypatch)


def _exercise_snapshot_events(client, monkeypatch):
    tag = uuid4().hex
    verdict_id, report_id = f"verdict:fj3-test-{tag}", f"postmortem:fj3-test-{tag}"
    adapter = SupabaseMemoryStore(client, Embedder())
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    doc = MemoryDoc(verdict_id, "verdict", "synthetic", "synthetic-fj3", "Synthetic retry loop",
                    None, None, "2026-01-01T00:00:00Z")
    report = MemoryDoc(report_id, "postmortem", "synthetic", "synthetic-fj3",
                       "Symptoms: synthetic retry loop\nFix: bound retries", None, None,
                       "2026-01-01T00:00:00Z")
    assert adapter.get_doc(verdict_id) is None
    assert not client.table("memory_docs").select("doc_id").like("doc_id", report_id + "#%").execute().data
    assert not (client.table("memory_event_outbox").select("id")
                .in_("doc_id", [verdict_id, report_id]).execute().data)
    worker = events.SupabaseWorker(client, doc_ids={verdict_id, report_id})
    monkeypatch.setattr(events, "_worker", worker)
    try:
        memory.on_event({"event": "verdict", "action": "PAUSE", "doc": doc})
        memory.on_event({"event": "heal.applied", "doc_id": verdict_id, "fix": "bound retries"})
        memory.on_event({"event": "postmortem", "doc": report})
        assert events.flush(30)
        healed = adapter.get_doc(verdict_id)
        assert healed and healed.fix == "bound retries" and healed.outcome == "healed"
        chunks = client.table("memory_docs").select("doc_id").like("doc_id", report_id + "#%").execute().data
        assert chunks and all(row["doc_id"].startswith(report_id + "#") for row in chunks)
    finally:
        # Exact UUID namespace ensures the cleanup cannot affect normal documents.
        flushed = events.flush(30)
        if not worker.close(30):
            pytest.fail(f"Worker still active; synthetic namespace requires cleanup: {tag}")
        ids = [verdict_id]
        chunks = client.table("memory_docs").select("doc_id").like("doc_id", report_id + "#%").execute().data
        ids.extend(row["doc_id"] for row in chunks if row["doc_id"].startswith(report_id + "#"))
        client.table("memory_event_outbox").delete().in_("doc_id", [verdict_id, report_id]).execute()
        client.table("memory_docs").delete().in_("doc_id", ids).execute()
        assert not client.table("memory_docs").select("doc_id").in_("doc_id", ids).execute().data
        assert not (client.table("memory_event_outbox").select("id")
                    .in_("doc_id", [verdict_id, report_id]).execute().data)
        assert flushed, f"Synthetic events did not finish before timeout: {tag}"


def test_transactional_events_http_staging(monkeypatch):
    """Exercise actual source RPCs and shared worker with unique synthetic rows."""
    url = os.environ.get("CS_TEST_SUPABASE_URL", "")
    key = os.environ.get("CS_TEST_SUPABASE_KEY", "")
    ref = os.environ.get("CS_TEST_SUPABASE_REF", "")
    if not (url and key and ref):
        pytest.skip("Supabase staging URL, service key and project ref are required")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname != f"{ref}.supabase.co"
            or parsed.username or parsed.password or parsed.port
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        pytest.fail("Staging URL does not match the explicitly selected project ref")

    from supabase import create_client

    client = create_client(url, key)
    _exercise_transactional_events(client, monkeypatch)


def _exercise_transactional_events(client, monkeypatch):
    agent_id = "fj3-staging-" + uuid4().hex
    source = SupabaseStore.__new__(SupabaseStore)
    source._db = client
    adapter = SupabaseMemoryStore(client, Embedder())
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    worker = None
    try:
        row = VerdictRow(agent_id, "fallback", "PAUSE", 0.9, "token_spike", "synthetic retry loop")
        verdict_id = source.insert_verdict_with_memory_event(row, "synthetic staging test")
        doc_id = f"verdict:{verdict_id}"
        patch = {"memory": [{"op": "set", "key": "retries", "value": 3}]}
        source.write_memory_with_heal_event(agent_id, {"retries": 3}, "human", verdict_id, patch)
        manual_id = source.insert_verdict_with_memory_event(row, "synthetic manual heal")
        manual_doc_id = f"verdict:{manual_id}"
        manual_patch = {"memory": [{"op": "set", "key": "retries", "value": 2}]}
        proposal_id = source.insert_heal_proposal(
            HealProposalRow(agent_id, "memory_patch", manual_patch, 0.9, "pending", manual_id, 1, "synthetic"))
        source.apply_heal_proposal_with_memory_event(proposal_id, agent_id, {"retries": 2}, "human",
                                                      manual_id, manual_patch, "approved", 1)
        assert source.get_heal_proposal(proposal_id)["status"] == "applied"
        rejected_id = source.insert_heal_proposal(
            HealProposalRow(agent_id, "memory_patch", manual_patch, 0.9, "pending", manual_id, 2, "synthetic"))
        source.decide_heal_proposal(rejected_id, "rejected", "human", "synthetic rejection")
        with pytest.raises(ValueError, match="no longer pending"):
            source.decide_heal_proposal(rejected_id, "applied", "human", "late decision")
        assert source.get_heal_proposal(rejected_id)["status"] == "rejected"
        # Starting after source commits also exercises recovery after a worker restart.
        worker = events.SupabaseWorker(client, doc_ids={doc_id, manual_doc_id})
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            doc = adapter.get_doc(doc_id)
            manual_doc = adapter.get_doc(manual_doc_id)
            pending = (client.table("memory_event_outbox").select("id")
                       .in_("doc_id", [doc_id, manual_doc_id]).limit(1).execute().data)
            if doc and doc.outcome == "healed" and manual_doc and manual_doc.outcome == "healed" and not pending:
                break
            time.sleep(0.1)
        else:
            pytest.fail(f"Synthetic event did not finish; namespace: {agent_id}")
        assert json.loads(doc.fix) == patch
        assert json.loads(manual_doc.fix) == manual_patch
        assert "synthetic staging test" in doc.text
        assert worker.flush(5)
    finally:
        if worker is not None and not worker.close(30):
            pytest.fail(f"Worker still active; synthetic namespace requires cleanup: {agent_id}")
        verdicts = client.table("verdicts").select("id").eq("agent_id", agent_id).execute().data or []
        ids = [f"verdict:{row['id']}" for row in verdicts]
        if ids:
            client.table("memory_event_outbox").delete().in_("doc_id", ids).execute()
            client.table("memory_docs").delete().in_("doc_id", ids).execute()
        client.table("agent_memory").delete().eq("agent_id", agent_id).execute()
        client.table("heal_proposals").delete().eq("agent_id", agent_id).execute()
        client.table("verdicts").delete().eq("agent_id", agent_id).execute()
        assert not client.table("verdicts").select("id").eq("agent_id", agent_id).execute().data
        assert not client.table("agent_memory").select("id").eq("agent_id", agent_id).execute().data
        assert not client.table("heal_proposals").select("id").eq("agent_id", agent_id).execute().data
        if ids:
            assert not client.table("memory_event_outbox").select("id").in_("doc_id", ids).execute().data
            assert not client.table("memory_docs").select("doc_id").in_("doc_id", ids).execute().data


def _local_client():
    url = os.environ.get("FJ3_TEST_LOCAL_URL", "")
    key = os.environ.get("FJ3_TEST_LOCAL_KEY", "")
    if not (url and key):
        pytest.skip("Local Supabase URL and service token are required")
    parsed = urlsplit(url)
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.port != 54321
            or parsed.username or parsed.password or parsed.path not in ("", "/")
            or parsed.query or parsed.fragment):
        pytest.fail("Local test only accepts the explicitly selected loopback stack")
    from supabase import create_client
    return create_client(url, key)


def test_transactional_events_local_http(monkeypatch):
    """Run the source transaction flow against an explicitly selected local stack."""
    _exercise_transactional_events(_local_client(), monkeypatch)


def test_snapshot_events_local_http(monkeypatch):
    """Exercise direct submission, postmortem chunks and scoped cleanup locally."""
    _exercise_snapshot_events(_local_client(), monkeypatch)


def test_competing_heal_decisions_local_http():
    """Two real API clients cannot both apply and reject one proposal."""
    agent_id = "fj3-race-" + uuid4().hex
    first, second = SupabaseStore.__new__(SupabaseStore), SupabaseStore.__new__(SupabaseStore)
    first._db, second._db = _local_client(), _local_client()
    client = first._db
    barrier = Barrier(2)
    patch = {"memory": [{"op": "set", "key": "retries", "value": 3}]}
    try:
        row = VerdictRow(agent_id, "fallback", "PAUSE", 0.9, "token_spike", "synthetic race")
        verdict_id = first.insert_verdict_with_memory_event(row, "synthetic race")
        doc_id = f"verdict:{verdict_id}"
        client.table("agent_memory").insert(
            {"agent_id": agent_id, "version": 1, "content": '{"retries":1}', "edited_by": "human"}).execute()
        proposal_id = first.insert_heal_proposal(
            HealProposalRow(agent_id, "memory_patch", patch, 0.9, "pending", verdict_id, 1, "synthetic"))

        def apply():
            barrier.wait(timeout=5)
            try:
                first.apply_heal_proposal_with_memory_event(proposal_id, agent_id, {"retries": 3},
                                                             "human", verdict_id, patch, "approved", 1)
                return "applied"
            except ValueError:
                return "lost"

        def reject():
            barrier.wait(timeout=5)
            try:
                second.decide_heal_proposal(proposal_id, "rejected", "human", "rejected")
                return "rejected"
            except ValueError:
                return "lost"

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(apply), pool.submit(reject)]
            outcomes = [future.result(timeout=15) for future in futures]
        assert outcomes.count("lost") == 1
        status = first.get_heal_proposal(proposal_id)["status"]
        rows = client.table("agent_memory").select("version").eq("agent_id", agent_id).execute().data
        queued = client.table("memory_event_outbox").select("payload").eq("doc_id", doc_id).execute().data
        heal_count = sum(row["payload"]["event"] == "heal.applied" for row in queued)
        if status == "applied":
            assert "applied" in outcomes and len(rows) == 2 and heal_count == 1
        else:
            assert status == "rejected" and "rejected" in outcomes and len(rows) == 1 and heal_count == 0
    finally:
        verdicts = client.table("verdicts").select("id").eq("agent_id", agent_id).execute().data or []
        ids = [f"verdict:{row['id']}" for row in verdicts]
        if ids:
            client.table("memory_event_outbox").delete().in_("doc_id", ids).execute()
            client.table("memory_docs").delete().in_("doc_id", ids).execute()
        client.table("agent_memory").delete().eq("agent_id", agent_id).execute()
        client.table("heal_proposals").delete().eq("agent_id", agent_id).execute()
        client.table("verdicts").delete().eq("agent_id", agent_id).execute()
        assert not client.table("verdicts").select("id").eq("agent_id", agent_id).execute().data
