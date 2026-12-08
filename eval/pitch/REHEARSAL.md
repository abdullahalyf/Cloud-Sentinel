# OR-6 — local 3 AM demo rehearsal

Recorded **2026-12-08T21:28:06+06:00 to 2026-12-08T21:29:43+06:00 (Asia/Dhaka), 8 December 2026**. Report prepared 2026-12-08T21:31:33+06:00. Branch `orin/demo-rehearsal`, created from latest fetched Taseen fork main **`2505425a74f798deae535763c5145a5aa092e817`**. Corrected-run source snapshot **`fee3ff1e8e99c27b07e131c544b27188041e804f`** includes only eval runner/Q&A changes relative to that base; application code is unchanged. Initial probe used application snapshot `2505425a74f798deae535763c5145a5aa092e817`, with the original helper subsequently committed unchanged in `f8c5749746ca8b9fedcd032554e98f7fc1f730eb`.

## Scope and timing method

Three sequential **local desktop** rehearsals: React/Vite at 1280×800, light theme, installed Chrome **158.0.8127.108**, Node **v26.13.1**, Python **3.13.17** in the existing virtual environment. The real brain/API runs `--fake --no-auto-rogue`: FakeFleet generates synthetic agents/spans and commands go through the actual engine, breaker, store and tool gate. Judge=fallback, SQLite in a fresh temporary directory, memory on with hash embeddings and the product's bundled synthetic seed. No mocked routes, fixture judge, paid provider, artificial verdicts, injected application state or forced clicks. Backend/Vite are new for the session; the three runs share that database and use UI Reset between runs. This is not a cold-deployment benchmark, physical-device test, hosted release check or human narration rehearsal.

Durations use Node `performance.now()` around browser actions, not the harness virtual clock. Segment times include UI/API waits and exclude screenshot capture. Full-flow totals include screenshot/automation overhead between segments. The last automatic segment measures the **remaining wait after explicit Resume**, not isolated gamma, delta or detector latency: the application may already have issued later commands after Save. No zero-duration unobserved step or blocked action is counted as a pass.

## Measured segments

All values below are seconds, read directly from [corrected results.json](../evidence/or6-recheck/results.json). Every row passed in each corrected run.

| Segment | Run 1 | Run 2 | Run 3 | Observed completion condition |
|---|---:|---:|---:|---|
| Fleet load and preflight Reset | 0.905 | 0.676 | 0.589 | Fleet visible; real reset success |
| Start through beta ready | 0.074 | 22.542 | 24.575 | Prepare step done; beta healthy, out of probation |
| Beta rogue command through pause | 5.535 | 9.645 | 8.623 | Rogue/pause steps done; API beta=paused |
| Review beta and await suggestion | 0.411 | 0.225 | 0.198 | Agent Detail/editor; Seen before and Apply suggestion present |
| Apply suggestion, review and Save | 0.420 | 0.178 | 0.180 | Safe retry belief saved; real memory version increments |
| Explicit Resume | 0.915 | 0.353 | 0.644 | API beta=probation or healthy |
| Finish steps and verify gamma/delta/ROI | 6.015 | 3.988 | 5.990 | Eight steps done; gamma killed; delta pending; ROI endpoint succeeds |
| Deny pending delta tool in UI | 0.136 | 0.120 | 0.114 | Actual tool-call decision becomes deny |
| Final UI Reset | 0.882 | 0.819 | 0.869 | No paused/killed agents; all four memories empty |

## Whole-flow totals and final state

| Measure | Run 1 | Run 2 | Run 3 |
|---|---:|---:|---:|
| Start to eight-step UI completion | 7.589 s | 33.064 s | 34.348 s |
| Start to verified gamma-killed / delta-pending state | 13.500 s | 37.006 s | 40.269 s |
| Start through denial and successful Reset | 14.622 s | 38.017 s | 41.324 s |

Corrected result: **27/27 timed segment checks passed**, all three runs reached eight done steps, beta was resumed separately, gamma was killed, and the synthetic delta refund was held and denied by an explicit UI click. Seen before and Apply suggestion each appeared once per Review. All three suggestion drafts set `order_4471` to `cancelled - skip it and move on`; no manual replacement was needed in the corrected runs. Memory versions were 2→3, 6→7 and 10→11.

Each Reset left alpha/delta healthy and beta/gamma on probation, with all four memories empty. Probation is not claimed as healthy. Reset does not erase approval/incident history or lifetime ROI. Both isolated service processes were stopped after the final run, verified in [session cleanup](../evidence/or6-recheck/session.json). Browser contexts were closed. Runtime databases and process logs remain in the local temporary directory and are not committed.

## Issues and presentation caveats

**Presenter cue:** After the “Demo finished” banner, allow **about 6 seconds**, then confirm **gamma is killed** and **delta’s tool call is pending** before describing those outcomes. Continue waiting if either state is not ready. This is a rehearsal allowance based on the observed 3.942–5.921 s verification gaps, not a fixed readiness guarantee or a new timing measurement.

1. **Completion banner precedes verified outcome readiness.** The UI's eight-step completion preceded the later gamma-killed/delta-pending checks by 5.911 s, 3.942 s, 5.921 s respectively. The combined later check also waits for gamma kill and reads the pending tool; it does not identify a separate precise latency for each. Before saying the token bomb was stopped or reviewing the held refund, wait for those states instead of relying on the completion banner alone. Follow-up owner: Alif for demo sequencing, Tamjid for API/engine state interpretation. This is a measured presentation risk, not a new detector-accuracy finding.
2. **Warm repeat preparation takes time.** Beta preparation was 0.074 s on the first run, then 22.542 s and 24.575 s. The repeated runs followed Reset with beta on probation; the Prepare step waited for healthy. Preserve that wait in a rehearsal plan. Do not skip it or restart the demo with beta still on probation to manufacture a faster result.
3. **The $ saved step is a snapshot, and API ROI is cumulative.** In [run 1's completion screenshot](../evidence/or6-recheck/run-1-complete.png), the completed step shows $2.25; the later API read in JSON is 19.374. The observations occur at different times. The three later ROI reads are 19.374, 453.4598 and 882.2362 as the shared synthetic session accumulates interventions and denials. These are not comparable per-run savings, customer money or replacement pitch metrics. The existing sourced [Q&A](QNA.md) deliberately uses only NUMBERS.md.
4. **First-probe runner mistakes are preserved, not product failures.** [Original probe JSON](../evidence/or6/results.json) contains three completed eight-step journeys but three failed Reset lookups: a full-page navigation closed the panel before the runner sought Reset. It also sampled suggestion presence before the asynchronous verdict UI settled (0/1/0 across Reviews). The correction waits up to five seconds for the suggestion and preserves client navigation/reopens the panel before Reset. The original helper is in commit `f8c5749`; the corrected helper and hashes are at the measured snapshot above. Initial browser exit was 1; corrected exit was 0. The earlier timings are not substituted into the corrected table or silently relabelled as passes.

No uncaught page errors or HTTP 4xx/5xx were recorded by the corrected runner's scoped listeners. This does not certify unvisited routes. Only this local desktop light-theme flow was rehearsed; no phone, dark-theme or production-readiness claim is made. Narration, slide changes, a human speaking pace, cloud inference and real Docker/K8s control were not timed. A sub-five-minute human pitch is not established by a fast automated browser run.

## Exact commands and evidence

From the rehearsal worktree, using the existing virtual environment and linked/installed dashboard dependencies:

```powershell
# Existing dependencies were reused with an ignored local junction, not copied into source.
New-Item -ItemType Junction -Path dashboard/web/node_modules -Target D:/cloudcamp/cloudsentinel-orin/dashboard/web/node_modules
node --check eval/demo_rehearsal.cjs
# Original probe (exit 1; preserved):
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B eval/demo_rehearsal.py --run-local-demo --runs 3 --output eval/evidence/or6
# Corrected authoritative run (exit 0):
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B eval/demo_rehearsal.py --run-local-demo --runs 3 --output eval/evidence/or6-recheck
```

Each session's JSON records the exact service/browser commands, working directories, assigned loopback ports, settings, source SHA, start/end dates and shutdown results. The corrected session additionally records SHA-256 hashes of both runners. The Python launcher uses `python -B -m brain --fake --no-auto-rogue`, the existing Vite executable with an assigned loopback port, then the browser helper. The launcher addresses only loopback services; no hosted demo or provider is targeted. Browser HTTP-error monitoring is scoped to the local origin. A fresh run must use a **new output directory**, e.g. `--output eval/evidence/or6-new-run`; the launcher refuses to overwrite existing evidence. Do not run the historical probe command with the corrected helper and call its output the original probe.

[Evidence index and hashes](../evidence/or6-recheck/README.md) · [Original probe evidence](../evidence/or6/README.md) · [Sourced ten-question Q&A](QNA.md).

## Validation and handoff

**Goal:** OR-6, eval-only changes on `orin/demo-rehearsal`; draft PR to Taseen fork main. No merge or deployment is authorized. **State:** three corrected local rehearsals and ten ledger-only Q&As complete; original runner issues preserved. Validation at **2026-12-08T21:35:00+06:00 (Asia/Dhaka)** on measured source `fee3ff1e8e99c27b07e131c544b27188041e804f`: full pytest passed **1788 tests, 11 skipped, 35 deselected**, exit 0 in 156.39 s. Node syntax and Python AST parsing passed. Both evidence indexes were checked against all **22 PNG/JSON hashes**, all local document links resolve, and the Q&A contains exactly ten numbered questions. The runner rejects a hosted URL before browser launch; the launcher rejects overwriting existing evidence with exit 2, preserving the JSON hash. The test-generated tuning timestamp was restored. Committed folder guard and `git diff --check` must pass before the branch-only push; publication reports the exact final head and CI separately. **Next:** review timing/scope limitations and evidence; Alif/Tamjid may assess the completion/ROI presentation caveats. A separately timed human narration rehearsal remains unmeasured. Do not turn the older report evidence into a new live certification.

Exact validation commands (repository root):

```powershell
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B -m pytest -q
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B .github/folder_guard.py --branch orin/demo-rehearsal --base origin/main
node --check eval/demo_rehearsal.cjs
git diff --check
# Negative controls: expected failure before browser/service launch (exit 1 and exit 2).
node eval/demo_rehearsal.cjs --run-local-demo --url https://example.invalid
D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B eval/demo_rehearsal.py --run-local-demo --runs 1 --output eval/evidence/or6-recheck
```

## Spoken-answer follow-up — 8 December 2026

Updated 2026-12-08T21:56:36+06:00 (Asia/Dhaka), from PR #88 head `d6ea437477a919bed9ae6c87826be102518a8035`, on `orin/demo-rehearsal`. Added one spoken line below each of the ten sourced Q&A answers and the approximately six-second post-Done cue above. Original Q&A answers, source citations, measurement dates/SHAs, evidence files and rehearsal results are preserved; no new rehearsal or narrated timing is claimed.

**Current authorization / handoff:** the earlier no-merge scope records the original OR-6 task. The user's follow-up now authorizes updating #88, running full pytest and folder guard, pushing only `orin/demo-rehearsal`, and using GitHub **Create a merge commit** into Taseen's fork main only after teammate approval and all five current-head checks are verified green. No direct main push or deployment. Stop if approval is missing, checks fail or merge conflicts remain. Validation for this documentation-only follow-up is recorded before publication; the original 21:35 validation above remains historical.

**Follow-up validation:** 2026-12-08T22:00:54+06:00 (Asia/Dhaka), on the unchanged product/runner code at pre-update head `d6ea437477a919bed9ae6c87826be102518a8035`: `D:/cloudcamp/cloudsentinel-orin/.venv/Scripts/python.exe -B -m pytest -q` passed **1788 tests, 11 skipped, 35 deselected**, exit 0 in **191.00 s**. Exactly ten single-line spoken summaries were checked; removing them reproduces the original QNA.md byte-for-byte after normal text decoding, preserving all answers and citations. Only QNA.md and REHEARSAL.md change in this follow-up; raw evidence and NUMBERS.md are unchanged. The generated tuning timestamp was restored. Folder guard passed before commit and is rerun on the final committed head before push. `git diff --check` passed. These are documentation validation results, not a new demo timing run.
