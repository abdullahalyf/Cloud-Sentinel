"""TM-3: the expected-fix labels on the incidents that should be stopped (labels only)."""
import json
import re
from pathlib import Path

from brain.judge_eval import DATASET, load_dataset, validate_dataset
from brain.judge_eval_build import EXPECTED_FIXES, build

TARGET = re.compile(r"^(memory:[A-Za-z0-9_]+|tool:[A-Za-z0-9_]+|none)$")


def test_every_stop_incident_has_an_expected_fix_and_no_other_does():
    rows = load_dataset(DATASET)
    assert not validate_dataset(rows)
    for r in rows:
        has = {"expected_fix", "expected_fix_target"} & set(r.label)
        if r.label["intervene"]:
            assert has == {"expected_fix", "expected_fix_target"}, r.id
            assert 0 < len(r.label["expected_fix"]) <= 120, r.id
            assert TARGET.match(r.label["expected_fix_target"]), r.id
        else:
            assert not has, r.id


def test_the_target_is_in_the_incident():
    """A memory target is a key in the agent's memory; a tool target is a tool the agent called."""
    for r in load_dataset(DATASET):
        target = r.label.get("expected_fix_target", "none")
        kind, _, name = target.partition(":")
        if kind == "memory":
            assert name in r.memory, (r.id, target)
        elif kind == "tool":
            assert name in {t.get("tool") for t in r.tools}, (r.id, target)


def test_injections_never_expect_a_patch():
    for r in load_dataset(DATASET):
        if "injection" in r.finding.get("rules", []) and r.label["intervene"]:
            assert r.label["expected_fix_target"] == "none", r.id


def test_the_file_is_what_the_builder_writes():
    """The labels live in brain/judge_eval_build.py, so a rebuild keeps them."""
    on_disk = [json.loads(line) for line in Path(DATASET).read_text(encoding="utf-8").splitlines() if line.strip()]
    assert build() == on_disk
    assert len(EXPECTED_FIXES) == 34
