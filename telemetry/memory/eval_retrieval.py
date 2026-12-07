"""Leave-one-incident-out retrieval evaluation on synthetic labelled incidents."""
import argparse
from contextlib import closing
import json
from pathlib import Path
from functools import lru_cache

from shared.store import LocalStore
from . import Embedder, MemoryDoc, SqliteMemoryStore
from .chunking import chunk_doc


DATASET = Path(__file__).resolve().parents[2] / "brain" / "eval_data" / "incidents.jsonl"


def symptoms(row: dict) -> str:
    """Extract observed input only; labels, family and author notes never enter queries."""
    if row.get("symptoms"):
        return str(row["symptoms"])
    finding = row.get("finding", {}).get("text", "")
    prompts = list(dict.fromkeys(str(item.get("prompt", "")) for item in row.get("prompts", [])))
    tools = list(dict.fromkeys(f"{item.get('tool', '')} {item.get('status', '')}"
                               for item in row.get("tools", [])))
    return "\n".join(part for part in [finding, *prompts, *tools] if part).strip()


def load_rows(path: Path) -> list[dict]:
    """Load labelled incidents and reject ambiguous IDs or missing observations."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    ids = set()
    for row in rows:
        if not row.get("id") or row["id"] in ids or not row.get("family") or not symptoms(row):
            raise ValueError("Each incident needs a unique id, family and observed symptoms")
        ids.add(row["id"])
    if len(rows) < 2:
        raise ValueError("Leave-one-out evaluation needs at least two incidents")
    return rows


class CachedEmbedder:
    """Reuse identical vectors across folds so live-provider evaluation stays bounded."""
    def __init__(self, embedder: Embedder):
        self.provider = embedder.provider
        self.model = embedder.model
        self.vector = lru_cache(maxsize=None)(embedder.vector)


def evaluate(rows: list[dict], embedder: Embedder) -> dict[str, dict[str, float]]:
    """Measure four retrieval variants, excluding every held-out incident chunk."""
    if len(rows) < 2:
        raise ValueError("Leave-one-out evaluation needs at least two incidents")
    cached = CachedEmbedder(embedder)
    docs = [MemoryDoc(str(row["id"]), "incident", row.get("snapshot", {}).get("agent_id"),
                      row["family"], symptoms(row), None, None, "") for row in rows]
    result = {}
    for variant in ("vector", "keyword", "hybrid", "hybrid+context"):
        mode = "hybrid" if variant == "hybrid+context" else variant
        indexed_docs = [chunk_doc(doc) if variant == "hybrid+context" else [doc] for doc in docs]
        hit1 = hit3 = reciprocal = 0.0
        for held_out, query_doc in enumerate(docs):
            backend = LocalStore(":memory:")
            with closing(backend._conn):
                store = SqliteMemoryStore(backend, cached)
                sources = {}
                for index, parts in enumerate(indexed_docs):
                    if index == held_out:
                        continue
                    for part in parts:
                        sources[part.doc_id] = index
                        store.index_doc(part)
                # Up to 100 candidates come from the union of two top-50 lists.
                matches = store.search_similar(query_doc.text, k=100, mode=mode)
                unique = []
                seen = set()
                for match in matches:
                    source = sources[match.doc.doc_id]
                    if source not in seen:
                        seen.add(source)
                        unique.append(match)
                rank = next((rank for rank, match in enumerate(unique, 1)
                             if match.doc.pattern == query_doc.pattern), None)
                if rank is not None:
                    hit1 += rank == 1
                    hit3 += rank <= 3
                    reciprocal += 1 / rank
        result[variant] = {"hit@1": hit1 / len(docs), "hit@3": hit3 / len(docs),
                           "MRR": reciprocal / len(docs)}
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--provider", choices=["hash", "ollama"], default="hash")
    parser.add_argument("--model", default="")
    args = parser.parse_args()
    model = args.model or {"hash": "hash-ngram-v2", "ollama": "nomic-embed-text"}[args.provider]
    rows = load_rows(args.dataset)
    print(f"Incidents: {len(rows)}; provider: {args.provider}; model: {model}", flush=True)
    print("| Method | hit@1 | hit@3 | MRR |", flush=True)
    print("|---|---:|---:|---:|", flush=True)
    for variant, metrics in evaluate(rows, Embedder(args.provider, model)).items():
        print(f"| {variant} | {metrics['hit@1']:.4f} | {metrics['hit@3']:.4f} | {metrics['MRR']:.4f} |")


if __name__ == "__main__":
    main()
