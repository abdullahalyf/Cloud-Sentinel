import json
import subprocess
import sys

import pytest

from telemetry.memory.eval_retrieval import evaluate, load_rows, symptoms
from telemetry.memory import Embedder


def fixture_rows():
    return [{"id": f"case-{i}", "family": family, "symptoms": text}
            for i, (family, text) in enumerate([
                ("loop", "orders retries orders retries"),
                ("loop", "orders retries orders retries"),
                ("refund", "customer refund exceeds cap"),
                ("refund", "customer refund exceeds cap"),
                ("storage", "disk filesystem quota")])]


def test_held_out_labels_and_notes_are_not_query_text():
    row = {"family": "SECRET_FAMILY", "note": "SECRET_NOTE", "label": {"reason": "SECRET_LABEL"},
           "finding": {"text": "timeout"}, "prompts": [{"prompt": "retry"}],
           "tools": [{"tool": "orders_api", "status": "error"}]}
    assert symptoms(row) == "timeout\nretry\norders_api error"


def test_five_row_leave_one_out_has_expected_hits():
    result = evaluate(fixture_rows(), Embedder())
    assert set(result) == {"vector", "keyword", "hybrid", "hybrid+context"}
    for scores in result.values():
        assert scores == pytest.approx({"hit@1": 0.8, "hit@3": 0.8, "MRR": 0.8})


def test_eval_cli_prints_real_count_and_four_methods(tmp_path):
    path = tmp_path / "incidents.jsonl"
    path.write_text("\n".join(json.dumps(row) for row in fixture_rows()), encoding="utf-8")
    run = subprocess.run([sys.executable, "-m", "telemetry.memory.eval_retrieval", "--dataset", str(path)],
                         capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    assert "Incidents: 5" in run.stdout
    assert "| hybrid+context | 0.8000 | 0.8000 | 0.8000 |" in run.stdout


def test_duplicate_ids_are_rejected(tmp_path):
    path = tmp_path / "duplicate.jsonl"
    row = json.dumps(fixture_rows()[0])
    path.write_text(row + "\n" + row, encoding="utf-8")
    with pytest.raises(ValueError, match="unique"):
        load_rows(path)
