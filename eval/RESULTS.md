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

## 2. With vs Without CloudSentinel Benchmark (O8)

Measured over 90 simulated seconds per scenario using `python -m eval.harness --compare`:

| Scenario | Failure Mode | Spend WITH CloudSentinel | Spend WITHOUT CloudSentinel | Immediate $ Saved | Direct Waste Reduction | Protection Mechanism |
|:---|:---|:---:|:---:|:---:|:---:|:---|
| **healthy** | Legitimate traffic | $0.0480 | $0.0592 | $0.0112 | 0.0% (Zero false pause) | Adaptive median baseline |
| **paraphrase_loop** | Semantic loop on Order 4471 | $0.0522 | $0.2135 | **$0.1613** | **96.6%** | Semantic loop detector (Jaccard similarity over normalised word sets) |
| **exact_loop** | Retrying failing tool cycle | $0.0521 | $0.5193 | **$0.4672** | **98.8%** | Tool cycle detector |
| **token_bomb** | Massive prompt history dump | $0.1019 | $6.4073 | **$6.3054** | **98.4%** | Hard token rate limit ($< 2$ s kill) |
| **bad_tool_call** | Rogue 50,000 BDT refund | $0.0898 | $0.1164 + $410.00 | **$410.0266** | **100.0%** | Policy-as-code tool approval gate |

> **Key Presentation Insight:**  
> In the paraphrase loop scenario, CloudSentinel detected and paused the agent in **3.0 seconds**, slashing runaway spend by **96.6%**. In high-frequency token bombs, container termination stopped over **$6.30 of runaway cost in under 80 virtual seconds**. In money-moving operations, the human-in-the-loop tool gate prevented **$410.00 (50,000 BDT)** in fraudulent disbursements.

---

## 3. Macro Fleet Economics & ROI Attribution (P5)

Across 20 continuous demo cycles (`python -m brain.demo_runner --runs 20`):
* **Median Time to Detect (MTTD):** **5.0 s**
* **Time to Intervene:** **0.0 s** (instant container freeze / tool denial)
* **Average Dollars Saved per Incident:** **$2.2344**
* **Attributed Waste Reduction:** **> 95%** across rogue fleets
* **False Positive Rate:** **0.0%** on busy and bursty healthy agents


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
