"""Build bounded contextual documents for incident-memory indexing."""
from dataclasses import replace
import re
import textwrap
from collections.abc import Mapping

from . import MemoryDoc


def build_header(meta: MemoryDoc | Mapping) -> str:
    """Return a one-line context header with stable field order."""
    values = []
    for name in ("agent_id", "pattern", "outcome"):
        value = meta.get(name) if isinstance(meta, Mapping) else getattr(meta, name)
        safe = "_".join(str(value or "unknown").replace("[", "(").replace("]", ")").split())
        values.append(safe)
    return f"[agent={values[0]} pattern={values[1]} outcome={values[2]}] "


def split_postmortem(text: str, max_chars: int = 800) -> list[str]:
    """Split at section headings, then wrap oversized sections at word boundaries."""
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    sections = []
    current = []
    for line in text.splitlines():
        heading = re.match(r"^\s*(?:#{1,6}\s+|(?:symptoms|root cause|fix|impact)\s*:)", line, re.I)
        if heading and current:
            sections.append("\n".join(current).strip())
            current = []
        current.append(line)
    sections.append("\n".join(current).strip())
    return [chunk for section in sections for chunk in textwrap.wrap(
        section, width=max_chars, replace_whitespace=False, expand_tabs=False,
        break_long_words=True, break_on_hyphens=False)]


def chunk_doc(doc: MemoryDoc, max_chars: int = 800) -> list[MemoryDoc]:
    """Return contextual chunks with stable IDs and a total size limit per chunk."""
    header = build_header(doc)
    if len(header) >= max_chars:
        raise ValueError("Context header leaves no room for document text")
    return [replace(doc, doc_id=f"{doc.doc_id}#{index}", text=header + text)
            for index, text in enumerate(split_postmortem(doc.text, max_chars - len(header)))]
