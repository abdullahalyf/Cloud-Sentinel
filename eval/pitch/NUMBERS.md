# Pitch numbers — OR-2 evidence ledger

Compiled **7 December 2026 (Asia/Dhaka)** from the four requested sources and the
verified harness runs. **All incident, agent, security, retrieval and warehouse data
below are synthetic.** Dollar amounts describe simulation or estimates, not customer
savings, revenue, or real payments.

Source snapshot **H** = `78cf776f0d595c92f3d958fdb37c3b72eb5f1db0` in
`irfanulhoquetaseen/Cloud-Sentinel`, branch `orin/final-round-results`.
H is the actual commit benchmarked for the fresh harness run. For historical rows,
H identifies the version of the source document read, **not** its measurement commit.
`Not recorded` means the source does not supply a measurement commit; a document's
last Git commit is not substituted for it. Historical commands were not rerun here.

## TJ-F3 reconciliation — source located and reconciled

Reconciled **2026-12-08T20:19:35+06:00 (Asia/Dhaka)** against [TJ-F3 PR #86](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/pull/86), branch `tamjid/tj-f3-summary`, and its [authoritative SUMMARY.md](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/blob/76f49ace067d3731ee415dfae3454c854a075f15/docs/research/SUMMARY.md) (source ID **J6**). The document commit is **`76f49ace067d3731ee415dfae3454c854a075f15`**; it is a source snapshot, not the benchmarked product commit. This is an inspection and reconciliation, not a new judge or harness run by Orin.

**Exact provenance:** SUMMARY.md reports that Tamjid reran the scores on **2026-12-08** at product commit **`1b410ab1f1094ccb69bb58c3e8dfa4c164131b4a`** (abbreviated `1b410ab`), on the same local Ollama PC (RTX 4070 SUPER), and obtained the same scores. Its commands are copied under J6 below. This is owner-reported rerun evidence; no per-case raw December 8 transcript is linked by the summary. It preserves the originally recorded answer times; PR #86 reports a new added-latency observation of **469 ms**, rather than the historical **+516/+512 ms**. Do not attribute the historical latency values to the December 8 rerun or replace the original measurement dates/SHAs with the summary's document SHA.

| Metric reconciled | TJ-F3 versus the existing ledger | Result and interpretation |
|---|---|---|
| Corpus and fallback | 70 synthetic incidents: 34 should-stop, 36 healthy; accuracy 0.914, recall 0.824, FPR 0.000 | Agree. Fallback stops 28/34 bad cases and 0/36 healthy cases; this is corpus-specific, not production accuracy. |
| Local models without memory | Qwen 7B accuracy/FPR 0.529/0.750; Qwen 3B 0.500/0.972; Llama 3B 0.486/1.000 | Agree. Historical median latencies 1131, 841 and 818 ms agree; $0 means no API fee, excluding hardware and power. |
| Qwen 7B with memory | Accuracy 0.486; recall rises 0.824 to 0.971; FPR rises 0.750/0.778 to 0.972 | Agree. Accuracy falls from 0.529/0.514 to 0.486; more bad cases stopped comes with almost every healthy case stopped. |
| Fixes, two different denominators | Memory/tool-target subset improves 15/21 (71%) to 17/21 (81%); all 34 should-stop cases worsen 27/34 (79%) to 25/34 (74%) or 24/34 (71%) | Balanced result. The subset checks target identity, not patch-value correctness; it must not be presented as overall fix improvement. |
| Memory latency | Historical p50 1020/1046 to 1536/1558 ms, +516/+512 ms | Agree with the historical ablation. Separate from the 1131 ms standalone Qwen 7B baseline and the December 8 469 ms rerun observation. |
| Cloud judges and cost | Claude, Gemini and OpenAI-compatible models not run; local API fee $0 | No measured cloud accuracy, latency or API cost. The summary's about $0.00016 Claude cost is a prompt/pricing estimate only, not a measured decision. |

The original fallback measurement date remains **2026-11-08**, with original measurement SHA unrecorded. TM-1 local-model measurements remain **2026-11-30**, commit `7c8338b` (source abbreviation). TM-3 memory measurements remain **2026-12-01**, on its branch with integration base `final-dev` at `4ba7bdf`; that base is not an exact TM-3 measurement HEAD. The separate **2026-12-08 score revalidation** at `1b410ab1f1094ccb69bb58c3e8dfa4c164131b4a` now supplies product provenance for the rerun, without filling historical unknown SHAs by inference. The harness, retrieval and warehouse rows were not rerun or re-certified by TJ-F3.

**Historical search:** at 2026-12-08T01:08:16+06:00, the search of 78 visible fork PRs, 81 branch names and candidate trees found no TJ-F3 source. That was a time-scoped observation. PR #86 and the summary above supersede the missing-source blocker; their later discovery does not alter the historical measurements.

**Branch / handoff:** `orin/final-round-results`, PR #73 targeting fork `main`. Only `eval/pitch/NUMBERS.md` changes in this reconciliation. Keep all writes/pushes on `orin/` branches; no main push, PR merge, deploy or official-repository change. The source-discovery blocker is resolved; teammate approval and all five current-head checks (`test`, `adapters`, `compose`, `secrets`, `folder-guard`) remain the recorded review gate. Validation for this update is recorded below.

**Reconciliation validation / next:** 2026-12-08T20:23:27+06:00 (Asia/Dhaka), on the unchanged product code at pre-edit branch head `1f9f0c99a4b46017475dea18644185eb33cdd344`: `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B -m pytest -q` passed **1771 tests, 11 skipped, 35 deselected** (165.93 s). `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B .github/folder_guard.py --branch orin/final-round-results --base origin/main` passed for both eval-only PR files (`eval/RESULTS.md` and this ledger); only this ledger is edited in the reconciliation. The test-generated tuning timestamp was restored and `git diff --check` passed. No judge/model measurements were rerun. After the subbranch push, inspect exact-head CI and teammate approvals; do not infer current CI from the historical green head. PR #77's separately authorized single empty retry is `56111d15e5f46d6d64d52091616cec83ad0e2a19` on `orin/release-check`, with an identical tree to its parent; its required CI was observed running after push. Leave approval/merge/release decisions pending.

## Sources and exact commands

Commands below run from the repository root. For the environment used today, replace
`python` with `.\.venv\Scripts\python.exe`; no activation is required. Set
`$env:PYTHONIOENCODING = 'utf-8'` in PowerShell for the harness result symbols.
No command containing `--write` is needed to reproduce the displayed metrics.

| ID | Source and section | Exact command |
|---|---|---|
| H1 | [RESULTS.md §4: fresh scenario output](../RESULTS.md#4-final-round-verification--7-december-2026-or-2), [harness](../harness.py) | `.\.venv\Scripts\python.exe -m eval.harness --markdown` |
| H2 | [RESULTS.md §4: fresh comparison output](../RESULTS.md#with-vs-without-cloudsentinel--fresh-output), [harness](../harness.py) | `.\.venv\Scripts\python.exe -m eval.harness --compare` |
| J1 | [judge-eval.md: Results block](../../docs/research/judge-eval.md#results) | `python -m brain.judge_eval --judge fallback --runs 1` |
| J2 | [judge-eval.md: TM-1 strict reply format](../../docs/research/judge-eval.md#results-with-the-strict-reply-format-current-code) | `python -m brain.judge_eval --judge ollama --model qwen2.5:3b` |
| J3 | Same TM-1 source as J2 | `python -m brain.judge_eval --judge ollama --model llama3.2:3b` |
| J4 | Same TM-1 source as J2 | `python -m brain.judge_eval --judge ollama --model qwen2.5:7b` |
| J5 | [judge-eval.md: RAG ablation, TM-3](../../docs/research/judge-eval.md#rag-ablation-tm-3-2026-12-01) | `python -m brain.judge_eval --judge ollama --model qwen2.5:7b --memory loo` |
| J6 | [TJ-F3 SUMMARY.md at `76f49ac`](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/blob/76f49ace067d3731ee415dfae3454c854a075f15/docs/research/SUMMARY.md), December 8 score revalidation at `1b410ab1f1094ccb69bb58c3e8dfa4c164131b4a` | Exact commands below; reported by Tamjid, not executed by Orin in this reconciliation |
| M1 | [memory/EVAL.md: retrieval latency](../../telemetry/memory/EVAL.md#incident-memory-retrieval-measurements) | `python -m telemetry.memory.benchmark --counts 5000 10000 --repeats 30` |
| M2 | [memory/EVAL.md: current default thresholds](../../telemetry/memory/EVAL.md#current-default-thresholds-december-2-2026) | `python -m telemetry.memory.eval_retrieval --provider hash` |
| W1 | [warehouse/BENCHMARK.md](../../integrations/warehouse/BENCHMARK.md) | `python -m integrations.warehouse.benchmark --spans 1000000` |
| P1 | [pitch-numbers.md §1: detection to heal](../../docs/research/pitch-numbers.md#1-detection--heal-end-to-end) | `python -m brain.demo_runner --runs 20` |
| P2 | [pitch-numbers.md §2: scale](../../docs/research/pitch-numbers.md#2-scale--the-brain-at-100-500-and-1000-agents) | `python -m brain.scale_bench --agents 100 500 1000 --repeats 3` |
| P3 | [pitch-numbers.md §3: security](../../docs/research/pitch-numbers.md#3-security--three-detectors-precision-and-recall) | `python -m brain.security measure --cases brain/eval_data/security.jsonl` |
| P4 | [pitch-numbers.md §5: tick optimization](../../docs/research/pitch-numbers.md#5-the-brain-at-100-agents--where-the-time-went) | `python -m pytest brain/tests/test_perf.py -q -m perf` |
| P5 | [pitch-numbers.md §8: MCP surface](../../docs/research/pitch-numbers.md#8-the-tool-surface--what-an-operator-can-actually-do) | `python -m pytest brain/tests/test_packaging.py -q -m live` |

J6 lists these exact rerun commands (from the product checkout at `1b410ab1f1094ccb69bb58c3e8dfa4c164131b4a`; Ollama commands need that local service and models):

```bash
python -m brain.judge_eval --judge fallback
python -m brain.judge_eval --judge fallback --memory loo
python -m brain.judge_eval --judge ollama --model qwen2.5:7b
python -m brain.judge_eval --judge ollama --model qwen2.5:3b
python -m brain.judge_eval --judge ollama --model llama3.2:3b
python -m brain.judge_eval --judge ollama --model qwen2.5:7b --memory loo
python -c "print((950*0.10 + 120*0.50) / 1e6)"
```

The final command computes the summary's cloud API cost estimate; it performs no provider call. These commands document source provenance and were not run for this ledger edit.

Each source/command ID below resolves to the linked source and exact command above.
Dates are measurement dates as reported, except the pitch source's dated status is
explicitly distinguished from an unrecorded per-metric measurement date.

## Fresh verification: deterministic fallback harness

Run **2026-12-07, 20:43 Asia/Dhaka**, Python **3.13.17**, Windows, isolated `.venv`.
Both commands exited successfully. No `--judge` override: the harness defaults to
`fallback`. These are virtual-clock simulations, not wall-clock Docker or cloud tests.

| Value | Meaning | Source / command | Date | Measurement commit |
|---|---|---|---|---|
| 90 simulated seconds per scenario | Virtual duration for each synthetic run | H1 / H2 | 2026-12-07 | H |
| 5/5 scenarios passed | Intervention expectations met for this small scenario set; not judge accuracy | H1 | 2026-12-07 | H |
| No action; $0.00 intervention estimate | Healthy subject left alone | H1 | 2026-12-07 | H |
| 3.0 s; PAUSE by fallback | Paraphrase-loop detection latency in virtual seconds | H1 | 2026-12-07 | H |
| 4.0 s; PAUSE by fallback | Exact-loop detection latency in virtual seconds | H1 | 2026-12-07 | H |
| 2.0 s; KILL by rules | Token-bomb detection latency in virtual seconds | H1 | 2026-12-07 | H |
| $2.25 each | Intervention value estimates for paraphrase_loop and exact_loop | H1 | 2026-12-07 | H |
| $14.20 | Token-bomb intervention value estimate | H1 | 2026-12-07 | H |
| $410.00; TOOL_DENY by human | Synthetic tool value denied by the harness simulating a human; no detection latency reported | H1 | 2026-12-07 | H |
| With $0.0480; without $0.0592; saved $0.0112; waste saved 0.0% | Healthy comparison output; cause of spend difference not established | H2 | 2026-12-07 | H |
| With $0.0522; without $0.2135; saved $0.1613; waste saved 96.6% | Paraphrase-loop spend comparison and subject task-waste reduction | H2 | 2026-12-07 | H |
| With $0.0521; without $0.5193; saved $0.4672; waste saved 98.8% | Exact-loop spend comparison and subject task-waste reduction | H2 | 2026-12-07 | H |
| With $0.1019; without $6.4073; saved $6.3054; waste saved 0.0% | Token-bomb spend comparison; preserve the printed task-waste metric | H2 | 2026-12-07 | H |
| With $0.0898; without $0.1164; saved $0.0266; waste saved 0.0% | Tool-call simulated spend comparison, excluding the $410 tool value | H2 | 2026-12-07 | H |

Intervention value estimates and spend differences are different metrics; do not sum
them. `Waste saved (%)` measures subject task-attributed waste, not total-spend reduction.
Do not describe 96.6% as the percentage reduction in total spend. Healthy spend
variation does not demonstrate a healthy-agent intervention benefit.

**Markdown limitation:** at H, `--markdown` is parsed but not used by output logic.
It prints a plain-text table and creates no `eval/BENCHMARK.md`, Markdown table, or
metadata header. `--compare` also prints only to the console. Date and commit were
captured separately; the verified transcript is recorded in `eval/RESULTS.md` §4.

## Historical judge and RAG measurements — not rerun here

J6 separately reports December 8 score revalidation at `1b410ab1f1094ccb69bb58c3e8dfa4c164131b4a` for the judge/RAG scores below. Historical row dates and latency provenance remain unchanged.

All judge rows use the synthetic labelled incident corpus. The fallback results block
and TM-1/TM-3 experiments are separate runs; they are not evidence of a Claude run.

| Value | Meaning | Source / command | Reported date | Measurement commit |
|---|---|---|---|---|
| 70 incidents | Synthetic judge dataset: 34 positive, 36 negative | J1 | 2026-11-08 | Not recorded; source snapshot H |
| Precision 1.000; recall 0.824; F1 0.903; accuracy 0.914; false-positive rate 0.000 | Fallback judge's labelled-corpus performance | J1 | 2026-11-08 | Not recorded; source snapshot H |
| p50/p95 0 ms; $0.000000 per verdict | Deterministic fallback output; not real LLM latency or price | J1 | 2026-11-08 | Not recorded; source snapshot H |
| Accuracy 0.500; FPR 0.972; latency p50/p95 841/1048 ms | Ollama qwen2.5:3b, strict format; model answered all 70, no fallback | J2 | 2026-11-30 | `7c8338b` (source abbreviation) |
| Accuracy 0.486; FPR 1.000; latency p50/p95 818/1080 ms | Ollama llama3.2:3b, strict format; model answered all 70, no fallback | J3 | 2026-11-30 | `7c8338b` (source abbreviation) |
| Accuracy 0.529; FPR 0.750; latency p50/p95 1131/1893 ms | Ollama qwen2.5:7b, strict format; model answered all 70, no fallback | J4 | 2026-11-30 | `7c8338b` (source abbreviation) |
| Accuracy off 0.529/0.514; on 0.486 | Qwen 7B leave-one-out RAG reduced overall accuracy; off values are runs 1/2 | J5 | 2026-12-01 | Exact measurement HEAD not recorded; source snapshot H |
| Recall off 0.824; on 0.971 | Same RAG experiment caught more should-stop cases | J5 | 2026-12-01 | Exact measurement HEAD not recorded; source snapshot H |
| FPR off 0.750/0.778; on 0.972 | Same RAG experiment stopped almost all healthy cases with memory on | J5 | 2026-12-01 | Exact measurement HEAD not recorded; source snapshot H |
| Fix-target match off 15/21 (71%); on 17/21 (81%) | Memory/tool-target subset only; checks target identity, not correctness of patch values | J5 | 2026-12-01 | Exact measurement HEAD not recorded; source snapshot H |
| Fix match, all should-stop cases: off 27/34 (79%); on 25/34 (74%) or 24/34 (71%) | Overall fix match worsens despite the targeted-subset improvement above | J5 / J6 | 2026-12-01; scores revalidated 2026-12-08 per J6 | Original TM-3 HEAD not recorded; rerun product `1b410ab1f1094ccb69bb58c3e8dfa4c164131b4a` |
| Added p50 latency +516/+512 ms | Memory-on minus memory-off latency, runs 1/2 | J5 | 2026-12-01 | Exact measurement HEAD not recorded; source snapshot H |

RAG used SQLite, deterministic hash embeddings and leave-one-out over 70 synthetic
incidents, many near copies. Do not claim an overall RAG accuracy improvement or
production safety. Ollama models were warmed before latency timing; model load time
was excluded. These local models' false-positive rates make them unsuitable as
verified autonomous production controllers. Claude latency, cost and accuracy remain
**unmeasured in the supplied evidence**; the pitch source's prose saying both judges
are measured conflicts with its explicit Claude placeholder. No Claude number is used.

## Historical retrieval and warehouse measurements — not rerun here

| Value | Meaning | Source / command | Reported date | Measurement commit |
|---|---|---|---|---|
| 5,000 docs: median 40.036 ms; p95 48.116 ms | Local SQLite retrieval, hash embeddings, 30 timed repetitions after warm-up | M1 | 2026-11-30 | Not recorded; source snapshot H |
| 10,000 docs: median 85.979 ms; p95 106.345 ms | Same synthetic repeated-family corpus; indexing excluded | M1 | 2026-11-30 | Not recorded; source snapshot H |
| Vector hit@1 0.5000; hit@3 0.6857; MRR 0.6132 | Default-threshold leave-one-out retrieval on 70 synthetic incidents | M2 | 2026-12-02 | Not recorded; source snapshot H |
| Keyword hit@1 0.5286; hit@3 0.7857; MRR 0.6521 | Same corpus and default thresholds; strongest listed retrieval method on these metrics | M2 | 2026-12-02 | Not recorded; source snapshot H |
| Hybrid hit@1 0.5000; hit@3 0.7714; MRR 0.6357 | Same local SQLite evaluation; no improvement over keyword-only on these metrics | M2 | 2026-12-02 | Not recorded; source snapshot H |
| Hybrid+context hit@1 0.4857; hit@3 0.7429; MRR 0.6244 | Context headers include family labels; not a blind unknown-category test | M2 | 2026-12-02 | Not recorded; source snapshot H |
| 1,000,000 synthetic spans | SQLite fixture size for an initial warehouse export | W1 | 2026-12-02 | Not recorded; source snapshot H |
| Export 10.67 s; query/report 0.15 s; total 10.82 s | Initial export into an empty directory; fixture generation excluded | W1 | 2026-12-02 | Not recorded; source snapshot H |

Retrieval used Windows/Python 3.12, SQLite and hash-ngram-v2 for the accuracy evaluation;
M1 used 384-dimensional hash embeddings. The default accuracy table has vector and
fused-score floors of 0.15; it differs from the earlier zero-vector-floor table.
MRR is over retrieved candidate incidents, not only the first three. These are not
hosted Supabase accuracy or latency measurements. The latency corpus repeats one
family and query. Warehouse results do not establish incremental or hosted performance.

## Earlier pitch-source claims — reported, not freshly verified

The source is dated **2026-11-08**; it does not give a measurement commit or a separate
run date for each row below. That status date must not be presented as fresh verification.
The source has later edits (including its MCP count); its top-level date alone does not
date those edits. Use these historical claims with their limitations attached.

| Value | Meaning | Source / command | Date provenance | Measurement commit |
|---|---|---|---|---|
| Detect 5.0 s; judge 1.0 s; act 0.0 s; heal 0.0 s; total 6.0 s | Synthetic virtual-clock detection-to-heal stages for one repeated demo incident | P1 | Source status 2026-11-08; per-run date not recorded | Not recorded; source snapshot H |
| 20/20 runs held assertions | Same seeded incident repeated; not 20 independent production incidents | P1 | Source status 2026-11-08; per-run date not recorded | Not recorded; source snapshot H |
| $2.2344 saved; 648,720 tokens; $0.0093 spent | Demo simulation's reported savings estimate, tokens and spend | P1 | Source status 2026-11-08; per-run date not recorded | Not recorded; source snapshot H |
| 100 agents p95 11.0 ms; 500 agents p95 50.2 ms; 1,000 agents p95 129.2 ms | Synthetic scale benchmark; published p95 is the minimum of three repeats | P2 | Source status 2026-11-08; per-run date not recorded | Not recorded; source snapshot H |
| 115 labelled cases; 30 adversarial negatives | Synthetic security evaluation corpus | P3 | Source status 2026-11-08; per-run date not recorded | Not recorded; source snapshot H |
| Precision 1.0; recall 1.0 for each listed detector | tool_description_poisoning (40 cases), secret_in_tool_output (40), retrieved_content_injection (35); corpus-specific | P3 | Source status 2026-11-08; per-run date not recorded | Not recorded; source snapshot H |
| Tick p95 513 ms before; 13.2 ms after at 100 agents | Historical optimization claim; separate experiment from P2 | P4 | Source status 2026-11-08; per-run date not recorded | Not recorded; source snapshot H |
| 200 SQLite commits per tick before; 1 after | Historical batching mechanism reported alongside P4 | P4 | Source status 2026-11-08; per-run date not recorded | Not recorded; source snapshot H |
| 18 MCP tools | Reported installed tool surface; not a latency or accuracy measurement | P5 | Per-measurement date not recorded | Not recorded; source snapshot H |

Do not turn the virtual 6.0 s or 0.0 s stages into real container timing claims.
The scale source's spread descriptions disagree with each other; no spread or universal
capacity claim is copied here. P4's test checks a performance property; running it today
would not reconstruct the old before/after experiment. Historical state-dependent policy
backtest savings are omitted because the original store snapshot is not supplied.
No customer revenue, competitor comparison, cloud judge performance, or new performance
improvement is inferred from these sources.


## Pitch HTML claim audit — 7 December 2026

Checked at **21:04 Asia/Dhaka**, source snapshot and checkout commit **H**.
The inspection date is not a measurement date. The three files inspected were
[20-pitch-problem.html](../../dashboard/design/20-pitch-problem.html),
[21-pitch-architecture.html](../../dashboard/design/21-pitch-architecture.html), and
[22-pitch-result.html](../../dashboard/design/22-pitch-result.html).
Neither `$132.12` nor `14 attempts in 60 s` appears in these current files.
The problem slide instead says "Repeated lookups"; the result slide shows the
synthetic demo's **$2.2344** estimate and cites `docs/research/pitch-numbers.md`.
No dashboard files were changed by this audit.

| Requested value | Meaning and source finding | Reproduction command / evidence status | Verification date | Commit |
|---|---|---|---|---|
| $132.12 | **Synthetic test fixture, not measured savings.** Literal input to `fmtUsd` and `compareSpend` in [costView.test.ts](../../dashboard/web/src/utils/__tests__/costView.test.ts), and hardcoded `saved_usd` in a mocked `getRoi` response in [demo.test.ts](../../dashboard/web/src/utils/__tests__/demo.test.ts). Absent from all four OR-2 measurement sources and the verified harness output. | **Measured reproduction command: not found in any source.** The search below locates literals only; passing a formatting/demo test would not establish savings of this amount. | 2026-12-07 (inspection; measurement date unavailable) | H (inspected source; measurement commit unavailable) |
| 14 attempts in 60 s | **Synthetic narrative fixture, not a counted benchmark.** [mock_api.py `_verdict()`](../../shared/mocks/mock_api.py) hardcodes "repeated 14x in 60s"; `_postmortem_for()` hardcodes "14 times in 60s". [DECISION.md §5](../../docs/DECISION.md) also uses this wording in the scripted demo. Absent from the four OR-2 measurement sources and verified harness results. | **Measured reproduction command: not found in any source.** The Python command below was executed successfully and reproduces the static mock wording only; it does not generate or count attempts over a timed interval. | 2026-12-07 (inspection; measurement date unavailable) | H (inspected source; measurement commit unavailable) |

### Exact audit commands

Run from the checkout root in PowerShell. Git searches inspect tracked sources at H,
so they exclude installed dependencies and this newly written ledger.

```powershell
# These searches return no matches (exit 1) in the three current pitch HTML files.
rg -n -F -e '132.12' -e '14 attempts' -e '14x' -e '14 times' -e '60s' -e '60 s' dashboard/design/20-pitch-problem.html dashboard/design/21-pitch-architecture.html dashboard/design/22-pitch-result.html

# Trace the literals and wording across tracked source at the inspected commit.
git grep -n -I -F -e '132.12' -e '13212' HEAD -- . ':!*.svg' ':!*.map' ':!package-lock.json' ':!*.lock'
git grep -n -I -F -e '14x in 60s' -e '14 times in 60s' -e '14× in 60s' HEAD -- shared docs dashboard

# Reproduce the synthetic mock text without starting a server or running a judge.
.\.venv\Scripts\python.exe -c "from shared.mocks.mock_api import _verdict; print(_verdict()['reason'])"
```

Observed mock output:

```text
Same intent 'order 4471 status' repeated 14x in 60s with failing tool calls; log text addressed to the monitor treated as a red flag.
```

Neither requested number is approved here as an empirical pitch metric. The mock's
`source="claude"` label is also fixture data, not evidence that Claude judged this incident.
