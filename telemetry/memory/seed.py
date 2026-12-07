"""Seed fictional ShopBD incidents for a local or staging demo."""
import argparse
import json
from contextlib import nullcontext
from pathlib import Path

from shared.config import settings
from . import MemoryDoc, SqliteMemoryStore, get_store


DEMO_FILE = Path(__file__).with_name("seed_data") / "demo_incidents.jsonl"


def demo_documents() -> list[MemoryDoc]:
    """Load the bundled synthetic records with stable, namespaced document IDs."""
    records = [json.loads(line) for line in DEMO_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = [record["id"] for record in records]
    if len(ids) != len(set(ids)) or any(record["source"] != "synthetic" for record in records):
        raise ValueError("Demo incidents must be synthetic and have unique IDs")
    return [MemoryDoc(
        doc_id=f"demo:shopbd:{record['id']}", kind="incident", agent_id=record["agent_id"],
        pattern=record["pattern"],
        text=f"{record['symptoms']} Root cause: {record['root_cause']} Fix: {record['fix']}",
        fix=record["fix"], outcome=record["outcome"], created_at=record["created_at"])
        for record in records]


def seed_demo(*, force: bool = False) -> int:
    """Seed enabled memory when empty; force upserts only bundled demo IDs.

    If a provider or store fails partway through, the exception propagates.
    Rerun with force to complete the deterministic set safely.
    """
    if not settings.memory_enabled:
        return 0
    docs = demo_documents()
    store = get_store()
    lock = store.lock if isinstance(store, SqliteMemoryStore) else nullcontext()
    with lock:
        if not force:
            if isinstance(store, SqliteMemoryStore):
                existing = store.db.execute("SELECT 1 FROM memory_docs LIMIT 1").fetchone()
            else:
                existing = store.client.table("memory_docs").select("doc_id").limit(1).execute().data
            if existing:
                return 0
        for doc in docs:
            store.index_doc(doc)
    return len(docs)


def ensure_demo_seed() -> int:
    """Seed an enabled, empty memory and return the number of documents written."""
    return seed_demo()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", required=True, help="seed synthetic ShopBD incidents")
    parser.add_argument("--force", action="store_true", help="upsert demo IDs even when memory is nonempty")
    args = parser.parse_args()
    count = seed_demo(force=args.force)
    print(f"Seeded {count} synthetic ShopBD incidents" if count else "Memory disabled or already contains documents; no incidents seeded")


if __name__ == "__main__":
    main()
