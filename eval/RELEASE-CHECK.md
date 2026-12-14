# Release check — one page

**Date:** 14 December 2026 (Asia/Dhaka) · **Repo:** `abdullahalyf/Cloud-Sentinel`, branch `main`
**Base commit:** `d9a6e90` (final sync of #90–#93 plus audit fixes) + the mentor-review fixes in this PR.
The full step-by-step log of earlier checks is kept in [evidence/RELEASE-LOG.md](evidence/RELEASE-LOG.md).

## Tests

| Check | Result |
|---|---|
| Python suite `python -m pytest -q` | **1788 passed, 12 skipped**, 35 deselected (e2e/chaos/live/perf markers) |
| Dashboard `npx vitest run` | **144 passed** (25 files) |
| Dashboard mock E2E `npm run e2e` | 34 passed (8 Dec run, see the log) |
| CI on `main` | tests, `--fake` smoke test, CrewAI adapter, `docker compose config`, gitleaks, folder guard — all green |

## Live check

| Item | Result |
|---|---|
| API | https://cloudsentinel-api-s080.onrender.com — runs fake mode with the rule-based judge; wake it with `/v1/health` 15 min before any demo (free tier sleeps) |
| Dashboard | https://cloudsentinel-sigma.vercel.app — loads; the 3 AM demo was filmed end to end for the final video |
| Benchmark | `python -m eval.harness --compare` matches [RESULTS.md](RESULTS.md) |

## Known limitations

1. All numbers come from a simulated fleet; no customer pilots yet.
2. A cloud LLM judge is not measured; the hosted demo uses the rule-based judge.
3. The word-overlap loop layer misses heavily reworded loops (2/20 in `eval.paraphrase_hard`).
4. Enforcement needs Docker or Kubernetes; gateway mode for hosted agents is on the roadmap.
5. The public demo has no auth or rate limiting on purpose; `CS_PUBLIC_DEMO=1` (in `render.yaml`) makes alert settings read-only from the next Render deploy.

**Verdict: GO** for the demo and submission scope above.
