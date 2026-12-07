# CloudSentinel: Final Round Plan (Team HECTORS)

**Final:** Saturday 26 Dec 2026 · DIU Ashulia Campus · Domain: InfraSphere AI / AgentOps
**Owner of this plan:** Taseen (team lead)
**Files in this folder:**

| File | Who | Focus |
|---|---|---|
| `README.md` (this file) | everyone | the why, the rules, the timeline, the contracts between people |
| `TASKS-FOJLE.md` | Fojle (**~50% of the work**) | data + integrations: incident memory (pgvector + hybrid search), embeddings, bulk import, DuckDB warehouse, object storage, alert webhooks + n8n, tunnel, demo seed data |
| `TASKS-TAMJID.md` | Tamjid (**~25%**) | brain: RAG-aware judge + ablation, Ollama + OpenAI-compatible providers, new API endpoints, MCP upgrades |
| `TASKS-ALIF.md` | Alif (**~25%**) | design + dashboard: Figma, design system, new screens, final pitch deck visuals |
| [TASKS-ORIN.md](TASKS-ORIN.md) | Orin | Read-only report on open and merged feature PRs and their CI results for Taseen |

> **For AI agents (Claude Code, Codex, Antigravity):** read this README first, then only your owner's TASKS file. Respect folder ownership and the contracts in section 5. Never change another owner's folder without the change being listed in a contract.

---

## 1. Why we are doing this

Our preliminary submission scored **171 / 215** ("Master" level). The missing points are not about polish. They are features we did not build yet:

| Area | We have | Missing because |
|---|---|---|
| AI-Native Build | 78 / 110 | no RAG (17 pts), only 3 model families (6 pts), MCP "servers used" + "reuse" (9 pts) |
| Data Lifecycle | 16 / 25 | no vector DB, no warehouse, only 1 storage target, no tunnel, few data source types |
| Proof | 22 / 25 | no Figma / design link |
| Pre-judgment extras | — | no local LLM (Ollama), no n8n workflow, few frontend AI builders, 1 AI-DLC framework |

Every one of these can be a **real feature that makes CloudSentinel better**, not a checkbox. That is the only way we add them.

## 2. The golden rule: built, merged, measured, then claimed

We won the preliminary round on credibility ("measured, not just claimed"). Keep it:

1. A feature counts only when it is **merged to the official repo, tested, and documented** for the final submission. Team implementation and verification happen on the fork's `final-dev` first.
2. Every AI feature ships with a **measured number** (accuracy, latency, cost) and the **exact command** that reproduces it.
3. We tick a portal box **only after** step 1 and 2. If a feature is not finished by the freeze, we describe it under "Planned next", never as "used".
4. If a number gets worse (e.g. RAG lowers accuracy), we **report it honestly** and explain. Judges respect that more than a perfect-looking table.

## 3. New features at a glance (what the product gains)

| # | Feature | Product value | Owner(s) | Est. points |
|---|---|---|---|---|
| F1 | **Incident memory (RAG)**: past incidents, verdicts, fixes and post-mortems are embedded and retrieved when a new agent misbehaves | the judge says "seen this before, fixed by X", better root cause and faster heal | Fojle (store, search) + Tamjid (judge use) + Alif (UI) | ~17 AI + 3–5 data/pre-judge |
| F2 | **Ollama local judge** (offline, privacy-safe) | no agent data leaves the machine; works with zero API keys but still real AI | Tamjid | ~6 AI + ~13 pre-judge |
| F3 | **OpenAI-compatible judge provider** (OpenAI / DeepSeek / Groq / OpenRouter) | customers bring their own model; we compare providers on the same eval | Tamjid | ~3–6 AI |
| F4 | **Alerts → n8n** (Slack / email escalation via outbound webhooks) | on-call humans get paged at 3 AM | Fojle (emitter + n8n) + Tamjid (2-line hook in engine, API) + Alif (settings UI) | ~4–6 pre-judge |
| F5 | **Analytics warehouse** (spans → Parquet → DuckDB reports) | weekly cost and incident reports without loading production DB | Fojle | ~3–5 data |
| F6 | **Post-mortem archive in object storage** (Supabase Storage, S3-compatible) | durable, shareable incident reports | Fojle | ~1–2 data |
| F7 | **Bulk import of past incidents** (CSV / JSONL upload) | seed the incident memory from a company's history on day 1 | Fojle (backend) + Alif (upload UI) | ~1–2 data |
| F8 | **MCP upgrades**: `find_similar_incidents` tool, MCP resources for post-mortems, PyPI release, used from multiple clients | AI supervisors get memory too | Tamjid | ~3–5 AI |
| F9 | **Design system + Figma + final deck visuals** | a product that looks finished; Proof link | Alif | ~3 proof + pitch quality |

**Explicitly out of scope** (does not fit the product, would look forced): Graph DB, lakehouse, web scrapers, OCR, speech-to-text, fine-tuning. If someone has spare time, they improve tests and the demo instead.

## 4. Timeline (4 weeks)

| Week | Dates | Goal | Exit check |
|---|---|---|---|
| W1 | Sat 29 Nov – Fri 5 Dec | **Contracts + foundations.** Memory schema + search API with an offline fallback (Fojle). Ollama + OpenAI-compatible providers (Tamjid). Figma file + new screen designs (Alif). | Contracts in `docs/CONTRACTS.md` merged; each owner has one PR merged with tests |
| W2 | Sat 6 – Fri 12 Dec | **Core features.** Judge uses retrieved incidents (Tamjid). Hybrid search + bulk import + DuckDB (Fojle). Similar-incidents panel, alerts settings, import UI (Alif). Webhooks + n8n (Tamjid + Fojle). | `python -m pytest -q` green; RAG ablation numbers produced |
| W3 | Sat 13 – Fri 19 Dec | **Integration and rehearsal.** Rehearse incident memory locally. Demo video v2 (≤ 3:00). Final pitch deck. | Local rehearsal shows "Similar past incidents"; README + numbers updated |
| Freeze | **Sat 20 Dec** | **Code freeze.** Only bug fixes after this. | tag `v3.0-final` |
| W4 | Sun 21 – Thu 25 Dec | Rehearse the pitch 3×, update the portal (only built features), print backup screenshots, offline demo backup. | full dry run with a timer |

Daily: 10-minute stand-up (text in the group is fine): yesterday / today / blocked.
Every Friday, verify integration on final-dev and run the full test suite. Use a local rehearsal until Taseen authorizes a live release.

## 5. Contracts between people (agree these first, W1)

Use [§12 of the shared contracts](../CONTRACTS.md#12-final-round-contracts) for C1–C4. The summaries below describe the plan. Coordinate contract changes with Alif and Taseen in a `contract/*` PR into the fork’s `final-dev`.

### C1: Incident memory API (Fojle provides, Tamjid + Alif consume)
Python module `telemetry/memory/` (Fojle):
```python
@dataclass
class MemoryDoc:
    doc_id: str            # e.g. "incident:42" or "postmortem:42" or "import:abc"
    kind: str              # "incident" | "verdict" | "postmortem" | "import"
    agent_id: str | None
    pattern: str | None    # e.g. "infinite_loop", "token_bomb", "risky_tool"
    text: str              # what gets embedded (symptoms + root cause + fix)
    fix: str | None        # the patch / action that worked
    outcome: str | None    # "healed" | "killed" | "approved" | "denied" | ...
    created_at: str

@dataclass
class MemoryMatch:
    doc: MemoryDoc
    score: float           # fused score 0..1
    vector_score: float
    keyword_score: float

def index_doc(doc: MemoryDoc) -> None: ...
def search_similar(query: str, k: int = 3, *, pattern: str | None = None,
                   exclude_doc_ids: set[str] | None = None) -> list[MemoryMatch]: ...
```
- Works with **Supabase (pgvector + Postgres full-text)** and falls back to **SQLite (FTS5 + numpy cosine)** with no setup. Tests must run offline.
- Embeddings via `CS_EMBED_PROVIDER = gemini | ollama | hash` (`hash` = deterministic offline fallback for tests and the `--fake` demo).

### C2: C2 API endpoints (Tamjid adds to `brain/api.py`, Alif consumes)
- `GET /v1/agents/{agent_id}/similar-incidents?k=3` → `{"items": [MemoryMatch...]}`
- `GET /v1/incidents/{incident_id}/similar?k=3`
- `POST /v1/memory/import` (multipart CSV/JSONL) → `{"imported": n, "skipped": m, "errors": [...]}`
- `GET /v1/judge/providers` → configured providers and which is active
- `GET /v1/alerts/config`, `PUT /v1/alerts/config`, `POST /v1/alerts/test`
Tamjid and the contract owners coordinate the real API, mock and OpenAPI version when implementing this contract.

### C3: Verdict additions (Tamjid)
`Verdict` gains optional `similar_incidents: list[{doc_id, score, fix}]` and `provider: str`. The dashboard shows them if present and ignores them if absent.

### C4: Alert webhook payload (Fojle's `integrations/alerts` emits, Fojle's n8n consumes; Tamjid calls `emit()` from the engine)
```json
{"event": "incident.opened|agent.paused|agent.killed|tool.held|agent.healed",
 "agent_id": "beta", "severity": "warn|critical", "reason": "...",
 "dollars_saved": 1.23, "dashboard_url": "https://.../agents/beta",
 "ts": "2026-12-01T03:00:00Z"}
```
Sign the transmitted JSON body with `CS_WEBHOOK_SECRET` and send the HMAC-SHA256 signature in the `X-CS-Signature` header. Delivery is fire-and-forget with 1 retry; it must never slow down the tick loop.

## 6. Shared engineering rules

- **Where we work:** the fork `irfanulhoquetaseen/Cloud-Sentinel`, integration branch **`final-dev`**. Never push to `main` (it runs the live demo).
- **Branches:** `<name>/<feature>` cut from `final-dev` (e.g. `fojle/incident-memory`). Open the PR with **base = `final-dev`**. One feature per PR. Anyone with write access can merge into final-dev after all five required checks pass.
- **Into the official repo:** between **7 and 14 Dec**, Taseen opens one PR `fork:final-dev → abdullahalyf/Cloud-Sentinel:main`, merged with **"Create a merge commit"** (never squash, never rewrite commit dates). **CloudCamp confirmed on 30 Nov 2026:** we may build and push in the fork's branches now; only the merge into the official repo must happen between 7 and 14 Dec.
- **Daily sync:** `git fetch origin && git rebase origin/final-dev` on your feature branch before pushing.
- **Folder ownership** (CODEOWNERS + CI folder guard): `brain/` Tamjid · `telemetry/` Fojle · `dashboard/` Alif · `infra/`, `render.yaml`, root docs: Taseen. New folders: `integrations/` (alerts emitter, n8n, warehouse, storage) → Fojle.
- **Feature flags:** every new feature is off by default except where noted, so local runs and tests stay identical: `CS_MEMORY_ENABLED`, `CS_ALERTS_ENABLED`, `JUDGE_PROVIDER=ollama|openai_compat`.
- **Tests:** `python -m pytest -q` and `cd dashboard/web && npx vitest run` must stay green on every PR. No network in tests (fake the HTTP clients).
- **Secrets:** never in git. `.env` local, Render/Vercel dashboards for deploy. gitleaks runs in CI.
- **Live demo is sacred:** nobody changes Render/Vercel settings except Taseen. Render runs `JUDGE_PROVIDER=fallback` and `CS_DEMO_BUDGET_USD=100`. Work only in Taseen's fork. Open feature PRs into `irfanulhoquetaseen/Cloud-Sentinel:final-dev`. Contributors with write access may merge there once all five required CI checks pass. Zero teammate approvals are required. Until Taseen explicitly authorizes release, never push, sync or merge into either repository's `main`, use GitHub's Sync fork action, or deploy or promote a build to production on Render or Vercel.
- **Docs per feature:** include the test or measurement command and results in the PR. Ask Taseen to update team-owned release docs and Alif and Taseen to handle shared settings and contracts on a `contract/*` branch.
- **Log your AI usage honestly** in `docs/TOOLING.md`: which agent/IDE, which MCP servers you actually used, which frontend AI builder you actually used. The portal answers come from this file.

## 7. Taseen's own checklist (lead / integration / infra)

- [x] W1: Publish the final-round plan and assign `integrations/` to Fojle in CODEOWNERS.
- [x] W1: Submission window confirmed by CloudCamp on 30 Nov 2026: build and push in the fork now, merge into the official repo between 7 and 14 Dec.
- [ ] W1: Confirm the portal requirements and pitch format with the organizers.
- [ ] W1: enable `pgvector` on the Supabase project (Database → Extensions → `vector`) and give Fojle a Supabase **staging** project or schema (never test on the demo data).
- [ ] W1: adopt **GitHub Spec-Kit** for F1–F4 (one short spec per feature under `specs/`), so the AI-DLC answer is real.
- [ ] W2: CI job that runs the RAG ablation on the 70 labelled incidents nightly (`eval/` or `brain/judge_eval.py`), reports accuracy with vs without memory.
- [ ] Only after Taseen explicitly authorizes a production release: Render gets Supabase env vars + `CS_MEMORY_ENABLED=true` + `CS_EMBED_PROVIDER=hash` (or gemini if stable); seed the demo memory with ~20 synthetic past incidents so "Similar past incidents" has content on first load. Keep the SQLite fallback working.
- [ ] W3: demo video v2 (≤ 3:00, normal voice speed): 3 AM loop → judge cites a similar past incident → one-click heal → Slack alert arrives via n8n → ROI. Re-use the overlay style from v1.
- [ ] W4: update the portal only with merged features (see section 8), re-check every link, keep the "Planned next" text for anything unfinished.
- [ ] W4: offline backup: a local `python -m brain --fake` + `npm run dev` that works without internet, and screenshots of every screen.

## 8. Portal update map (fill only when the feature is merged and measured)

| Portal field | Tick / write | Needs |
|---|---|---|
| Retrieval & RAG | Vector DB, Hybrid Search, Contextual RAG (contextual header per chunk), Variable/Semantic chunking, Query rewriting (if done) | F1 merged + ablation numbers |
| RAG architecture details | sources, chunking, embedding model, index type, fusion, k | F1 |
| LLMs / Models | Llama or Qwen (Ollama), DeepSeek or OpenAI (if keys used) | F2, F3 |
| Local LLM runtimes / models | Ollama + model names actually run | F2 |
| MCP servers we built | cloudsentinel-mcp (+ resources), reused across Claude Desktop / Claude Code / remote | F8 |
| MCP servers we used | only those really used during dev (e.g. GitHub, Playwright, Supabase MCP) | logged in TOOLING.md |
| Workflow automation | n8n (+ bonus), GitHub Actions | F4 |
| Frontend AI builders | only tools Alif really used (e.g. Lovable, v0) | logged in TOOLING.md |
| Data: storage targets | Relational, Vector DB, Object storage, Data warehouse (DuckDB) | F1, F5, F6 |
| Data: formats | Parquet (+ existing) | F5 |
| Data: source types | User uploads / bulk import | F7 |
| Tunneling | Cloudflare Tunnel (+ notes) | F4 dev setup |
| AI-DLC | GitHub Spec-Kit (+ AGENTS.md, Antigravity rules) | Taseen W1 |
| Proof: Figma link | Alif's Figma file (view link) | F9 |
