import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from integrations.storage import archive_report
from integrations.storage.archive import latest_archive_url
from integrations.storage import __main__ as cli
from shared.contracts import postmortem_report, postmortem_root_cause
from shared.store import LocalStore, SupabaseStore


def example():
    return postmortem_report(42, "synthetic", postmortem_root_cause("loop", "infinite_loop", "retry"),
                             [], [], {"usd_saved": 2}, {})


class Bucket:
    def __init__(self, fail=None):
        self.files = {}
        self.fail = fail

    def upload(self, path, content, options):
        if self.fail == "upload" or (self.fail == "publish" and path.endswith("/latest.txt")):
            raise RuntimeError("private secret and URL")
        self.files[path] = (content, options)

    def download(self, path):
        return self.files[path][0]

    def create_signed_url(self, path, expires):
        assert path in self.files and expires in (60, 3600)
        if self.fail == "sign":
            raise RuntimeError("private secret and URL")
        return {"signedURL": f"https://storage.example/{path}"}


def remote(bucket, public=False):
    store = SupabaseStore.__new__(SupabaseStore)
    store._db = SimpleNamespace(storage=SimpleNamespace(from_=lambda name: bucket if name == "postmortems" else None,
                                                          get_bucket=lambda name: SimpleNamespace(public=public)))
    return store


def test_local_archive_and_repeat(tmp_path):
    report = example()
    store = LocalStore(":memory:")
    first = archive_report(report, store=store, directory=tmp_path)
    second = archive_report(report, store=store, directory=tmp_path)
    assert first["backend"] == "local" and first["archive_url"] is None
    assert first["directory"] != second["directory"]
    assert json.loads((Path(first["directory"]) / "report.json").read_text(encoding="utf-8")) == report
    assert "Incident 42" in (Path(first["directory"]) / "report.md").read_text(encoding="utf-8")


def test_remote_upload_and_signed_url(tmp_path):
    bucket = Bucket()
    result = archive_report(example(), store=remote(bucket), directory=tmp_path, expires_in=60)
    prefix = result["object_prefix"]
    assert result["backend"] == "supabase" and result["archive_url"].endswith(f"/{prefix}/report.md")
    assert set(bucket.files) == {f"{prefix}/report.json", f"{prefix}/report.md", "incidents/42/latest.txt"}
    assert json.loads(bucket.files[f"{prefix}/report.json"][0]) == example()
    assert bucket.files[f"{prefix}/report.md"][1]["content-type"].startswith("text/markdown")


def test_api_link_tracks_only_completed_revisions(tmp_path):
    bucket = Bucket()
    store = remote(bucket)
    assert latest_archive_url(store, 42) is None
    first = archive_report(example(), store=store, directory=tmp_path)
    bucket.fail = "publish"
    assert archive_report(example(), store=store, directory=tmp_path)["error"]
    assert latest_archive_url(store, 42) == first["archive_url"]
    bucket.fail = None
    second = archive_report(example(), store=store, directory=tmp_path)
    assert latest_archive_url(store, 42) == second["archive_url"] != first["archive_url"]
    assert latest_archive_url(remote(bucket, public=True), 42) is None
    assert latest_archive_url(store, 41) is None
    bucket.files["incidents/42/latest.txt"] = (b"../41", {})
    assert latest_archive_url(store, 42) is None


@pytest.mark.parametrize("failure", ["upload", "sign"])
def test_remote_failure_keeps_local_and_redacts_error(tmp_path, failure):
    result = archive_report(example(), store=remote(Bucket(failure)), directory=tmp_path, expires_in=60)
    assert result["backend"] == "local" and result["archive_url"] is None
    assert "secret" not in result["error"] and "URL" not in result["error"]
    assert (Path(result["directory"]) / "report.json").exists()


def test_public_bucket_is_never_uploaded(tmp_path):
    bucket = Bucket()
    result = archive_report(example(), store=remote(bucket, public=True), directory=tmp_path)
    assert result["backend"] == "local" and result["error"]
    assert bucket.files == {}


@pytest.mark.parametrize("incident", [0, -1, "../42", True])
def test_invalid_incident_rejected(tmp_path, incident):
    with pytest.raises(ValueError):
        archive_report({"incident_id": incident}, store=LocalStore(":memory:"), directory=tmp_path)
    assert not list(tmp_path.iterdir())


def test_cli_unknown_incident(monkeypatch, capsys):
    monkeypatch.setattr(cli, "get_store", lambda: LocalStore(":memory:"))
    monkeypatch.setattr("sys.argv", ["storage", "archive", "--incident-id", "42"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 1
    assert "not found" in capsys.readouterr().err


def test_cli_archives_without_memory_side_effect(monkeypatch, capsys, tmp_path):
    store = LocalStore(":memory:")
    monkeypatch.setattr(cli, "get_store", lambda: store)

    def build(actual_store, incident_id, *, _index_memory):
        assert actual_store is store and incident_id == 42 and _index_memory is False
        return example()

    monkeypatch.setattr(cli, "build_postmortem", build)
    monkeypatch.setattr("sys.argv", ["storage", "archive", "--incident-id", "42", "--directory", str(tmp_path)])
    assert cli.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["backend"] == "local" and Path(result["directory"], "report.md").exists()
