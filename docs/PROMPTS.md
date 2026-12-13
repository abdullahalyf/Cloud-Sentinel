# Prompt library (submission section 8)

Each prompt lists **purpose → where it lives → output**. Mark proprietary ones on the platform.

| # | Purpose | Where | Output |
|---|---|---|---|
| P1 | **Runtime judge**: decide PAUSE/KILL/WARN/IGNORE for a suspicious agent, suggest a memory fix, treat agent text as data | `brain/judge.py` → `SYSTEM_PROMPT` + `build_user_message()` | JSON verdict (schema `VERDICT_SCHEMA`) |
| P2 | Team coding prompts (per person, per day) | `docs/tasks/*.md` | code + tests |
| P3 | Architecture/scaffold prompt (lead architect brief) | this repo's Day-0 commit history | docs + scaffold |

The final judge prompt is `SYSTEM_PROMPT` in `brain/judge.py`; example verdicts are in `docs/research/judge-eval.md` and `brain/eval_data/`. Other prompts that shaped a major feature are listed above and in `docs/tasks/`.
