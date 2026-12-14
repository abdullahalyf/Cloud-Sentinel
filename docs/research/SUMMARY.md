# Judge and memory results in two minutes

CloudSentinel's **judge** decides whether a suspicious AI agent should be stopped. **Memory** (RAG)
shows the judge similar past incidents. All tests use **70 synthetic incidents** (made up by us, no
customer data): 34 where the agent should be stopped, 36 where it is healthy and should not be.

**In short**

- The free rule-based judge is the best one we measured. It stopped 28 of the 34 bad agents and none
  of the 36 healthy ones.
- The three small local AI models (3B and 7B) stop far too many healthy agents. Do not let them
  control real agents.
- A larger 14B local model is much better (3 healthy agents stopped), but still behind the free rules.
- Memory did not make the local model better overall.
- No paid cloud model has been measured.

## Results

| Judge | Accuracy | Recall (bad agents stopped) | False-positive rate (healthy agents stopped) | Typical answer time | API cost per decision | Source |
|---|---|---|---|---|---|---|
| Rules only (no AI model) | **0.914** | 0.824 | **0.000** | 0 ms | $0 | [results](judge-eval.md#results) |
| `qwen2.5:14b`, local | 0.886 | 0.853 | 0.083 | 1961 ms | $0 | [14B model](judge-eval.md#14b-model-2026-12-14) |
| `qwen2.5:7b`, local | 0.529 | 0.824 | 0.750 | 1131 ms | $0 | [local models](judge-eval.md#results-with-the-strict-reply-format-current-code) |
| `qwen2.5:3b`, local | 0.500 | 1.000 | 0.972 | 841 ms | $0 | [local models](judge-eval.md#results-with-the-strict-reply-format-current-code) |
| `llama3.2:3b`, local | 0.486 | 1.000 | 1.000 | 818 ms | $0 | [local models](judge-eval.md#results-with-the-strict-reply-format-current-code) |
| `qwen2.5:7b` + memory | 0.486 | 0.971 | 0.972 | 1536 to 1558 ms | $0 | [memory test](judge-eval.md#rag-ablation-tm-3-2026-12-01) |
| Gemini | not run | not run | not run | not run | not run | [free-tier limit](judge-eval.md#gemini-attempt-2026-12-14) |
| Claude, OpenAI-compatible | not run | not run | not run | not run | not run | no API key |

Answer time is the median. The local models ran on one desktop PC (RTX 4070 SUPER); another machine
will give other times. "$0" means no API fee; hardware and power are not counted.

A recall of 1.000 is not good news on its own: `llama3.2:3b` gets it by stopping every agent, healthy
or not, which is exactly what a judge that always says "stop" would score.

## What memory changed

Tested on `qwen2.5:7b` only, each incident judged without and then with similar past incidents
([details](judge-eval.md#rag-ablation-tm-3-2026-12-01), [raw output](../evidence/tm3-rag-ablation.md)):

- **Better:** it stopped more bad agents (recall 0.824 to 0.971). Where the right fix is to change
  one memory entry or block one tool, it named the right one more often (15 of 21 to 17 of 21).
- **Worse:** it stopped almost every healthy agent (false-positive rate 0.750 or 0.778 to 0.972,
  two runs). Over all 34 bad agents, fixes got worse (27 of 34 to 25 or 24).
- **Slower:** about half a second more per decision (+516 and +512 ms).

The rules-only judge does not use memory to decide, so its scores are the same with memory on.

## Cost

- Rules only and local models: no API fee.
- Cloud models: **never measured**. Our only figure is an **estimate** of about $0.00016 per decision
  for `claude-haiku-5-5`, worked out from the length of our prompts and the
  [price list](../../shared/pricing.py) ([how](judge-eval.md#cost-estimate-until-the-real-run-replaces-it)).

## Limits

- The incidents are synthetic, and many are near copies of each other. That favours memory.
- A small test set: one call per incident.
- These scores say how the judge did on our test set, not how it would do in production.

## How these numbers were produced

The scores were run again on **2026-12-08 at commit `1b410ab`** and came out the same, except the
14B row, measured on 2026-12-14. Answer times are the originally recorded ones; they differ a little
from run to run.

```bash
python -m brain.judge_eval --judge fallback                                   # rules only
python -m brain.judge_eval --judge fallback --memory loo                      # rules only, with memory
python -m brain.judge_eval --judge ollama --model qwen2.5:14b                 # needs Ollama
python -m brain.judge_eval --judge ollama --model qwen2.5:7b
python -m brain.judge_eval --judge ollama --model qwen2.5:3b
python -m brain.judge_eval --judge ollama --model llama3.2:3b
python -m brain.judge_eval --judge ollama --model qwen2.5:7b --memory loo     # memory test
python -c "print((950*0.10 + 120*0.50) / 1e6)"                                # cost estimate, USD
```

| Numbers | First recorded |
|---|---|
| Rules only | 2026-11-08 |
| Local models (3B, 7B) | 2026-11-30, commit `7c8338b` |
| 14B model | 2026-12-14, commit `4514d0b` |
| Memory test | 2026-12-01, TM-3 branch with `final-dev` at `4ba7bdf` |
| Cost estimate | 2026-11-04 |
