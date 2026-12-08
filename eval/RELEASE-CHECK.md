# OR-4 and OR-5 report integration

Updated 2026-12-08T21:07:44+06:00 (Asia/Dhaka) on `orin/live-check` for PR #80. The user authorized ordered merge commits for #73, #76, #77 and #80 into Taseen's fork, with five green checks and teammate approval. #73, #76 and #77 are merged. This branch incorporates fork main `f3f86cc8fcaf526040e0347c829a8cb5dcc1ee2a` to resolve the add/add conflict in this report.

Both complete source reports follow unchanged: OR-4 from fork main `f3f86cc8fcaf526040e0347c829a8cb5dcc1ee2a`, then OR-5 from pre-update branch head `7c5e12eef670e4d36cec592ce13d8358ef49969b`. Their historical dates, product SHAs, limitations, findings, links and earlier no-merge statements describe those original tasks. This integration is not a fresh live or dashboard QA run and does not resolve their product findings. No other member's PR, official sync, direct main push or deployment is authorized.

**Handoff:** preserve both reports; run the full Python suite and committed folder guard, push only `orin/live-check`, then verify all five current-head CI checks and an effective teammate approval before the authorized GitHub merge commit. Stop on missing approval, failed/missing checks or unresolved conflicts.

**Integration validation:** 2026-12-08T21:11:08+06:00 (Asia/Dhaka): `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B -m pytest -q` passed **1772 tests, 11 skipped, 35 deselected**, exit 0 (145.66 s), on the combined product/report tree before this note-only edit. Both source reports were verified as verbatim substrings; all 39 local report links resolve. `eval/RESULTS.md`, `eval/pitch/NUMBERS.md` and `eval/QA.md` match fork main unchanged. `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B .github/folder_guard.py --branch orin/live-check --base origin/main` passed; it is rerun after the branch-update commit. The generated tuning timestamp was restored. Historical live findings remain unresolved by this document integration.

---

# OR-4 release check

## Main-base maintenance — 8 December 2026

Updated 2026-12-08T01:21:13+06:00 (Asia/Dhaka). PR #77 now targets **`main` in Taseen's fork**. Merged `origin/main` at `cf52f6132491766f156c0a16ec711b7f6d2731ce` into `orin/release-check`, producing branch snapshot `88b66976b171a6743541b3df6cf868e0376d016b`. No push or merge into main, PR merge, deploy or official-repository operation was performed. Authored changes remain only in `eval/RELEASE-CHECK.md`.

Fresh validation on that main-synced snapshot, repository root:

```powershell
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -m pytest -q
```

Result: **1772 passed, 11 skipped, 35 deselected**, exit 0. The generated `brain/tuning.json` timestamp was restored after the suite. Ownership validation for this update uses `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe .github/folder_guard.py --branch orin/release-check --base origin/main`; current-head CI and the ownership result are recorded in PR #77. Only the subbranch is pushed.

**Historical scope below:** the original OR-4 comparison, dashboard measurements, official-release observation and QA findings retain their original dates and source SHAs. They are not a new comparison with current official main or fresh browser/live-feature measurements after this branch sync. In particular, this pytest run does not close the documented real-brain QA findings.

Checked 2026-12-08T00:32:02+06:00 (Asia/Dhaka). Product under test: `4e48ca802bed99134683fa1e653a0a8cf6bb041d` (`origin/final-dev`). Official main: `43ecf0e08ef72d606d1d12391dd349050efa46d8` (`abdullahalyf/Cloud-Sentinel`). Branch: `orin/release-check`, created from the fetched fork branch. All counts and test results below refer to these snapshots and this date; commands are recorded beside the results. Report-only change in `eval/`.

Authority: `Orin-Final-Round-Tasks.docx`, OR-4 paragraphs 51-61 and 117-121. User instruction: check PRs #73/#76, compare branches, no merge or deploy. Owner reports from OR-3 were already sent by the user. No messages were sent to owners in this task.

Coverage rechecked 2026-12-08T00:35:03+06:00 (Asia/Dhaka). Both remote product tips above are unchanged. Report PR: [#77](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/pull/77), targeting `final-dev`. The original regression measurements remain dated 8 December 2026; this documentation review does not re-date or expand their coverage.

## PR #73 CI and merge status

[OR-2 results and audited pitch numbers](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/pull/73): **open, ready for review, not merged**, base `final-dev`, checked head `8836e77b2d99a644ae57f72902df35a434fb5738`.

## PR #76 CI and merge status

[OR-3 QA results and coverage limits](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/pull/76): **open, ready for review, not merged**, base `final-dev`, checked head `cc36b2e30dd99c96898d143934ff73b4986d2601`.

| Required CI job | #73 | #76 |
|---|---|---|
| test | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47878539501/job/146836674844) | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47888384656/job/146871603460) |
| adapters | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47878539501/job/146836674924) | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47888384656/job/146871603448) |
| compose | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47878539501/job/146836674635) | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47888384656/job/146871603107) |
| secrets | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47878539501/job/146836674616) | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47888384656/job/146871603559) |
| folder-guard | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47878539501/job/146836674061) | [passed](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/actions/runs/47888384656/job/146871603409) |

Source: authenticated read-only GitHub REST `GET /repos/irfanulhoquetaseen/Cloud-Sentinel/pulls/{73,76}`, `/commits/<head-sha>/check-runs?per_page=100`, and `/commits/<head-sha>/status`, collected with Python urllib. The merge candidate SHA on an open PR is not evidence of a merge; both `merged_at` values are null. Nonrequired CodeRabbit was skipped on both. Required CI is green on their heads; no merge was performed.

## Comparison with current official main

| Measurement | Result | Exact command |
|---|---|---|
| Commits only on final-dev | 0 | `git rev-list --count official/main..origin/final-dev` |
| Commits only on official main | 3 | `git rev-list --count origin/final-dev..official/main` |
| Symmetric commit counts (official, fork) | 3, 0 | `git rev-list --left-right --count official/main...origin/final-dev` |
| Changed files between branch tips | 0 | `git diff --name-only official/main origin/final-dev` (empty output) |
| Line changes between branch tips | 0 | `git diff --numstat official/main origin/final-dev` (empty output) |

| Folder | Changed files |
|---|---:|
| Root files | 0 |
| `.agents/` | 0 |
| `.github/` | 0 |
| `brain/` | 0 |
| `dashboard/` | 0 |
| `docs/` | 0 |
| `eval/` | 0 |
| `infra/` | 0 |
| `integrations/` | 0 |
| `scripts/` | 0 |
| `shared/` | 0 |
| `telemetry/` | 0 |

Folder counts use the same empty `git diff --name-only` output; directory inventory: `git ls-tree -d --name-only HEAD`. These are net tip-to-tip changes, not historical development volume.

Official main already contains the final-round release. [Official PR #138](https://github.com/abdullahalyf/Cloud-Sentinel/pull/138), **Final round: merge final-dev into main**, was merged on **7 December 2026 at 23:24:43 Asia/Dhaka**, merge commit `43ecf0e08ef72d606d1d12391dd349050efa46d8`. Direct REST `GET /repos/abdullahalyf/Cloud-Sentinel/pulls/138` reports `merged=true`. This was a pre-existing merge, not an action by this task. No live deployment status was checked.

The complete official-only commit list (`git log --oneline origin/final-dev..official/main`):

- `43ecf0e` Merge pull request #138 from abdullahalyf/taseen/final-merge.
- `b94b438` Merge official main (#137) into final-dev for the final-round release.
- `2e1580d` fix: reliable public demo - judge timeout, gemini-3.8-flash, demo budget floor, render.yaml matches live (#137).

### Merged PRs since current main

**None remain to enter main from this final-dev snapshot.** Queried all closed PR pages targeting fork `final-dev` with `GET /repos/irfanulhoquetaseen/Cloud-Sentinel/pulls?state=closed&base=final-dev&per_page=100&page=N`; selected `merged_at != null`, merge SHA ancestral to `origin/final-dev`, and not ancestral to `official/main`. No PR passed that filter. Historical final-round PRs are already ancestors of official main; presenting them as pending release additions would be inaccurate.

### Pending release PRs

At the GitHub snapshot, the fork has only **#73 and #76** open, both targeting `final-dev`. They contain OR-2/OR-3 evidence, not product fixes, and are absent from the checked branch. Taseen still needs to review and decide on them. This OR-4 report is [PR #77](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/pull/77), another evidence change; it is not in either product snapshot above. Rechecked 2026-12-08T00:35:03+06:00: #73, #76 and #77 are open and unmerged. The original two-PR inventory predates #77's creation. No open fork feature/fix PR was returned.

Official repository open PR inventory (all pages fit in the first response):

| PR | Base | Subject |
|---|---|---|
| [#123](https://github.com/abdullahalyf/Cloud-Sentinel/pull/123) | `main` | feat(dashboard): Control Tower UI, AgentOps telemetry, C2 operations & charts (Tasks D1-D4) |
| [#60](https://github.com/abdullahalyf/Cloud-Sentinel/pull/60) | `main` | F1-F3: Supabase project + SupabaseStore (writes and reads), same behaviour as LocalStore |
| [#15](https://github.com/abdullahalyf/Cloud-Sentinel/pull/15) | `main` | DAY: RLS security, db README, memory_leak 1 call/sec, rogue timings in real Docker |
| [#14](https://github.com/abdullahalyf/Cloud-Sentinel/pull/14) | `fix/fojle-reset` | FIX: add tests for agent.py, summary(), reset() and db/reset.py |
| [#13](https://github.com/abdullahalyf/Cloud-Sentinel/pull/13) | `fojle/store-summary` | FIX: public reset() on both stores (reset.py no longer uses private attributes) |
| [#12](https://github.com/abdullahalyf/Cloud-Sentinel/pull/12) | `main` | Dashboard redesign (minimal ops console) |
| [#11](https://github.com/abdullahalyf/Cloud-Sentinel/pull/11) | `main` | DAY: Alif day 2 |
| [#10](https://github.com/abdullahalyf/Cloud-Sentinel/pull/10) | `fix/alif` | FIX: false-positive and slow-tick fixes |
| [#9](https://github.com/abdullahalyf/Cloud-Sentinel/pull/9) | `main` | FIX: repair main + core safety fixes |
| [#6](https://github.com/abdullahalyf/Cloud-Sentinel/pull/6) | `main` | FIX: Store.summary(): kills, tokens saved, tokens per agent |
| [#4](https://github.com/abdullahalyf/Cloud-Sentinel/pull/4) | `fojle/paraphrase-loop` | Compose: choose ROGUE_TYPE via env + 10-agent scale demo |

Source: REST `GET /repos/{owner}/Cloud-Sentinel/pulls?state=open&per_page=100` for each owner. None is the final-round release PR (#138 is closed/merged). These older open branches were inventoried, not tested or declared necessary for release. Taseen must decide whether they are superseded or still in scope; an open PR title alone does not establish a missing release requirement.

## Test evidence index

All product test results below were measured on **8 December 2026 (Asia/Dhaka)** at **`4e48ca802bed99134683fa1e653a0a8cf6bb041d`**. Report-only commits do not change that product SHA. Existing project virtualenv: `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe`; no `.env` in this worktree.

| Check | Working directory | Exact command | Recorded result |
|---|---|---|---|
| Python | Repository root | `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -m pytest -q` | 1770 passed, 12 skipped, 35 deselected |
| Dashboard unit | `dashboard/web` | `npx vitest run` | 140 passed, 24 files |
| Dashboard build | `dashboard/web` | `npm run build` | Passed |
| Dashboard mock E2E | `dashboard/web` | `npm run e2e` with the three-terminal setup below | 34 passed, installed Chrome override |
| Ownership check | Repository root | `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe .github/folder_guard.py --base origin/final-dev` | Passed on the committed eval-only report |

The detailed test sections retain setup, exclusions and the initial missing-browser failure. This is not a claim that live services, hosted settings or unresolved real-brain cases passed.

## Python verification

Command from repository root, using the existing project virtualenv:

```powershell
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -m pytest -q
```

**1770 passed, 12 skipped, 35 deselected**, exit 0. Default `pytest.ini` excludes e2e/chaos/live/perf markers, so this is not a live-provider, Docker, staging-Supabase or chaos certification. Initial system `python -m pytest -q` could not import pytest; the successful run above used the project virtualenv. The suite changed only the generated timestamp in `brain/tuning.json`; the previously clean worktree's file was restored after the suite. No product fix was made.

## Dashboard unit tests

From `dashboard/web`, after `npm ci --ignore-scripts --no-audit --no-fund`:

```powershell
npx vitest run
```

**140 tests passed in 24 files**, exit 0.

## Dashboard build

From `dashboard/web`: `npm run build` — **passed**, exit 0. Vite emitted its existing large-chunk warning; the build succeeded. No production artifact was deployed.

## Dashboard E2E with mock API

`npm run e2e` — **34 passed**, exit 0, with isolated mock API and Vite servers. An initial attempt failed to launch all tests because Playwright's bundled headless browser was missing. The successful rerun used installed Google Chrome through the repository-supported `PLAYWRIGHT_CHROMIUM_EXECUTABLE` override. This is browser/mock verification, not a repeat of OR-3 against the real brain.

Exact manual reproduction, three terminals from this worktree (activate a project virtualenv and install the locked dashboard dependencies first). API-key, webhook, Supabase and API-token variables were removed from the test subprocess environment; no `.env` was created.

Terminal 1, repository root:

```powershell
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -m uvicorn shared.mocks.mock_api:app --host 127.0.0.1 --port 18040 --log-level warning
```

Terminal 2, `dashboard/web`:

```powershell
$env:CS_API_URL='http://127.0.0.1:18040'
npm run dev -- --host 127.0.0.1 --port 15174 --strictPort
```

Terminal 3, `dashboard/web`:

```powershell
$env:PLAYWRIGHT_BASE_URL='http://127.0.0.1:15174'
$env:PLAYWRIGHT_CHROMIUM_EXECUTABLE='C:/Program Files/Google/Chrome/Application/chrome.exe'
npm run e2e
```

Both test servers were terminated after the run. The unrelated existing process listening on port 8000 was not used or stopped.

## Demo configuration and optional dependencies

There are **no new `.env.example` or `render.yaml` changes relative to current official main**, verified by `git diff official/main origin/final-dev -- .env.example render.yaml` (empty output). The final-round settings are already present in both snapshots. Defaults were read with `rg -n 'MEMORY|EMBED|ALERT|WEBHOOK|OLLAMA|OPENAI|JUDGE_PROVIDER' .env.example shared/config.py` and checked against `docs/CONTRACTS.md` section 12.

| Capability | Current defaults / prerequisites | Owner action before demonstrating it |
|---|---|---|
| Offline baseline | SQLite, empty Supabase credentials; `JUDGE_PROVIDER=auto` in example/settings, Render explicitly `fallback` | Use `JUDGE_PROVIDER=fallback` for deterministic, key-free rehearsal. |
| Incident memory | `CS_MEMORY_ENABLED=false`, `CS_EMBED_PROVIDER=hash`, empty embedding model; K=3, fused minimum=0.15, vector minimum=0.15 | Enable memory and seed synthetic incidents with `python -m telemetry.memory.seed --demo`; hash needs no key. |
| Embedding timeout | `CS_EMBED_TIMEOUT_SECONDS=5` | Keep below judge timeout; no setting change made. |
| Alerts | `CS_ALERTS_ENABLED=false`, empty webhook URL and signing secret, severity `warn`, empty dashboard URL | Configure receiving workflow and signing secret privately; only local fake receiver used for tests. |
| Ollama judge | Not selected by default; requires explicit `JUDGE_PROVIDER=ollama`; URL loopback port 11434, model `qwen2.5:3b` | Install/start Ollama and download the chosen local model. No cloud key required; not run here. |
| OpenAI-compatible judge | Explicit `JUDGE_PROVIDER=openai_compat`; base URL, model and API key empty | Configure chosen provider privately; not run here. |
| Cloud judge / Gemini embeddings | Anthropic/Gemini keys empty in template | Supply the applicable key only if selecting that provider; not needed by fallback/hash. Not run here. |
| API/MCP authentication | `CS_API_TOKEN` empty in example | Set privately for authenticated use, including MCP HTTP rules; no production auth settings changed. |
| Supabase | URL/key empty; no live migration required for SQLite | Only if moving the demo: enable vector extension and have Fojle verify staging schema and permissions first. |
| Archive | Local output by default; Supabase needs private `postmortems` bucket and server-side storage access | Explicit `python -m integrations.storage archive --incident-id <id>`; not run here. |
| Warehouse | Explicit CLI; requirements include DuckDB/Parquet dependencies | `python -m integrations.warehouse report --days 7`; no new key required for local SQLite. Not run here. |

**Configuration documentation gap:** `CS_MEMORY_MIN_VECTOR_SCORE=0.15` is in `shared/config.py` and `docs/CONTRACTS.md` but absent from `.env.example` (`rg -n 'CS_MEMORY_MIN_VECTOR_SCORE' .env.example docs/CONTRACTS.md shared/config.py`). Alif/Taseen own the template/contract follow-up; this report does not add it. This does not prevent the default from taking effect.

Render blueprint already runs `python -m brain --fake --no-auto-rogue`, uses fallback judge, demo budget 100, and SQLite. It does not explicitly enable memory/alerts/Ollama or configure Supabase. Therefore their presence in source does not prove they are enabled in the hosted demo. `autoDeploy: true` is existing configuration; no push to either main, deploy, or dashboard setting change was performed.

### Required keys and credentials by demo mode

Source: `.env.example`, `render.yaml`, `shared/config.py`, `telemetry/memory/README.md`, and `integrations/storage/README.md`, at the product SHA/date above. Variable names only are listed; no real values were inspected or recorded.

| Demo mode | Required private inputs | Key-free alternative / limitation |
|---|---|---|
| Offline fake brain + SQLite + fallback/hash | None | Explicit `JUDGE_PROVIDER=fallback`; memory is an opt-in flag, not a key. |
| Claude judge | `ANTHROPIC_API_KEY` | Fallback judge works without it. |
| Gemini judge or Gemini embeddings | `GEMINI_API_KEY` | Fallback/hash works without it. Render lists this secret with `sync: false`, but its selected fallback judge does not require Gemini calls. |
| OpenAI-compatible judge | `OPENAI_COMPAT_API_KEY` when required by the selected service; also `OPENAI_COMPAT_BASE_URL` and `OPENAI_COMPAT_MODEL` | URL/model are configuration, not secrets; local unauthenticated compatible servers may not need a key. |
| Ollama local judge/embeddings | No cloud API key | Running local Ollama and downloaded chosen models are required. |
| Supabase store / private archive | `SUPABASE_URL` and server-side `SUPABASE_KEY` with required database/storage permissions | SQLite/local archive needs neither; hosted migration state was not checked. |
| Signed alert delivery | Private `CS_WEBHOOK_URL` and `CS_WEBHOOK_SECRET` | Alerts default off; local fake receiver only for tests. |
| Authenticated API and nonlocal MCP HTTP | `CS_API_TOKEN` | Set privately and configure the client/proxy; do not expose the token in browser code. |

No additional key is required for the local warehouse export/report. Optional Phoenix credentials are not needed for the specified baseline demo. No live provider, webhook receiver, Supabase or hosted configuration was modified.

### Supabase only: migration inventory

Inventory command: `git ls-tree -r --name-only HEAD telemetry/db/migrations`. Actual applied status was **not run**, because no Supabase migration or staging operation is authorized/needed for this SQLite check. `telemetry/db/migrate.py` reports status and prints SQL; it does not execute SQL migrations itself.

- `0001_init.sql`
- `0002_spans_detail.sql`
- `0003_realtime.sql`
- `0004_memory_docs.sql`
- `0005_memory_hybrid.sql`
- `0006_memory_search_path.sql`
- `20261201085129_fj3_atomic_outbox.sql`
- `20261201142606_recent_memory_utc.sql`
- `20261201145003_verdict_context.sql`
- `20261201152025_fj3_postmortem_outbox.sql`
- `20261202162958_memory_candidate_search.sql`
- `20261202175951_memory_dead_letters.sql`

Fojle should check the target's `schema_migrations`, apply pending SQL in documented order (including memory documents/hybrid/search path, outbox, verdict context, UTC retrieval, candidate search and dead letters), then verify staging parity and service-role permissions before a Supabase switch. No claim is made that all listed files are pending on any existing target. SQLite creates its own tables and needs no manual Supabase migration.

## Unresolved real-brain QA findings

Historical source: [PR #76](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/pull/76), `eval/QA.md` at report head `cc36b2e30dd99c96898d143934ff73b4986d2601`, product under test `4e48ca802bed99134683fa1e653a0a8cf6bb041d`, measured 7-8 December 2026 (Asia/Dhaka). These findings were **not rerun or closed** by OR-4. The user already sent owner reports.

| Finding | Observed result / expected behavior | Owner and reproduction |
|---|---|---|
| DQA-06: intermittent Detail retrieval | Detail initially showed three matches; repeat showed zero while Replay still showed three. Matching prior incidents should remain accessible; a deterministic cause is not established. | Tamjid: API/context; Alif: Detail state/refetch; Fojle: retrieval support. Fresh fake brain, hash memory enabled, import sample CSV twice, trigger beta `GO_ROGUE` with `kind=paraphrase_loop`, `requested_by=terminal`, wait paused, open `/agents/beta`, inspect Similar past incidents for 15 seconds and compare Replay. Runner phase: `fallback`. |
| DQA-13: proxy HTTP 500 waking state | After the local backend stopped, fresh `/fleet` showed generic connection-lost within five seconds. The separate upstream HTTP 503 control showed the expected waking message. This does not establish hosted Render behavior. | Alif: `vite.config.ts` / `ConnectionBanner.tsx`. Leave Vite running, stop only the temporary brain, open fresh `/fleet`; compare runner phases `waking` and `waking-503`. |
| DQA-10/11: unchanged audit fixture | No Seen before / Use this fix callout with the original fixture. The DOCX permits this absence, so these are conditional passes, not independent confirmed defects. | Optional rehearsal follow-up: Tamjid/Alif/Fojle. Original fixture uses `infinite_loop`; selected detector retrieval uses `semantic_loop`. Keep original observations separate from the supplemental matching fixture. |
| DQA-12: original-fixture Save/Resume | NOT RUN: no offered historical fix meant the positive draft/save assertion could not execute. No independent editor defect established. | Dependency on the original-fixture retrieval path above. Supplemental matched data separately verified draft-only behavior, Save to version 2 while paused and manual Resume. |

Original runner commands from PR #76, run from a separate checkout containing that PR (the scripts are not present on the unmerged product `final-dev`):

```powershell
.\.venv\Scripts\python.exe -B eval\qa_final_round_checks.py
.\.venv\Scripts\python.exe -B eval\qa_dashboard_session.py
```

The recorded OR-3 classification is API **14 PASS**; dashboard **19 PASS, 2 FAIL, 1 NOT RUN**. OR-4's passing mock E2E has a different backend and does not replace those results. Reproduction uses synthetic throwaway data and no production services.

## Tooling disclosure completeness

Read `docs/TOOLING.md` at the product SHA above (`Get-Content docs/TOOLING.md`). All five people have an assistant/IDE row. Completeness for every person's actual MCP/frontend-builder usage is **not established**:

| Person | Recorded | Follow-up |
|---|---|---|
| Alif | Codex Cloud, Playwright/axe and graphics/video tools | Explicitly confirm whether a frontend AI builder was actually used; no invented Figma/builder claim. |
| Taseen | Google Antigravity and rules files | Confirm actual MCP and frontend-builder use or explicitly none. |
| Tamjid | Claude Code/models, CloudSentinel MCP client transports and tests | Confirm any other MCP/frontend-builder use or explicitly none. |
| Fojle | Codex desktop, GitHub connector, Supabase MCP staging | Confirm frontend-builder use or explicitly none. |
| Orin | Codex and AGENTS.md | Current work also used local Python, Git, GitHub REST via configured Git credential, Vitest, Vite and Playwright/Chrome; the GitHub connector was not used in this task. Team-owned disclosure needs an owner update if these details are required. |

Taseen owns the documentation follow-up. No changes were made outside `eval/`.

## Handoff snapshot

- Goal: maintain OR-4 report PR #77 on `orin/release-check`, now targeting fork `main`; no main push, PR merge or deploy. Owner reports already sent by user.
- State: PR #77 retargeted to fork main; origin/main cf52f61 merged into the subbranch. Fresh pytest on merge snapshot 88b6697: 1772 passed, 11 skipped, 35 deselected. The report is the only authored file change. Older release/PR snapshots elsewhere in this report are historical, not rechecked by this maintenance task.
- Decisions: keep PR #76's real-brain DQA-06 intermittent retrieval and DQA-13 HTTP-500 waking behavior as unresolved owner findings. Passing mock E2E does not close them. Owners under current AGENTS: Alif dashboard, Tamjid brain/API, Fojle retrieval support.
- Next: run folder guard against origin/main, push only orin/release-check and inspect its exact-head CI. Taseen reviews report PRs and owner responses; owners resolve or accept QA limits and complete tooling disclosure. This report does not assert that OR-4 is merged or that production is healthy. A PR merge still requires teammate approval and all five required checks, and is not authorized by this task.

## Go / no-go for Taseen

- **GO: recorded local regressions** at the stated final-dev SHA: Python, dashboard unit tests, production build and Chrome E2E/mock passed.
- **NO additional product merge needed for this snapshot:** it is already in official main with identical contents. Review the actual official release PR #138 before planning another merge. No production state was inferred from that merge.
- **NO-GO: claim OR-2/OR-3/OR-4 evidence is merged.** #73, #76 and #77 are open; this report also requires review/integration by Taseen. No merge is authorized in this task.
- **NO-GO: declare the real-brain QA findings resolved solely from mock tests.** Obtain owner fixes/retest or Taseen's explicit acceptance of the documented gaps; preserve the conditional fixture limitations in #76.
- **NO-GO: claim complete tooling disclosure or hosted memory/alerts/Ollama verification.** Confirm the missing owner disclosures and rehearse the intended enabled features; optional live providers, hosted settings and Supabase were not checked here.

---

# Release check

## Live

### OR-5: deployed synthetic demo — 8 December 2026

URL: [CloudSentinel live dashboard](https://cloudsentinel-sigma.vercel.app). Branch `orin/live-check`, created from latest fetched fork `origin/main`, **`1b410ab1f1094ccb69bb58c3e8dfa4c164131b4a`**. This is the local source snapshot, **not a verified deployed Git SHA**: the deployed frontend/API commit was not exposed or established. Live health reports `mode=fake`, `judge=fallback`. All observed agent/order/demo data is synthetic. No real credentials, message destinations or personal data were entered.

Recorded 2026-12-08T01:47:16+06:00. All table times are **Asia/Dhaka (UTC+06:00), 8 December 2026**. Corrected desktop matrix: 01:35:59–01:38:11; independent phone checks: 01:40:35–01:40:51; fully loaded phone repeat: 01:43:15–01:43:51. Durations include UI waits and screenshots; they are not isolated detector/model latency benchmarks. Browser: installed Chrome `158.0.8127.108`, driven by the existing Playwright 1.65.0. Phone is **375×812 Chromium touch emulation**, not a physical handset; desktop is **1280×800**.

**Outcome:** the complete eight-step 3 AM demo passes at 1280px in light and dark, including beta paraphrase loop → breaker pause → Review → explicit memory Save → separate Resume → gamma token bomb → Approvals and ROI → Reset. On the loaded phone view, horizontal overflow and an intercepted Reset preflight block the full journey. Independent phone Review passes in both themes. Theme switching works in all four combinations; the phone fit/control failures are not a theme-toggle failure.

### Pass/fail matrix and screenshot evidence

The primary matrix below contains **14 PASS, 4 FAIL, 10 BLOCKED** observations. Repeated light/dark failures are not four independent product defects. Phone dependent checks were not executed after their Reset preflight failed; they do not establish a brain/breaker failure. Generic owner hints in runner JSON are narrowed below using the observed failure.

| Case / viewport-theme | Check | Result | Actual observation | Owner if failed/blocked | Time / elapsed | Screenshot |
|---|---|---|---|---|---|---|
| `1280-light-load` | Live Fleet, theme and viewport | **PASS** | {"viewport":1280,"document":1280,"theme":"light"} | None | 01:35:59–01:36:01 / 1.59s | [PNG](evidence/live-or5/1280-light-load.png) |
| `1280-light-start-loop` | 3 AM Start and beta loop | **PASS** | {"variant":"1280-light","time":"2026-12-07T19:36:29.909Z","path":"/v1/agents/beta/commands","command":"GO_ROGUE","kind":"paraphrase_loop","status":200} | None | 01:36:01–01:36:30 / 29.17s | [PNG](evidence/live-or5/1280-light-start-loop.png) |
| `1280-light-breaker` | Breaker pause | **PASS** | Real beta state paused; demo beta-paused step done; remaining steps wait for explicit human fix. | None | 01:36:30–01:36:42 / 12.22s | [PNG](evidence/live-or5/1280-light-breaker.png) |
| `1280-light-review` | Review beta | **PASS** | Review navigated to beta; editor present; Resume enabled; Seen before region=0 (TJ-F1/redeploy dependency; absence is not a failure here). | None | 01:36:42–01:36:43 / 0.97s | [PNG](evidence/live-or5/1280-light-review.png) |
| `1280-light-human-fix` | Manual memory fix and Resume | **PASS** | Saved version 6 -> 7; separate Resume observed; synthetic order retry belief replaced. | None | 01:36:43–01:36:46 / 2.72s | [PNG](evidence/live-or5/1280-light-human-fix.png) |
| `1280-light-complete` | Full 3 AM sequence | **PASS** | All 8 steps done; Approvals route reached; gamma observed killed; ROI read from the real API (cumulative estimate, not per-run savings). | None | 01:36:46–01:36:48 / 2.33s | [PNG](evidence/live-or5/1280-light-complete.png) |
| `1280-light-reset` | Reset demo cleanup | **PASS** | Reset success message; Start enabled; all four memories empty; no paused/killed agent at verification. | None | 01:36:48–01:36:51 / 2.55s | [PNG](evidence/live-or5/1280-light-reset.png) |
| `1280-dark-load` | Live Fleet, theme and viewport | **PASS** | {"viewport":1280,"document":1280,"theme":"dark"} | None | 01:36:51–01:36:52 / 1.65s | [PNG](evidence/live-or5/1280-dark-load.png) |
| `1280-dark-start-loop` | 3 AM Start and beta loop | **PASS** | {"variant":"1280-dark","time":"2026-12-07T19:37:15.952Z","path":"/v1/agents/beta/commands","command":"GO_ROGUE","kind":"paraphrase_loop","status":200} | None | 01:36:52–01:37:16 / 23.45s | [PNG](evidence/live-or5/1280-dark-start-loop.png) |
| `1280-dark-breaker` | Breaker pause | **PASS** | Real beta state paused; demo beta-paused step done; remaining steps wait for explicit human fix. | None | 01:37:16–01:37:27 / 10.98s | [PNG](evidence/live-or5/1280-dark-breaker.png) |
| `1280-dark-review` | Review beta | **PASS** | Review navigated to beta; editor present; Resume enabled; Seen before region=0 (TJ-F1/redeploy dependency; absence is not a failure here). | None | 01:37:27–01:37:27 / 0.54s | [PNG](evidence/live-or5/1280-dark-review.png) |
| `1280-dark-human-fix` | Manual memory fix and Resume | **PASS** | Saved version 10 -> 11; separate Resume observed; synthetic order retry belief replaced. | None | 01:37:27–01:37:30 / 2.96s | [PNG](evidence/live-or5/1280-dark-human-fix.png) |
| `1280-dark-complete` | Full 3 AM sequence | **PASS** | All 8 steps done; Approvals route reached; gamma observed killed; ROI read from the real API (cumulative estimate, not per-run savings). | None | 01:37:30–01:37:34 / 3.74s | [PNG](evidence/live-or5/1280-dark-complete.png) |
| `1280-dark-reset` | Reset demo cleanup | **PASS** | Reset success message; Start enabled; all four memories empty; no paused/killed agent at verification. | None | 01:37:34–01:37:37 / 2.59s | [PNG](evidence/live-or5/1280-dark-reset.png) |
| `375-light-load` | Live Fleet, theme and viewport | **FAIL** | Page-wide horizontal overflow: {"configuredWidth":375,"viewport":661,"document":661,"theme":"light"} | Alif (phone layout / blocked UI dependency) | 01:43:16–01:43:18 / 2.66s | [PNG](evidence/live-or5-phone/375-light-load.png) |
| `375-light-start-loop` | 3 AM Start and beta loop | **FAIL** | Reset preflight timed out; normal click was intercepted by Main Navigation. Start / beta loop was not reached in this phone session. | Alif (phone layout / blocked UI dependency) | 01:43:18–01:43:33 / 15.11s | [PNG](evidence/live-or5-phone/375-light-start-loop.png) |
| `375-light-breaker` | Breaker pause | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:33–01:43:33 / 0.02s | [PNG](evidence/live-or5-phone/375-light-breaker.png) |
| `375-light-review` | Review beta | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:33–01:43:34 / 0.05s | [PNG](evidence/live-or5-phone/375-light-review.png) |
| `375-light-human-fix` | Manual memory fix and Resume | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:34–01:43:34 / 0.05s | [PNG](evidence/live-or5-phone/375-light-human-fix.png) |
| `375-light-complete` | Full 3 AM sequence | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:34–01:43:34 / 0.04s | [PNG](evidence/live-or5-phone/375-light-complete.png) |
| `375-light-reset` | Reset demo cleanup | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:34–01:43:34 / 0.03s | [PNG](evidence/live-or5-phone/375-light-reset.png) |
| `375-dark-load` | Live Fleet, theme and viewport | **FAIL** | Page-wide horizontal overflow: {"configuredWidth":375,"viewport":661,"document":661,"theme":"dark"} | Alif (phone layout / blocked UI dependency) | 01:43:34–01:43:36 / 2.17s | [PNG](evidence/live-or5-phone/375-dark-load.png) |
| `375-dark-start-loop` | 3 AM Start and beta loop | **FAIL** | Reset preflight timed out; normal click was intercepted by Main Navigation. Start / beta loop was not reached in this phone session. | Alif (phone layout / blocked UI dependency) | 01:43:36–01:43:51 / 15.10s | [PNG](evidence/live-or5-phone/375-dark-start-loop.png) |
| `375-dark-breaker` | Breaker pause | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:51–01:43:51 / 0.04s | [PNG](evidence/live-or5-phone/375-dark-breaker.png) |
| `375-dark-review` | Review beta | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:51–01:43:51 / 0.03s | [PNG](evidence/live-or5-phone/375-dark-review.png) |
| `375-dark-human-fix` | Manual memory fix and Resume | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:51–01:43:51 / 0.03s | [PNG](evidence/live-or5-phone/375-dark-human-fix.png) |
| `375-dark-complete` | Full 3 AM sequence | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:51–01:43:51 / 0.02s | [PNG](evidence/live-or5-phone/375-dark-complete.png) |
| `375-dark-reset` | Reset demo cleanup | **BLOCKED** | Not run: earlier phone Reset/control dependency failed. | Alif (phone layout / blocked UI dependency) | 01:43:51–01:43:51 / 0.02s | [PNG](evidence/live-or5-phone/375-dark-reset.png) |

### Independent phone checks and differing Reset observation

These are supplemental observations, not replacements for the loaded-phone flow. Review is tested independently even though the full phone sequence is blocked. The fresh early-loading phone sessions measured 392px document width; after Fleet data loaded, the repeated primary flow measured 661px. Both exceed the configured 375px viewport. The sidebar remains expanded and crowds/clips the main content.

| Case | Result | Actual | Owner | Time / elapsed | Screenshot |
|---|---|---|---|---|---|
| `375-light-responsive-layout` | **FAIL** | Theme functional, but content exceeds configured 375px viewport: {"innerWidth":392,"clientWidth":375,"scrollWidth":392,"theme":"light"} | Alif (responsive layout) | 01:40:36–01:40:36 / 0.04s | [PNG](evidence/live-or5/375-light-responsive-layout.png) |
| `375-light-responsive-review` | **PASS** | Review beta opens real detail; memory editor rendered. Layout fit is evaluated separately. | None | 01:40:36–01:40:38 / 2.39s | [PNG](evidence/live-or5/375-light-responsive-review.png) |
| `375-light-responsive-reset` | **PASS** | Reset reachable and succeeded in phone viewport. | None | 01:40:39–01:40:42 / 3.06s | [PNG](evidence/live-or5/375-light-responsive-reset.png) |
| `375-dark-responsive-layout` | **FAIL** | Theme functional, but content exceeds configured 375px viewport: {"innerWidth":392,"clientWidth":375,"scrollWidth":392,"theme":"dark"} | Alif (responsive layout) | 01:40:43–01:40:43 / 0.05s | [PNG](evidence/live-or5/375-dark-responsive-layout.png) |
| `375-dark-responsive-review` | **PASS** | Review beta opens real detail; memory editor rendered. Layout fit is evaluated separately. | None | 01:40:43–01:40:47 / 4.39s | [PNG](evidence/live-or5/375-dark-responsive-review.png) |
| `375-dark-responsive-reset` | **PASS** | Reset reachable and succeeded in phone viewport. | None | 01:40:47–01:40:50 / 3.03s | [PNG](evidence/live-or5/375-dark-responsive-reset.png) |

**Reset interpretation:** standalone Reset succeeded in both fresh, early-loading phone sessions, but Reset preflight was intercepted after the full Fleet view loaded in both primary phone attempts and again in the loaded-phone repeat. Record this as a state/layout-dependent mobile control failure, not a universal Reset failure. No forced clicks, route interception, DOM-state mutation or fixture replacement was used to bypass it.

### Owner findings and reproduction

- **OR5-M1 — Alif: phone overflow.** Set viewport to 375×812, open `/fleet`, wait for the Review beta link/data, compare configured width with `document.documentElement.scrollWidth`. The repeated loaded view was 661px wide at a configured 375px; headers/cards are clipped and the sidebar takes most of the viewport. Both themes fail fit. See the two final phone `load` captures.
- **OR5-M2 — Alif: loaded-phone demo Reset interception.** In that loaded view, open Run the 3 AM demo and click Reset demo before Start. Normal Playwright clicks timed out with Main Navigation intercepting pointer events. The preflight never reached Start, so the full phone beta/pause/fix sequence is blocked. Standalone early-loading Reset passed, as recorded above. Root cause is not conclusively established; inspect panel clamping, layout viewport versus visible viewport and sidebar stacking.
- **Seen before — PENDING dependency, not an OR-5 UI defect.** No Seen before region was present during either desktop Review. **Seen before depends on TJ-F1 and a redeploy**, per the task instruction. TJ-F1 owner: Tamjid; redeploy/release owner: Taseen; Alif owns UI follow-up if returned evidence is not displayed. No TJ-F1 completion, production setting change, source-version match or redeploy is claimed or performed here. Memory settings, models and hosted fixtures were not changed to manufacture a callout.

The desktop memory change was explicit and synthetic: replace the retry belief for `order_4471` with `cancelled - skip it and move on`, save with an OR-5 audit reason, then Resume separately. Live ROI values in raw output are cumulative estimates; do not promote them as measured customer or per-run savings.

### Cleanup and scope

Final read-only verification at 2026-12-08T01:47:16+06:00: alpha=healthy, memory empty, beta=healthy, memory empty, delta=healthy, memory empty, gamma=healthy, memory empty. All browser contexts created by the completed probes were closed. Reset was operated through the requested UI; it does not claim to erase approval/incident history or lifetime ROI counters. No main push, PR merge, deploy, model/settings change or official-repository operation occurred.

No uncaught page errors or HTTP 4xx/5xx were recorded by the primary runner's page/response listeners during its matrix; that is scoped monitoring, not proof every network path is healthy. Independent phone probes also recorded no page errors. No physical-device, pixel-baseline, Core Web Vitals, screen-reader or full accessibility certification was performed. **Visual regression is INCONCLUSIVE** because no deployed pixel baseline was supplied; the screenshot-backed responsive failures above are direct observations.

### Evidence provenance and runner corrections

[Desktop/initial matrix raw observations](evidence/live-or5/results.json), [loaded-phone final observations](evidence/live-or5-phone/results.json), [independent phone observations](evidence/live-or5/responsive-results.json), [final cleanup](evidence/live-or5/cleanup.json). [All evidence files and SHA-256 hashes](evidence/live-or5/README.md). The raw initial matrix's phone `load` rows say PASS because that early assertion compared against mobile `innerWidth`, which expands with overflowing content; **do not use those two rows as phone-fit passes**. The final phone run compares against the configured 375px and supplies the authoritative phone rows in the main table. Original raw observations are preserved rather than silently rewritten.

An earlier discarded selector probe used incorrect pause/theme/editor selectors. It was stopped, the selectors corrected against source/DOM, and the desktop matrix rerun. That discarded probe is not counted as product failures and its screenshots are not used here. Existing generated files were verified before publication; no credentials, full process logs or raw request headers are committed. Screenshots are unedited captures of the synthetic live application.

### Exact reproduction commands

Only rerun against the synthetic live service with explicit authorization: these commands intentionally run the demo, save synthetic memory and Reset. They never deploy. From the repo root with Node and the existing dashboard dependencies installed:

```powershell
node --check eval/live_check.cjs
node --check eval/live_responsive_check.cjs
node eval/live_check.cjs --run-live-demo --playwright-root D:/cloudcamp/cloudsentinel-orin/dashboard/web --output eval/evidence/live-or5-recheck
node eval/live_check.cjs --run-live-demo --phone-only --playwright-root D:/cloudcamp/cloudsentinel-orin/dashboard/web --output eval/evidence/live-or5-phone-recheck
node eval/live_responsive_check.cjs --run-live-demo --playwright-root D:/cloudcamp/cloudsentinel-orin/dashboard/web --output eval/evidence/live-or5-responsive-recheck
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -m pytest -q
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe .github/folder_guard.py --branch orin/live-check --base origin/main
```

Live runners intentionally exit nonzero for the recorded responsive/control failures; this is not a pytest failure. Open each linked PNG for visual review; verify PNG hashes with `Get-FileHash <path> -Algorithm SHA256` against the evidence index (JSON checksums normalize CRLF to LF, as documented there). The source snapshot, browser and all start/end times are in the JSON. Re-running may differ because the deployed service is mutable and its exact Git revision is not verified.

### Repository validation and handoff

- **Goal:** OR-5 live check on `orin/live-check`, created from fork-main `1b410ab`. Only `eval/` edits.
- **State:** live checks complete; desktop full demo passes in both themes; phone layout/control findings and pending Seen before dependency recorded with evidence. No owner code fixed.
- **Validation:** 2026-12-08T01:51:49+06:00: `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -m pytest -q` passed: **1771 passed, 12 skipped, 35 deselected** on the main-derived OR-5 source. Both Node helpers pass `node --check`; all 39 local report links and 53 evidence hashes verify. Committed folder guard against `origin/main` passed for **all 57 files, exclusively under `eval/`**; no live failure is represented as a passing product check.
- **Next:** Alif fixes/retests the phone layout and loaded-panel controls. Tamjid completes/verifies TJ-F1; Taseen owns any separately authorized redeploy. Do not merge this PR or deploy as part of this task; teammate approval and all five CI checks remain prerequisites to any later merge.

### Live verdict

**DO NOT SHIP as phone-ready.** The selected 1280px synthetic demo passes in both themes. Phone end-to-end is blocked by reproducible responsive/control issues; Seen before remains dependent on TJ-F1 and a later authorized redeploy. No release action is authorized or performed.
