# Judge Q&A — OR-6

Prepared **2026-12-08T21:25:43+06:00 (Asia/Dhaka)**. Sole factual source: [NUMBERS.md](NUMBERS.md) as stored at fork-main commit **`2505425a74f798deae535763c5145a5aa092e817`**, Git blob **`c4758f3257b5ce3910aabc85aef8c9926b686e26`**. The ledger is pinned [here](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/blob/2505425a74f798deae535763c5145a5aa092e817/eval/pitch/NUMBERS.md). The answers below add no new benchmark results. All incidents and workloads are synthetic; costs and savings are simulated or estimated.

## 1. How quickly did CloudSentinel stop a loop?

In the five-scenario fallback harness, the paraphrase loop was paused after **3.0 simulated seconds**; the exact loop took **4.0 simulated seconds**. These are virtual-clock results, not wall-clock browser, Docker or production timings. Five scenarios passing does not mean 100% judge accuracy.

**Spoken:** In our virtual-clock test, the paraphrase loop paused in three simulated seconds and the exact loop in four.

Source: [Fresh verification](NUMBERS.md#fresh-verification-deterministic-fallback-harness), H1. Measured 2026-12-07 at `78cf776f0d595c92f3d958fdb37c3b72eb5f1db0`.

## 2. What does the 96.6% saving actually mean?

It means **subject task-attributed waste reduction** in the paraphrase-loop simulation. Total spend was **$0.0522 with** CloudSentinel versus **$0.2135 without**, a difference of **$0.1613** over 90 simulated seconds. The separate **$2.25** intervention-value estimate is a different metric. We do not add them or call 96.6% total-spend reduction or customer savings.

**Spoken:** In the synthetic paraphrase-loop run, spend fell by $0.1613; the 96.6% figure measures task-attributed waste reduction, not total-spend reduction.

Source: [Fresh verification and metric definitions](NUMBERS.md#fresh-verification-deterministic-fallback-harness), H1/H2. Same 2026-12-07 harness SHA as answer 1.

## 3. What did the token-bomb and risky-tool tests establish?

The token bomb was killed by rules after **2.0 simulated seconds**. Its **$14.20** intervention estimate differs from the **$6.3054** with/without spend difference; the printed task-waste reduction for that case is **0.0%**. In the risky-tool case, the harness simulates a human denying **$410.00** of synthetic tool value. No real transfer or detector latency is established by that denial.

**Spoken:** In simulation, rules killed the token bomb in two seconds, and a simulated human denied $410 of synthetic tool value.

Source: [Fresh verification](NUMBERS.md#fresh-verification-deterministic-fallback-harness), H1/H2. Same 2026-12-07 harness SHA as answer 1.

## 4. How accurate is the fallback judge?

On **70 synthetic incidents**—34 should-stop and 36 healthy—it had **0.914 accuracy**, **0.824 recall**, **1.000 precision** and **0.000 false-positive rate**. It stopped **28 of 34** bad cases and none of the 36 healthy cases. That is evidence for this small corpus, not a production guarantee.

**Spoken:** On 70 synthetic cases, fallback stopped 28 of 34 bad cases and none of the 36 healthy cases.

Source: [TJ-F3 reconciliation](NUMBERS.md#tj-f3-reconciliation--source-located-and-reconciled) and [historical judge measurements](NUMBERS.md#historical-judge-and-rag-measurements--not-rerun-here), J1/J6. Original fallback date 2026-11-08, original measurement SHA unrecorded; Tamjid reports score revalidation on 2026-12-08 at `1b410ab1f1094ccb69bb58c3e8dfa4c164131b4a`.

## 5. Are the local AI judges safer than those rules?

The measurements do not support that claim. Without memory, **Qwen 7B** had accuracy/FPR **0.529/0.750**, **Qwen 3B 0.500/0.972**, and **Llama 3B 0.486/1.000**. Llama's perfect recall comes with stopping every healthy case. These false-positive rates do not support autonomous production control.

**Spoken:** In our synthetic tests, these small local models stopped too many healthy cases to support autonomous production control.

Source: [Historical judge measurements and limits](NUMBERS.md#historical-judge-and-rag-measurements--not-rerun-here), J2/J3/J4/J6. Original local-model runs: 2026-11-30 at source abbreviation `7c8338b`; December 8 score revalidation is separately attributed in answer 4.

## 6. Did adding RAG improve the judge overall?

No. On Qwen 7B, memory increased recall from **0.824 to 0.971**, but accuracy fell from **0.529/0.514 to 0.486**, and the false-positive rate rose from **0.750/0.778 to 0.972**. It caught more bad cases while stopping almost every healthy case. The leave-one-out corpus has many near copies, which limits generalisation.

**Spoken:** With memory, Qwen 7B caught more bad cases, but accuracy fell to 48.6% and the false-positive rate rose to 97.2% in our synthetic test.

Source: [Historical judge and RAG measurements](NUMBERS.md#historical-judge-and-rag-measurements--not-rerun-here), J5/J6. Original memory runs: 2026-12-01; exact measurement HEAD unrecorded. Integration base `4ba7bdf` is not that exact HEAD. December 8 score revalidation is separately attributed in answer 4.

## 7. Why mention better fixes if memory made accuracy worse?

Because the two fix metrics have different denominators. Memory/tool-target identification improved from **15/21 (71%) to 17/21 (81%)**, but fix matches over **all 34** should-stop cases fell from **27/34 (79%) to 25/34 (74%) or 24/34 (71%)**. The subset checks target identity, not whether patch values are correct. It is not an overall fix-quality improvement.

**Spoken:** Memory found the right target more often, from 15 to 17 of 21, while overall fix matches fell from 27 to 25 or 24 of 34.

Source: [Balanced TJ-F3 reconciliation](NUMBERS.md#tj-f3-reconciliation--source-located-and-reconciled), J5/J6. Same original memory-run and score-revalidation provenance as answer 6.

## 8. How much extra latency did memory add?

In the historical paired Qwen 7B runs, p50 went from **1020/1046 ms to 1536/1558 ms**, an increase of **516/512 ms**. The standalone local-model median of **1131 ms** is a separate experiment. PR #86's December 8 rerun reported **469 ms** of added latency; it did not replace the historical times. These are local-PC observations, not cloud-service latency promises.

**Spoken:** The historical paired local Qwen 7B runs added about half a second with memory; the December 8 rerun reported 469 milliseconds.

Source: [Exact provenance and latency reconciliation](NUMBERS.md#tj-f3-reconciliation--source-located-and-reconciled), J4/J5/J6. Historical latency dates remain November 30 and December 1; the December 8 score rerun is at the SHA in answer 4. J6's document commit is `76f49ace067d3731ee415dfae3454c854a075f15`, which is not a benchmark product SHA.

## 9. What did the judges actually cost, including cloud models?

Rules and local models incurred **no API fee**; hardware and power are excluded. Claude, Gemini and OpenAI-compatible cloud models remain **unmeasured** in this evidence. The approximately **$0.00016 per Claude decision** figure is a prompt-length/pricing estimate, not a measured provider charge, accuracy or latency result.

**Spoken:** Rules and local models have no API fee, excluding hardware and power; cloud judges remain unmeasured, and $0.00016 per Claude decision is only an estimate.

Source: [TJ-F3 cost reconciliation](NUMBERS.md#tj-f3-reconciliation--source-located-and-reconciled), J6. This answer makes no claim that a cloud provider was run during this rehearsal.

## 10. What evidence supports retrieval and warehouse performance?

Local SQLite retrieval with hash embeddings measured **40.036 ms median / 48.116 ms p95 at 5,000 documents**, and **85.979 / 106.345 ms at 10,000**, using 30 timed repetitions after warm-up. The separate synthetic million-span warehouse test took **10.67 s to export** and **0.15 s to query/report**, **10.82 s total**. These do not establish hosted Supabase, incremental-export or production performance. In the retrieval-quality table, keyword-only also exceeds the listed hybrid method; we do not claim a universal hybrid improvement.

**Spoken:** Our local synthetic tests showed about 40 milliseconds median retrieval at 5,000 documents and 10.82 seconds for the million-span warehouse run; hosted performance was not measured.

Source: [Historical retrieval and warehouse measurements](NUMBERS.md#historical-retrieval-and-warehouse-measurements--not-rerun-here), M1/M2/W1. Retrieval latency: 2026-11-30; quality and warehouse: 2026-12-02. Original measurement SHAs are unrecorded; source snapshot H identifies inspected documentation only.

## Source inspection commands

Executed from this checkout to read the sole source and identify its exact blob:

```powershell
git show 2505425a74f798deae535763c5145a5aa092e817:eval/pitch/NUMBERS.md
git rev-parse 2505425a74f798deae535763c5145a5aa092e817:eval/pitch/NUMBERS.md
```

The ledger itself lists the original measurement commands under H1/H2, J1-J6 and M1/M2/W1. They were not rerun to write these answers. OR-6's new browser timings belong in the rehearsal report and are not substituted into these historical answers.
