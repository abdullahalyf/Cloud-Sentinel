This file is the single source of truth for AL-1. Alif starts you with a short prompt; everything you need is here. Work phase by phase and keep dashboard/design/REPORT.md updated after every phase, so a reviewer can follow progress at any time.
You are working for Alif on CloudSentinel, task AL-1 only. Work carefully and slowly. Quality matters more than speed. This design will be shown to hackathon judges on a projector, so it must look like a real product made by a senior product designer, not an AI-generated dashboard.
- Repo: irfanulhoquetaseen/Cloud-Sentinel. Base branch: final-dev. Your branch: alif/al-1-design-system.
- You may create or edit files only inside dashboard/design/. Do not touch dashboard/web/, brain/, shared/, docs/ or anything else. CI's folder guard rejects other paths on alif/ branches.
- Do not open a PR, merge, push to main, use Sync fork, deploy, or change Render/Vercel.
- Never commit .env, keys or tokens. Use synthetic data only.
- Do not add dependencies to dashboard/web/package.json or requirements.txt.
- Do not implement AL-2 or AL-3 in the real app. This task is a design prototype only.
- If something needs a change outside dashboard/design/, stop and write it in the report instead of doing it.
1. Check git remote -v. origin must be irfanulhoquetaseen/Cloud-Sentinel. If it is not, stop and report.
2. git fetch origin && git checkout alif/al-1-design-system (the branch already exists and holds this brief), then git merge origin/final-dev to bring it up to date. Never force-push.
3. List installed skills: ls ~/.codex/skills ~/.agents/skills 2>/dev/null. Expected: frontend-design, unslop, no-ai-design-slop, playwright. Use every one that exists. If one is missing, note it in the report and continue.
4. Also use any connected plugins/MCP tools that help (for example Playwright MCP or a Figma connector, if present). Log in the report exactly which skills, plugins and MCP tools you really used.
Read these fully and take notes:
- AGENTS.md
- docs/final-round/README.md, docs/final-round/TASKS-ALIF.md, docs/final-round/GIT-WORKFLOW.md
- docs/DESIGN.md (the binding design contract: tokens, components, mandatory states, data formatting, anti-slop rules, review checklist)
- dashboard/web/DESIGN.proposed.md (the newer v3/v4 light redesign notes)
- dashboard/web/src/styles/tokens.css and base.css (what the app uses today)
- docs/CONTRACTS.md, especially §12 final-round contracts (C1 MemoryMatch, C2 endpoints, C3 verdict additions, C4 alert payload)
- shared/contracts.py and shared/mocks/ (real field names and realistic values)
- The existing views and components in dashboard/web/src/views/ and dashboard/web/src/components/ (AgentCard, StateBadge, Panel, StatTile, Toast, Timeline, LeftNav, TopBar)
Run the current app once to see what exists today: python -m shared.mocks.mock_api & then cd dashboard/web && npm ci && npm run dev. Screenshot Fleet, Agent Detail and Incidents in the current state into dashboard/design/shots/before/. This is the baseline you improve on.

Important conflict to resolve: docs/DESIGN.md v1 is a dark cyan theme and forbids purple gradients. The current app (v3/v4) is a light lavender theme with a violet accent and violet gradient buttons. AL-1 asks for both light and dark palettes. Decide on one coherent system:
- Keep the current light identity (so the existing app does not look foreign), make a proper matching dark mode, and remove anything that reads as AI slop (for example gradient buttons).
- Explain every decision in the report. Do not invent a third, unrelated look.
- A serious operations console. Reference level: Linear, Vercel dashboard, Datadog, Grafana, AgentOps. Calm, dense, precise.
- One action colour. Breaker-state colours are used only for state: healthy, suspicious, paused, probation, killed (the exact 5 states from DESIGN.md §2.4).
- Numbers, IDs, costs, tokens and timestamps use tabular figures and follow DESIGN.md §5 formatting ($0.0216 under $1, $12.50 at or above $1, 16.1k tokens, "4s ago", em-dash for missing).
- Realistic data only, taken from the mocks and contracts: agents alpha, beta, gamma, delta; patterns such as infinite_loop, paraphrase_loop, token_bomb, risky_tool; real-looking fixes and outcomes. No lorem ipsum, no "John Doe", no round fake numbers.
- Forbidden: purple/blue decorative gradients, glassmorphism, glow, neon, emoji as icons, stock illustrations, "Welcome to …" heroes, oversized rounded cards everywhere, random decorative icons, identical-looking card grids with no hierarchy, centered everything.
- Icons: Lucide style only, consistent size and stroke.
- Must read well at 1280px and 1920px wide (projector), with no horizontal scroll.
```
dashboard/design/
  index.html            # table of contents linking every page below, plus a light/dark toggle
  tokens.css            # all design tokens, light + dark (via [data-theme="dark"])
  base.css              # shared layout and component styles, using tokens only
  theme.js              # light/dark toggle, remembers choice
  01-foundations.html   # colour (light + dark), type scale, spacing, radii, elevation, state colours
  02-components.html    # card, badge, state badge (5 states), buttons (primary/secondary/danger),
                        # inputs, tabs, table row, toast, agent node, skeleton, empty state, error state,
                        # score bar, "Seen before" callout
  10-agent-detail.html  # updated Agent Detail with the Similar past incidents card
  11-incident-replay.html  # Incident Replay with timeline + "Seen before: 2 similar incidents" callout
                           # + "Use this fix" button that pre-fills the memory editor (never auto-applies)
  12-similar-incidents.html  # the panel itself in all states
  13-settings.html      # /settings with 3 tabs: Judge, Alerts, Memory import
  20-pitch-problem.html     # pitch frame 1: the problem (16:9, 1920x1080)
  21-pitch-architecture.html # pitch frame 2: architecture (agents → collector → brain → executor, judge, memory, dashboard, MCP)
  22-pitch-result.html      # pitch frame 3: the result (dollars saved, interventions, measured numbers)
  shots/                # screenshots (see section 5)
  REPORT.md             # see section 6
```
Screen requirements (from TASKS-ALIF.md AL-2 / AL-3, design them now):
- Similar past incidents card: up to 3 matches; each shows pattern badge, agent, date, one-line summary, the fix that worked, outcome badge, score bar. Clicking opens the post-mortem. States: loading skeleton, empty ("No similar incidents yet: memory learns from every incident"), memory disabled ("Incident memory is off"), error (endpoint, status, detail, Retry).
- Settings · Judge: active provider and configured providers (read-only), with a note that providers are set by env vars on the server.
- Settings · Alerts: webhook URL, minimum severity, enabled toggle, "Send test alert" with success and failure toasts. Never show the webhook secret.
- Settings · Memory import: drag-and-drop CSV/JSONL upload, link to the sample CSV, result table (imported / skipped / errors with line numbers).
- Every screen: light and dark, plus empty and error states. Show the states side by side or via a state switcher on the page.
- The settings route must also appear in the sidebar and the Ctrl+K command palette (show this in the design).
Keep the existing app shell (sidebar, top bar) recognisable so the design can be ported into dashboard/web later without a redesign.
1. Serve the prototype: python -m http.server 8501 -d dashboard/design
2. With Playwright (the playwright skill or MCP), screenshot every page in light and dark at 1280×800 and 1920×1080: dashboard/design/shots/round-<n>/<page>-<theme>-<width>.png
3. Look at the screenshots yourself. Review them with no-ai-design-slop and unslop, and against the 15-point checklist in docs/DESIGN.md §8.
4. Write down every problem you find, fix it, and take new screenshots.
5. Stop after the round where no real problem is left, or after round 3.
6. Run an accessibility check (axe via Playwright) on each page and fix contrast or label problems.
Keep only the final round's screenshots plus shots/before/ in the commit (delete older rounds to keep the repo small).
Write it in simple English, with these sections:
1. Summary: what was built, in 3 lines.
2. Tools used: exact skills, plugins and MCP tools really used; anything missing.
3. Design decisions: final palette (hex for light and dark), fonts, spacing and radius scale, how the dark/light conflict was resolved, and why.
4. Pages: a table: page → what it shows → screenshot paths (light + dark, 1280 + 1920).
5. Quality rounds: for each round, the problems found and how they were fixed.
6. DESIGN.md §8 checklist: each of the 15 points with pass/fail and a short note.
7. Contract mapping: which C1/C2/C3 fields each screen uses; any field the UI wants that the contract does not have (do not add it, just list it).
8. Open questions for Alif and Taseen.
9. Next step: how to port this into dashboard/web for AL-2 / AL-3.
10. Test results: output summary of python -m pytest -q.
First do section 8 (commit and push for review), then stop and wait. When Alif says the design is approved:
1. Check that the Figma MCP server is connected (tool generate_figma_design). If it is not, stop and tell Alif.
2. Serve the prototype locally and capture every page (light and dark) into one new Figma Design file named "CloudSentinel – Final", with pages: Design system, Screens, Pitch.
3. Put the Figma file URL in REPORT.md. Alif sets the view-only share link himself.
1. python -m pytest -q must pass (you changed no Python, so it should; report the result either way).
2. git status: confirm only dashboard/design/ changed.
3. git add dashboard/design && git commit -m "AL-1: design system prototype (light/dark), new screens, pitch frames"
4. git push -u origin alif/al-1-design-system
5. Do not open a PR.
6. Final message: branch name, commit hash, path to REPORT.md, list of every file you created, and how to open the prototype by hand.