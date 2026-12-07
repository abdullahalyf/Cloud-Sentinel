# Tasks: Alif (≈25% of the final-round work)

> **Live demo freeze.** Work only in Taseen's fork. Open feature PRs into `irfanulhoquetaseen/Cloud-Sentinel:final-dev`. Contributors with write access may merge there once all five required CI checks pass. Zero teammate approvals are required. Until Taseen explicitly authorizes release, never push, sync or merge into either repository's `main`, use GitHub's Sync fork action, or deploy or promote a build to production on Render or Vercel.

> **Agent brief:** You are working on CloudSentinel (repo: fork `irfanulhoquetaseen/Cloud-Sentinel`, branch base `final-dev`). Read `docs/final-round/README.md` first. You own `dashboard/web` (React 18 + Vite + TypeScript + TanStack Query + @xyflow/react + ECharts). The backend shapes come from contracts C2/C3; until Tamjid's endpoints exist, use typed mocks behind the same API client so nothing blocks you. Keep Vitest + Playwright + axe tests green. New UI must work in light and dark mode and at 1280px and 1920px widths.

Alif makes CloudSentinel **look and feel like a finished product**, and designs the visuals the judges see on stage.

## Overview

| ID | Task | Week | Size | Portal value |
|---|---|---|---|---|
| AL-1 | Figma file: design system + new screens | W1 | M | Proof: Figma link |
| AL-2 | "Similar past incidents" panel (agent detail + incident replay) | W2 | M | shows RAG to judges |
| AL-3 | Settings: judge provider, alerts (n8n/webhook), memory import | W2 | M | product completeness |
| AL-4 | Design polish pass across all screens | W3 | S | first impression |
| AL-5 | Final pitch deck visuals + demo video v2 graphics | W3 | M | stage presentation |

---

## AL-1 Figma file (W1)

- One Figma file "CloudSentinel – Final" with:
  - **Design system page:** colours (current dark + light palettes), type scale, spacing, radius, status colours for breaker states (healthy, suspicious, paused, probation, killed), components (card, badge, button, table row, toast, agent node).
  - **New screens:** Similar past incidents panel, Settings (Judge, Alerts, Memory import), updated Agent Detail, Incident Replay with "seen before" callout, an empty state and an error state for each.
  - **Pitch frames:** 3 hero frames for the deck (problem, architecture, result).
- Share as **view-only link**; Taseen adds it to the portal "Figma / Design Link" only when the file is real and complete.
- You may prototype screens with an AI builder (e.g. **Lovable** or **v0**) and then rebuild them properly in our React codebase. If you do, write in `docs/TOOLING.md` which tool, for which screen, and roughly how much changed in the port. Only tools you actually used go on the portal.

## AL-2 "Similar past incidents" panel (W2)

- On **Agent Detail** and **Incident Replay**: a card listing up to 3 matches from `GET /v1/agents/{id}/similar-incidents` (C2): pattern badge, agent, date, a one-line summary, the fix that worked, outcome badge, and a score bar. Clicking a match opens its post-mortem.
- When the verdict has `similar_incidents` (C3), show a small "Seen before: 2 similar incidents" callout next to the verdict, and a "Use this fix" button that pre-fills the memory editor with the stored fix (the user still clicks Save + Resume; never auto-apply from the UI).
- States: loading skeleton, empty ("No similar incidents yet: memory learns from every incident"), memory disabled ("Incident memory is off"), error.
- Tests: Vitest for the component states with mocked API; one Playwright flow (open beta → see similar incidents → "Use this fix" fills the editor); axe has no violations.

## AL-3 Settings page (W2)

New route `/settings` with three tabs:
1. **Judge:** shows active provider and configured ones from `GET /v1/judge/providers` (read-only, with a note that providers are set by env vars on the server).
2. **Alerts:** webhook URL, minimum severity, enabled toggle (`GET/PUT /v1/alerts/config`), "Send test alert" (`POST /v1/alerts/test`) with a success/failure toast. Never display the webhook secret.
3. **Memory:** drag-and-drop CSV/JSONL upload to `POST /v1/memory/import`, a link to download `examples/incident-history.sample.csv`, and a result table (imported / skipped / errors with line numbers).

Add the route to the sidebar and the Ctrl+K command palette. Tests as in AL-2.

## AL-4 Polish pass (W3)

- Consistent spacing, typography and status colours on every screen; tooltips for every metric explaining what it means in one sentence; numbers formatted the same everywhere ($0.0000 vs $0.00 → pick one rule).
- First-load experience for judges: if the backend is waking up (Render free tier), show "Waking up the demo server (up to ~1 min)…" instead of an error banner.
- Make sure the 3 AM demo panel's Stop → Reset flow is obvious (one "Reset demo" button that also stops a running demo).

## AL-5 Pitch deck visuals + demo video v2 graphics (W3)

- With Taseen: a 10-slide deck (problem, why now, how it works, live demo, incident memory, results, MCP, business model, roadmap, team). Use the Figma design system. Every number on a slide must come from `docs/research/*` with the date.
- Graphics for demo video v2: title card, the "Seen before" highlight, the n8n/Slack alert moment, the results card. Keep the same visual style as video v1.

## Alif's checklist
- [ ] AL-1 Figma file + view link (W1)
- [ ] AL-2 Similar incidents panel + tests (W2)
- [ ] AL-3 Settings (Judge / Alerts / Memory import) + tests (W2)
- [ ] AL-4 polish + waking-up state + reset flow (W3)
- [ ] AL-5 deck visuals + video graphics (W3)
- [ ] `npx vitest run` and Playwright green; `npm run build` passes
- [ ] Log in `docs/TOOLING.md` which AI tools you actually used (agent/IDE, Lovable/v0, Playwright MCP etc.)
