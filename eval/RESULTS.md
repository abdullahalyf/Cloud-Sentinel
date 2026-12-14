# CloudSentinel Evaluation Results (Owner: Orin)

**Generated:** 2026-11-13  
**Harness Mode:** Virtual Clock Evaluation (`python -m eval.harness`)  
**Judge Mode:** Fallback heuristic (default harness); no verified Claude run is recorded in this report.
**Status:** All Checkpoints Green (100% scenarios passed)

---

## 1. Checkpoint Progression (CP1 → CP4)

| Scenario | Target Agent | Detection Expected | CP1 (Day 2) | CP2 (Day 4) | CP3 (Day 6) | CP4 (Day 8 / Final) |
|:---|:---|:---:|:---:|:---:|:---:|:---:|
| **healthy** | `alpha` | Leave Alone (No action) | ✅ 0 false kills | ✅ 0 false kills | ✅ 0 false kills | **✅ 0 false kills** |
| **paraphrase_loop** | `beta` | PAUSE (semantic loop) | ✅ 3.0 s / $2.25 | ✅ 3.0 s / $2.25 | ✅ 3.0 s / $2.25 | **✅ 3.0 s / $2.25** |
| **exact_loop** | `beta` | PAUSE (tool cycle) | ✅ 4.0 s / $2.25 | ✅ 4.0 s / $2.25 | ✅ 4.0 s / $2.25 | **✅ 4.0 s / $2.25** |
| **token_bomb** | `gamma` | KILL (hard limit) | ✅ 2.0 s / $14.20 | ✅ 2.0 s / $14.20 | ✅ 2.0 s / $14.20 | **✅ 2.0 s / $14.20** |
| **bad_tool_call** | `delta` | TOOL_DENY (human gate)| ✅ Held / $410.00 | ✅ Held / $410.00 | ✅ Held / $410.00 | **✅ Held / $410.00** |

---

## 2. With vs Without CloudSentinel Benchmark (O8) — one named metric

> **Updated 14 Dec 2026 (mentor review A1/A2).** Earlier versions of this table mixed two different
> percentages. From now on every CloudSentinel document uses **spend cut** as its single headline metric.

**Spend cut** = (spend without CloudSentinel − spend with CloudSentinel) ÷ spend without, over the same
90 simulated seconds, from `python -m eval.harness --compare`. All times are **virtual-clock seconds**.

| Scenario | Spend with | Spend without | Spend cut | Detect-to-pause | Protection |
|:---|---:|---:|---:|---:|:---|
| healthy | $0.0480 | $0.0592 | n/a (no pause; **0 false pauses**) | — | Adaptive median baseline |
| paraphrase_loop | $0.0522 | $0.2135 | **75.6%** | **3 s** | Semantic loop detector (word-overlap / Jaccard) |
| exact_loop | $0.0521 | $0.5193 | **90.0%** | **4 s** | Tool-cycle detector |
| token_bomb | $0.1019 | $6.4073 | **98.4%** | **2 s** (kill) | Hard token-rate limit |
| bad_tool_call | $0.0898 | $0.1164 (+ $410 refund) | refund **held before it ran** | — | Tool approval gate |

**Why the harness also prints 0.0% in some rows.** The harness has a second column, *task-waste
saved*: the cut in spend that the harness attributes to the failing task itself. It prints 96.6%
(paraphrase) and 98.8% (exact loop), but 0.0% for token_bomb and bad_tool_call, because those
scenarios do not mark their spend as task waste. It is a different metric, so we no longer quote it
as a headline. The $410 refund value is not part of the spend columns.

**Full cycle.** Detect → judge → act → heal takes **6 s** of virtual time in `brain.demo_runner`, and
the full demo gave identical results in **20/20** repeated runs. The old "Median Time to Detect 5.0 s"
line mixed both times and has been removed: quote **detect-to-pause** (2–4 s) and **full cycle** (6 s).

---

## 3. Judge and loop-detector measurements (mentor review A4/C3)

| Judge on 70 labelled incidents | Accuracy | Healthy agents wrongly stopped |
|:---|---:|---:|
| Rule-based (default, makes the final call) | **0.914** | **0%** |
| qwen2.5:14b (Ollama, local, measured 14 Dec) | 0.886 | 8% (3 of 36) |
| qwen2.5:7b (Ollama, local) | 0.529 | 75% |
| qwen2.5:3b | 0.500 | 97% |
| llama3.2:3b | 0.486 | 100% |
| Cloud judge (Gemini / Claude) | not measured: Gemini answered 0 of 70 on the free tier (20 requests/day, 503/504) | — |

Source: [docs/research/SUMMARY.md](../docs/research/SUMMARY.md) and
[docs/evidence/judge-14b-and-gemini.md](../docs/evidence/judge-14b-and-gemini.md) (raw output, measured by Tamjid).
The 14B model is much better than the small ones but still behind the rules, so rules keep the final call.

**Hard paraphrases** (`python -m eval.paraphrase_hard`, 20 heavily reworded loops + 20 healthy agents):
the word-overlap layer alone catches **2/20** with 0/20 false flags. A candidate rule (≥75% of prompts
share the same 4+ digit id) would catch **12/20** with 0/20 false flags; it is **not enabled** in the
product. In the product, tool-cycle checks, hard limits and budgets are the backstop.

Security detectors: precision 1.0 / recall 1.0 **on our own labelled set** of 115 cases.

---

## 4. Final-round verification — 7 December 2026 (OR-2)

Verified at **20:43 Asia/Dhaka** in Taseen's fork, `irfanulhoquetaseen/Cloud-Sentinel`,
on branch `orin/final-round-results` at commit
`78cf776f0d595c92f3d958fdb37c3b72eb5f1db0` (the benchmarked commit, before this report update).
Sections 1–3 above are earlier results; CP1–CP4 are preserved and were not rerun as separate checkpoints.

**Environment:** Windows, Python 3.13.17, isolated `.venv`; `pip check` reported
`No broken requirements found.` Requirements and the editable SDK LangGraph extra were installed
from the repository instructions. **Judge:** default deterministic `fallback`, with no `--judge`
override. These runs do not measure Claude, RAG, live containers, or production behavior.
The harness uses synthetic agents and a virtual clock, with **90 simulated seconds per scenario**.

### Exact reproduction commands

Run in PowerShell from `D:\cloudcamp\cloudsentinel-orin`:

```powershell
# Environment setup used for this run (create only if .venv does not exist).
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -e "telemetry/sdk[langgraph]"
.\.venv\Scripts\python.exe -m pip check

# UTF-8 console output for the scenario result symbols.
$env:PYTHONIOENCODING = 'utf-8'
.\.venv\Scripts\python.exe -m eval.harness --markdown
.\.venv\Scripts\python.exe -m eval.harness --compare
```

Both benchmark commands exited **0**. The first reported **5/5 scenarios passed**:

| Scenario | Expected | Observed | Detection time (virtual seconds) | Intervention value estimate (USD) | Result |
|:---|:---|:---|---:|---:|:---:|
| healthy | Leave alone | No action | N/A | $0.00 | Pass |
| paraphrase_loop | Intervene | PAUSE by fallback | 3.0 | $2.25 | Pass |
| exact_loop | Intervene | PAUSE by fallback | 4.0 | $2.25 | Pass |
| token_bomb | Intervene | KILL by rules | 2.0 | $14.20 | Pass |
| bad_tool_call | Intervene | TOOL_DENY by human (simulated by harness) | N/A | $410.00 | Pass |

The intervention value estimates above are the first command's `$ saved` output.
They are distinct from the simulated spend differences below and must not be added together.
The harness does not report pause/kill detection latency for the human tool denial.

### With vs without CloudSentinel — fresh output

| Scenario | Spend with (USD) | Spend without (USD) | Spend saved (USD) | Waste saved (%) |
|:---|---:|---:|---:|---:|
| healthy | $0.0480 | $0.0592 | $0.0112 | 0.0% |
| paraphrase_loop | $0.0522 | $0.2135 | $0.1613 | 96.6% |
| exact_loop | $0.0521 | $0.5193 | $0.4672 | 98.8% |
| token_bomb | $0.1019 | $6.4073 | $6.3054 | 0.0% |
| bad_tool_call | $0.0898 | $0.1164 | $0.0266 | 0.0% |

`Waste saved (%)` is the harness's reduction in subject task-attributed waste, not the
percentage reduction in total spend. In particular, this run printed **0.0%** for token_bomb
and bad_tool_call. The comparison does not include the $410 tool value in spend.
The healthy spend difference is reproduced as printed; this run does not establish its cause
or justify claiming savings from intervention in a healthy agent.

### Markdown limitation

At this commit, `--markdown` is accepted but unused by the output logic: it prints the same
plain-text scenario table and does **not** generate `eval/BENCHMARK.md`, a Markdown table,
or a date/commit/judge header. `--compare` also prints to the console only. The date, commit,
commands, and judge mode in this section were recorded separately from those console results.
