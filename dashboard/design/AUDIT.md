# CloudSentinel dashboard audit

Baseline captured 8 December 2026 (Asia/Dhaka) from fork main `1b410ab` with the local synthetic API and Chromium. The review covers light and dark at 1280×800 and 1920×1080. Capture and test commands are below.

| Screen | Baseline example | Finding and impact | Planned change |
| --- | --- | --- | --- |
| Fleet | [Light, laptop](shots/al-f2/before/fleet-light-1280.png) | Heavy heading and a summary repeat the KPIs and approvals. Icon and tooltip decoration compete with breaker status. Healthy rows have the same review action as cases needing attention. | Use a smaller, shorter heading. Let breaker status lead. Keep review controls for exceptional rows and use plain KPI labels. |
| Fleet budget | [Dark, desktop](shots/al-f2/before/fleet-dark-1920.png) | Sidebar, Spend and remaining-budget card duplicate information. A sparkline makes the second presentation look like another metric. | Keep a single fleet budget panel, and show the live spend and remaining budget together. |
| Fleet idle | [Light, laptop](shots/al-f2/before/idle-fleet-light-1280.png) | Zero savings, ROI and interventions occupy a full row without explaining how to see the feature work. | Use one demo action in the idle Fleet. |
| Fleet token use | [Dark, laptop](shots/al-f2/before/fleet-dark-1280.png) | The baseline already has a zero y-axis. A red limit pill on top of the axis can obscure a nearby tick. Labels repeat the legend in several forms. | Preserve the tested zero baseline and move the limit annotation away from the ticks. Keep an explanation for the learned limit. |
| Agent Details | [Dark, laptop](shots/al-f2/before/agent-dark-1280.png) | “C2 NODE” exposes an internal contract label. The dense set of panels makes the agent and state harder to find and missing telemetry reads as a data-system message. | Put agent name and status first, simplify empty guidance and keep operational controls discoverable. |
| Approvals Inbox | [Light, laptop](shots/al-f2/before/approvals-light-1280.png) | The long heading and summary repeat the navigation and panel counts. Routine queue age and cash amounts carry help icons. | Use a compact title, show counts at their queues and keep decision details beside each request. |
| Incidents Replay | [Dark, desktop](shots/al-f2/before/incidents-dark-1920.png) | The title, incident list label and timeline summary compete. Obvious replay labels have help icons and all-caps captions. | Lead with an Incident Replay title and plain captions. Keep the loop-score and memory explanations. |
| Settings / Judge | [Light, laptop](shots/al-f2/before/settings-judge-light-1280.png) | A generic Settings subtitle and decorative tab icons signal hierarchy without adding information. Active judge is visually oversized. | Let the tabs name their jobs and show the active judge at a normal panel scale. |
| Settings / Alerts | [Dark, laptop](shots/al-f2/before/settings-alerts-dark-1280.png) | The form and secondary card both explain the same test action. | Keep one test action and a concise receiver status. |
| Settings / Memory import | [Light, laptop](shots/al-f2/before/settings-import-light-1280.png) | The drop zone and initial results state both ask for a file. Routine result categories have tooltips. | Let the upload control guide the first import. Show result labels alongside actual results. |
| Cost & ROI | [Dark, laptop](shots/al-f2/before/cost-dark-1280.png) | Long technical title, repeated total spend and heading tooltips compete with the underlying cost comparison. | Use the product name for the page. Let comparison and attribution explain the estimates. |
| Fleet Graph | [Light, desktop](shots/al-f2/before/graph-light-1920.png) | Matching call labels repeat for one agent's separate edges. Models sit near the middle when tool columns or the viewport leave spare room. Cycle status is repeated. | Use stroke weight for volume, show the exact count on pointer hover and keyboard focus, separate source and target lanes, and use available width for node columns. |
| Confirmation dialog | [Light, laptop](shots/al-f2/before/confirm-dialog-light-1280.png) | Generic title obscures whose execution will stop. | Name the affected agent in the dialog heading. Keep reason and confirmation controls. |
| Demo dialog | [Dark, laptop](shots/al-f2/before/demo-dialog-dark-1280.png) | Idle steps all show “Waiting”, and explanatory text refers to API behavior. | Keep step labels, show status when a step changes, and use user-facing completion copy. |
| Toast | [Light, desktop](shots/al-f2/before/toast-light-1920.png) | Status icon, accent border and lengthy layout duplicate the spoken message. | Give the heading priority, retain live announcement and keep the timeout/dismiss interaction. |
| Empty state | [Dark, desktop](shots/al-f2/before/empty-dark-1920.png) | A large illustration inside each inset empty card reads as a template and pushes the guidance apart. | Use inline heading and one actionable sentence. |
| Loading state | [Light, laptop](shots/al-f2/before/loading-light-1280.png) | Logos repeat between the sidebar and loading feedback. | Keep the accessible status and use a quiet placeholder for data panels. |
| Error state | [Dark, laptop](shots/al-f2/before/error-dark-1280.png) | The authentication guidance is actionable. Shared panel error detail needs a clear retry and space for long error messages. | Keep the operator remedy visible and prevent long details from expanding the panel. |
| Shared shell | [Light, laptop](shots/al-f2/before/fleet-light-1280.png) | Build/version labels, a duplicated demo description and a budget card distract from navigation. The status/date area must fit at laptop widths. | Display a single Demo mode badge in demo mode and reduce sidebar secondary content. |

## Before and after

| View | Before | After |
| --- | --- | --- |
| Fleet Overview | [Light 1280](shots/al-f2/before/fleet-light-1280.png) · [Light 1920](shots/al-f2/before/fleet-light-1920.png) · [Dark 1280](shots/al-f2/before/fleet-dark-1280.png) · [Dark 1920](shots/al-f2/before/fleet-dark-1920.png) | [Light 1280](shots/al-f2/after/fleet-light-1280.png) · [Light 1920](shots/al-f2/after/fleet-light-1920.png) · [Dark 1280](shots/al-f2/after/fleet-dark-1280.png) · [Dark 1920](shots/al-f2/after/fleet-dark-1920.png) |
| Agent Details | [Light 1280](shots/al-f2/before/agent-light-1280.png) · [Light 1920](shots/al-f2/before/agent-light-1920.png) · [Dark 1280](shots/al-f2/before/agent-dark-1280.png) · [Dark 1920](shots/al-f2/before/agent-dark-1920.png) | [Light 1280](shots/al-f2/after/agent-light-1280.png) · [Light 1920](shots/al-f2/after/agent-light-1920.png) · [Dark 1280](shots/al-f2/after/agent-dark-1280.png) · [Dark 1920](shots/al-f2/after/agent-dark-1920.png) |
| Approvals Inbox | [Light 1280](shots/al-f2/before/approvals-light-1280.png) · [Light 1920](shots/al-f2/before/approvals-light-1920.png) · [Dark 1280](shots/al-f2/before/approvals-dark-1280.png) · [Dark 1920](shots/al-f2/before/approvals-dark-1920.png) | [Light 1280](shots/al-f2/after/approvals-light-1280.png) · [Light 1920](shots/al-f2/after/approvals-light-1920.png) · [Dark 1280](shots/al-f2/after/approvals-dark-1280.png) · [Dark 1920](shots/al-f2/after/approvals-dark-1920.png) |
| Incidents Replay | [Light 1280](shots/al-f2/before/incidents-light-1280.png) · [Light 1920](shots/al-f2/before/incidents-light-1920.png) · [Dark 1280](shots/al-f2/before/incidents-dark-1280.png) · [Dark 1920](shots/al-f2/before/incidents-dark-1920.png) | [Light 1280](shots/al-f2/after/incidents-light-1280.png) · [Light 1920](shots/al-f2/after/incidents-light-1920.png) · [Dark 1280](shots/al-f2/after/incidents-dark-1280.png) · [Dark 1920](shots/al-f2/after/incidents-dark-1920.png) |
| Cost & ROI / Overview | [Light 1280](shots/al-f2/before/cost-light-1280.png) · [Light 1920](shots/al-f2/before/cost-light-1920.png) · [Dark 1280](shots/al-f2/before/cost-dark-1280.png) · [Dark 1920](shots/al-f2/before/cost-dark-1920.png) | [Light 1280](shots/al-f2/after/cost-light-1280.png) · [Light 1920](shots/al-f2/after/cost-light-1920.png) · [Dark 1280](shots/al-f2/after/cost-dark-1280.png) · [Dark 1920](shots/al-f2/after/cost-dark-1920.png) |
| Cost & ROI / By agent | [Light 1280](shots/al-f2/before/cost-by-agent-light-1280.png) · [Light 1920](shots/al-f2/before/cost-by-agent-light-1920.png) · [Dark 1280](shots/al-f2/before/cost-by-agent-dark-1280.png) · [Dark 1920](shots/al-f2/before/cost-by-agent-dark-1920.png) | [Light 1280](shots/al-f2/after/cost-by-agent-light-1280.png) · [Light 1920](shots/al-f2/after/cost-by-agent-light-1920.png) · [Dark 1280](shots/al-f2/after/cost-by-agent-dark-1280.png) · [Dark 1920](shots/al-f2/after/cost-by-agent-dark-1920.png) |
| Cost & ROI / Attribution | [Light 1280](shots/al-f2/before/cost-methodology-light-1280.png) · [Light 1920](shots/al-f2/before/cost-methodology-light-1920.png) · [Dark 1280](shots/al-f2/before/cost-methodology-dark-1280.png) · [Dark 1920](shots/al-f2/before/cost-methodology-dark-1920.png) | [Light 1280](shots/al-f2/after/cost-methodology-light-1280.png) · [Light 1920](shots/al-f2/after/cost-methodology-light-1920.png) · [Dark 1280](shots/al-f2/after/cost-methodology-dark-1280.png) · [Dark 1920](shots/al-f2/after/cost-methodology-dark-1920.png) |
| Fleet Graph | [Light 1280](shots/al-f2/before/graph-light-1280.png) · [Light 1920](shots/al-f2/before/graph-light-1920.png) · [Dark 1280](shots/al-f2/before/graph-dark-1280.png) · [Dark 1920](shots/al-f2/before/graph-dark-1920.png) | [Light 1280](shots/al-f2/after/graph-light-1280.png) · [Light 1920](shots/al-f2/after/graph-light-1920.png) · [Dark 1280](shots/al-f2/after/graph-dark-1280.png) · [Dark 1920](shots/al-f2/after/graph-dark-1920.png) |
| Settings / Judge | [Light 1280](shots/al-f2/before/settings-judge-light-1280.png) · [Light 1920](shots/al-f2/before/settings-judge-light-1920.png) · [Dark 1280](shots/al-f2/before/settings-judge-dark-1280.png) · [Dark 1920](shots/al-f2/before/settings-judge-dark-1920.png) | [Light 1280](shots/al-f2/after/settings-judge-light-1280.png) · [Light 1920](shots/al-f2/after/settings-judge-light-1920.png) · [Dark 1280](shots/al-f2/after/settings-judge-dark-1280.png) · [Dark 1920](shots/al-f2/after/settings-judge-dark-1920.png) |
| Settings / Alerts | [Light 1280](shots/al-f2/before/settings-alerts-light-1280.png) · [Light 1920](shots/al-f2/before/settings-alerts-light-1920.png) · [Dark 1280](shots/al-f2/before/settings-alerts-dark-1280.png) · [Dark 1920](shots/al-f2/before/settings-alerts-dark-1920.png) | [Light 1280](shots/al-f2/after/settings-alerts-light-1280.png) · [Light 1920](shots/al-f2/after/settings-alerts-light-1920.png) · [Dark 1280](shots/al-f2/after/settings-alerts-dark-1280.png) · [Dark 1920](shots/al-f2/after/settings-alerts-dark-1920.png) |
| Settings / Memory import | [Light 1280](shots/al-f2/before/settings-import-light-1280.png) · [Light 1920](shots/al-f2/before/settings-import-light-1920.png) · [Dark 1280](shots/al-f2/before/settings-import-dark-1280.png) · [Dark 1920](shots/al-f2/before/settings-import-dark-1920.png) | [Light 1280](shots/al-f2/after/settings-import-light-1280.png) · [Light 1920](shots/al-f2/after/settings-import-light-1920.png) · [Dark 1280](shots/al-f2/after/settings-import-dark-1280.png) · [Dark 1920](shots/al-f2/after/settings-import-dark-1920.png) |
| Terminate confirmation | [Light 1280](shots/al-f2/before/confirm-dialog-light-1280.png) · [Light 1920](shots/al-f2/before/confirm-dialog-light-1920.png) · [Dark 1280](shots/al-f2/before/confirm-dialog-dark-1280.png) · [Dark 1920](shots/al-f2/before/confirm-dialog-dark-1920.png) | [Light 1280](shots/al-f2/after/confirm-dialog-light-1280.png) · [Light 1920](shots/al-f2/after/confirm-dialog-light-1920.png) · [Dark 1280](shots/al-f2/after/confirm-dialog-dark-1280.png) · [Dark 1920](shots/al-f2/after/confirm-dialog-dark-1920.png) |
| Demo controls | [Light 1280](shots/al-f2/before/demo-dialog-light-1280.png) · [Light 1920](shots/al-f2/before/demo-dialog-light-1920.png) · [Dark 1280](shots/al-f2/before/demo-dialog-dark-1280.png) · [Dark 1920](shots/al-f2/before/demo-dialog-dark-1920.png) | [Light 1280](shots/al-f2/after/demo-dialog-light-1280.png) · [Light 1920](shots/al-f2/after/demo-dialog-light-1920.png) · [Dark 1280](shots/al-f2/after/demo-dialog-dark-1280.png) · [Dark 1920](shots/al-f2/after/demo-dialog-dark-1920.png) |
| Alert test toast | [Light 1280](shots/al-f2/before/toast-light-1280.png) · [Light 1920](shots/al-f2/before/toast-light-1920.png) · [Dark 1280](shots/al-f2/before/toast-dark-1280.png) · [Dark 1920](shots/al-f2/before/toast-dark-1920.png) | [Light 1280](shots/al-f2/after/toast-light-1280.png) · [Light 1920](shots/al-f2/after/toast-light-1920.png) · [Dark 1280](shots/al-f2/after/toast-dark-1280.png) · [Dark 1920](shots/al-f2/after/toast-dark-1920.png) |
| Empty approvals | [Light 1280](shots/al-f2/before/empty-light-1280.png) · [Light 1920](shots/al-f2/before/empty-light-1920.png) · [Dark 1280](shots/al-f2/before/empty-dark-1280.png) · [Dark 1920](shots/al-f2/before/empty-dark-1920.png) | [Light 1280](shots/al-f2/after/empty-light-1280.png) · [Light 1920](shots/al-f2/after/empty-light-1920.png) · [Dark 1280](shots/al-f2/after/empty-dark-1280.png) · [Dark 1920](shots/al-f2/after/empty-dark-1920.png) |
| Connecting state | [Light 1280](shots/al-f2/before/loading-light-1280.png) · [Light 1920](shots/al-f2/before/loading-light-1920.png) · [Dark 1280](shots/al-f2/before/loading-dark-1280.png) · [Dark 1920](shots/al-f2/before/loading-dark-1920.png) | [Light 1280](shots/al-f2/after/loading-light-1280.png) · [Light 1920](shots/al-f2/after/loading-light-1920.png) · [Dark 1280](shots/al-f2/after/loading-dark-1280.png) · [Dark 1920](shots/al-f2/after/loading-dark-1920.png) |
| Authentication error | [Light 1280](shots/al-f2/before/error-light-1280.png) · [Light 1920](shots/al-f2/before/error-light-1920.png) · [Dark 1280](shots/al-f2/before/error-dark-1280.png) · [Dark 1920](shots/al-f2/before/error-dark-1920.png) | [Light 1280](shots/al-f2/after/error-light-1280.png) · [Light 1920](shots/al-f2/after/error-light-1920.png) · [Dark 1280](shots/al-f2/after/error-dark-1280.png) · [Dark 1920](shots/al-f2/after/error-dark-1920.png) |
| Fleet before the demo | [Light 1280](shots/al-f2/before/idle-fleet-light-1280.png) · [Light 1920](shots/al-f2/before/idle-fleet-light-1920.png) · [Dark 1280](shots/al-f2/before/idle-fleet-dark-1280.png) · [Dark 1920](shots/al-f2/before/idle-fleet-dark-1920.png) | [Light 1280](shots/al-f2/after/idle-fleet-light-1280.png) · [Light 1920](shots/al-f2/after/idle-fleet-light-1920.png) · [Dark 1280](shots/al-f2/after/idle-fleet-dark-1280.png) · [Dark 1920](shots/al-f2/after/idle-fleet-dark-1920.png) |


## Reproduce

From the repository root, start the local mock:

```sh
python -m uvicorn shared.mocks.mock_api:app --host 127.0.0.1 --port 8010
```

In `dashboard/web`, install the locked dependencies and start Vite:

```sh
npm ci
CS_API_URL=http://127.0.0.1:8010 npm run dev -- --host 127.0.0.1
```

In another shell, use the same directory and a Chromium browser:

```sh
PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium node audit-capture.mjs after
PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium npm run e2e
npx vitest run
npx tsc --noEmit
npm run build
```

The audit runner also accepts `before` and a different `PLAYWRIGHT_BASE_URL`, so the same runner can point to an unchanged worktree at `1b410ab`. The comparison uses synthetic state and live mock polling, so sample values and timestamps can differ between runs. The error and alert test screenshots use local browser fixtures.

For the previous round's optional real-backend exports, the historical images remain in [the original evidence directory](shots/real-backend/). The exact 30-image refresh was not run because its original runner is absent from this checkout. The new screenshots show the shared top bar at laptop width with the old contract label removed.

## Manual checks

- Open Fleet with the mock API. Check that the budget appears in one Fleet panel, the agent table still opens by keyboard, and reviews appear for agents needing attention.
- Switch to a demo fixture with an empty ROI result. Open the demo from Fleet and check that the idle layout shows one demo action.
- Open Fleet Graph. Hover a connection, then focus it with the keyboard. Compare line weights and verify that a count appears only for the active connection. Resize and check that the nodes stay inside the graph.
- In Agent Details, check the status, trace panels, termination dialog and working memory panel. An enabled empty match list refreshes in place. That verifies the dashboard portion of TJ-F4. API retrieval relevance and parity with Replay are separate from this check.
- Open every Settings tab and test the empty and authentication states. Alert outcomes are exercised with a local fixture.

## Evidence and verification

8 December 2026 (Asia/Dhaka). Baseline `1b410ab`, dashboard changes through `e359d07`, stable Playwright fixture and capture runner at `db4c3fe`.

| Check | Command and result |
| --- | --- |
| Screenshot audit | `PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium node audit-capture.mjs before` against the baseline worktree and `node audit-capture.mjs after` against the updated worktree, with the same Chromium executable. The Fleet subset was refreshed again after the review-control fix. Verified 72 before and 72 after screenshots. [Before axe results](shots/al-f2/before/results.json) · [After axe results](shots/al-f2/after/results.json) |
| Accessibility | The after capture reports zero WCAG 2 A/AA and WCAG 2.1 A/AA axe violations across all 72 captured cases. |
| Unit, types and build | `npx vitest run` passed 140 tests at `5ec726c`. After the review-control change, the 10 Fleet Vitest cases, `npx tsc --noEmit` and `npm run build` passed at `e359d07`. |
| Local Python | `source .venv/bin/activate && python -m pytest -q` at `5ec726c` ran 1771 passing tests, 10 skipped and 35 deselected. The Docker pause test failed because this cloud runner lacks `cgroup.freeze`. The scale benchmark exceeded the published latency tolerance under concurrent load. |
| Walkthrough | [Screen recording](shots/al-f2/dashboard-walkthrough.mp4) shows the AL-F1 waking screen, Fleet, graph, Agent Details, Approvals, Replay, Cost, and the Settings tabs. Verified with `ffprobe -v error -show_entries format=duration:stream=codec_name,width,height dashboard/design/shots/al-f2/dashboard-walkthrough.mp4` and decoded through FFmpeg. |

Related work: [AL-F1 PR and DQA-13 evidence](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/pull/81).
