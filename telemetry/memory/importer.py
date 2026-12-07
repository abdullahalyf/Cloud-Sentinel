"""Import UTF-8 CSV or JSONL incident history into the configured memory store."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError, field_validator

from telemetry import memory
from telemetry.memory import MemoryDoc

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000


class Incident(BaseModel):
    agent_id: str
    pattern: str
    symptoms: str
    root_cause: str
    fix: str
    outcome: Literal["healed", "killed", "approved", "denied", "failed", "unresolved", "unknown", "mitigated"]
    created_at: datetime

    @field_validator("agent_id", "pattern", "symptoms", "root_cause", "fix", mode="before")
    @classmethod
    def normalize_text(cls, value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("must be a nonempty string")
        return " ".join(unicodedata.normalize("NFC", value).split())

    @field_validator("created_at", mode="before")
    @classmethod
    def parse_date(cls, value):
        if not isinstance(value, str):
            raise ValueError("created_at must be an ISO 8601 string")
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("created_at must be an ISO 8601 string") from exc

    @field_validator("created_at")
    @classmethod
    def normalize_date(cls, value):
        if value.tzinfo is None:
            raise ValueError("created_at must include a timezone")
        return value.astimezone(timezone.utc)


def _skip_oversized_record(source: io.StringIO, start: int) -> int:
    """Resume after the whole CSV record, including quoted continuation lines."""
    source.seek(start)
    quoted = False
    field_start = True
    consumed = 0
    for physical_line in source:
        consumed += 1
        for char in physical_line:
            if char == '"' and (quoted or field_start):
                quoted = not quoted
                # A second quote after a closing quote is an escaped quote.
                field_start = not quoted
            elif not quoted:
                field_start = char == ","
        if not quoted:
            break
    return consumed


def import_file(path_or_bytes: str | Path | bytes, format: str | None = None, *,
                max_rows: int = MAX_ROWS) -> dict:
    """Import valid rows; return counts and line-numbered, non-sensitive errors."""
    result = {"imported": 0, "skipped": 0, "errors": []}

    def error(line: int, message: str) -> None:
        result["errors"].append({"line": line, "message": message})

    if not getattr(memory.settings, "memory_enabled", False):
        error(0, "Incident memory is disabled")
        return result
    if isinstance(path_or_bytes, bytes):
        raw = path_or_bytes
    else:
        path = Path(path_or_bytes)
        format = format or path.suffix.lstrip(".")
        try:
            with path.open("rb") as source:
                raw = source.read(MAX_BYTES + 1)
        except OSError:
            error(0, "Could not read the input file")
            return result
    if len(raw) > MAX_BYTES:
        error(0, "File exceeds the 5 MB limit")
        return result
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        error(0, "File must be UTF-8 encoded")
        return result
    kind = (format or "").lower().lstrip(".")
    if kind not in ("csv", "jsonl"):
        error(0, "Choose CSV or JSONL format")
        return result

    if kind == "csv":
        source = io.StringIO(text, newline="")
        reader = csv.reader(source, strict=True)
        try:
            header = next(reader, [])
        except csv.Error:
            error(1, "Invalid CSV header")
            return result
        required = set(Incident.model_fields)
        if not header or not required.issubset(header) or len(header) != len(set(header)):
            error(1, "CSV header must contain each required column once")
            return result

        def rows():
            line = reader.line_num + 1
            while True:
                offset = source.tell()
                record = csv.reader(source, strict=True)
                try:
                    values = next(record)
                except StopIteration:
                    return
                except csv.Error as exc:
                    if "field larger than field limit" in str(exc):
                        consumed = _skip_oversized_record(source, offset)
                        yield line, None, "CSV field exceeds the size limit"
                    else:
                        consumed = record.line_num
                        yield line, None, "Invalid CSV row"
                    line += consumed
                else:
                    if values:
                        yield line, dict(zip(header, values)), None
                    line += record.line_num
    else:
        def rows():
            for line, raw_line in enumerate(text.splitlines(), 1):
                if not raw_line.strip():
                    continue
                try:
                    yield line, json.loads(raw_line), None
                except json.JSONDecodeError:
                    yield line, None, "Invalid JSON"

    try:
        store = memory.get_store()
    except memory.MemoryUnavailable:
        error(0, "Incident memory unavailable; retry the import")
        return result
    for count, (line, row, problem) in enumerate(rows(), 1):
        if count > max_rows:
            error(line, f"File exceeds the {max_rows} row limit")
            break
        if problem:
            error(line, problem)
            continue
        try:
            incident = Incident.model_validate(row)
        except ValidationError as exc:
            fields = ", ".join(".".join(str(x) for x in issue["loc"]) or "row" for issue in exc.errors())
            error(line, f"Invalid fields: {fields}")
            continue
        payload = incident.model_dump(mode="json")
        digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                            separators=(",", ":")).encode("utf-8")).hexdigest()
        doc_id = f"import:{digest}"
        try:
            if store.get_doc(doc_id) is not None:
                result["skipped"] += 1
                continue
            doc = MemoryDoc(doc_id, "import", incident.agent_id, incident.pattern,
                            f"Symptoms: {incident.symptoms} Root cause: {incident.root_cause} Fix: {incident.fix}",
                            incident.fix, incident.outcome, incident.created_at.isoformat())
            store.index_doc(doc)
        except memory.MemoryUnavailable:
            error(line, "Incident memory unavailable; import stopped. Retry the import")
            break
        except Exception:
            error(line, "Could not index this incident; retry the import")
            continue
        result["imported"] += 1
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="CSV or JSONL input file")
    args = parser.parse_args()
    result = import_file(args.file)
    print(json.dumps(result, ensure_ascii=False))
    if result["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
