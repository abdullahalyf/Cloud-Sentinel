# CloudSentinel AL-1 design report

## 1. Summary

- Built a standalone, two-theme design system with a recognizable control-tower shell.
- Prototyped incident memory, agent detail, replay, and all three Settings tabs with synthetic data.
- Created three 16:9 pitch frames and revised their hierarchy and the wide dashboard layouts in Round 4.

## 2. Tools used

- Codex Cloud shell and Git for branch setup, builds, and tests. The Cloud Environment `environment_status` MCP tool verified the preview port.
- Playwright from the checkout, system Chromium in headless mode, and `@axe-core/playwright` for rendering, interactions, and accessibility.
- Python's HTTP server for the prototype, Pillow for screenshot contact sheets, npm for the existing web checkout, and Prettier 3.6.2 for the standalone source.
- The requested `frontend-design`, `unslop`, `no-ai-design-slop`, and `playwright` skills were absent from the installed skill directories. Tool discovery found no Playwright MCP. The visual review used the repository checklist and the brief's anti-slop rules.

The branch started from `origin/final-dev` at `a44dc49`. The supplied brief was pushed verbatim in `31810a0`. For the baseline, the existing mock API ran through Uvicorn on port 8010 because Cloud reserves 8000. Vite used its existing `CS_API_URL` override. [Brief](BRIEF.md) · [Mock API](../../shared/mocks/mock_api.py) · [Vite configuration](../web/vite.config.ts)

## 3. Design decisions from the earlier review

The historical palette below records the earlier review. The current design uses [Geist, neutral tokens, and breaker colors](../DESIGN.md).

The light palette starts with the current lavender canvas and sidebar. The dark palette uses the same lavender cast in its surfaces. Flat violet controls and focus rings carry the interaction color in both themes. Solid panels, hairlines, and a small neutral shadow replace the current gradient and the earlier glass treatment. Navigation uses a rail and visible selection line, keeping violet for actions and focus. Breaker states retain the same hue family in both themes. Destructive controls use a separate danger role. [Binding design contract](../../docs/DESIGN.md) · [Light redesign](../web/DESIGN.proposed.md) · [Prototype tokens](tokens.css)

| Role | Light | Dark |
| --- | --- | --- |
| Canvas | `#F4F5FF` | `#161421` |
| Sidebar | `#FBFBFF` | `#191725` |
| Surface | `#FFFFFF` | `#1E1B2A` |
| Raised | `#EEEFFB` | `#29253A` |
| Primary text | `#191222` | `#F4F1FF` |
| Secondary text | `#4A4558` | `#D2CDE2` |
| Muted text | `#5F5A6E` | `#AFA8C2` |
| Hairline | `#DCDBE8` | `#3C3650` |
| Control outline | `#817994` | `#8C82A3` |
| Action and focus | `#6340CF` | `#BCAAFF` |
| Action hover | `#5130B5` | `#D3C7FF` |
| Action text | `#FFFFFF` | `#23173D` |
| Healthy text / fill | `#065F46` / `#E7F5EE` | `#83DFB6` / `#18392F` |
| Suspicious text / fill | `#92400E` / `#FCF0DF` | `#FFC587` / `#462F1D` |
| Paused text / fill | `#4338CA` / `#EDEAFB` | `#BAB5FF` / `#312951` |
| Probation text / fill | `#155E75` / `#E5F4F8` | `#91DCEA` / `#193B47` |
| Killed text / fill | `#9F1239` / `#FAEAF0` | `#FFAABC` / `#472437` |

Urbanist carries interface copy and headings. JetBrains Mono carries IDs, elapsed times, scores, costs, and telemetry with tabular figures. Both fonts are stored locally. The interface uses 12/14/16/20/28 px type anchors with larger type on the projector. Spacing uses 4/8/12/16/24/32/48 px, with 4 px controls and 8 px panels. Primary text on the panel surface measures 18.25:1 in light and 15.15:1 in dark. The lowest breaker badge text contrast is 6.30:1 in light and 7.11:1 in dark. [Typography and palette examples](01-foundations.html)

Round 4 uses a labeled flow diagram to separate telemetry, control, and the brain’s supporting connections. The problem frame gives the retry count and API failure a clear focal point. The result frame distinguishes the synthetic savings and its attribution from the measured timing benchmarks. The 1920px dashboard uses the wide canvas for memory comparison, containment evidence, and settings guidance. The established palette and interaction flows carry through.

## 4. Pages

Historical baseline at 1920 × 1080. The Fleet savings figure was masked in its summary and savings KPI. [Fleet](shots/before/fleet.png) · [Agent Detail](shots/before/agent-detail.png) · [Incidents](shots/before/incidents.png)

The final screenshots use 1280 × 800 and 1920 × 1080. The pitch artwork maintains 16:9 within either viewport. The Alerts and Memory import captures open their corresponding tabs directly. The final polish recaptured all 48 prototype views in place. The directory names identify the original rounds.

| Page | What it shows | Final captures |
| --- | --- | --- |
| [Design prototype](index.html) | Table of contents and persistent theme control. | [Light 1280](shots/round-3/index-light-1280.png) · [Light 1920](shots/round-3/index-light-1920.png) · [Dark 1280](shots/round-3/index-dark-1280.png) · [Dark 1920](shots/round-3/index-dark-1920.png) |
| [Foundations](01-foundations.html) | Side-by-side palettes, five breaker states, type, spacing, radius, and elevation. | [Light 1280](shots/round-3/01-foundations-light-1280.png) · [Light 1920](shots/round-3/01-foundations-light-1920.png) · [Dark 1280](shots/round-3/01-foundations-dark-1280.png) · [Dark 1920](shots/round-3/01-foundations-dark-1920.png) |
| [Components](02-components.html) | Panels, buttons, badges, tabs, input, table, agent node, toast, score, and feedback states. | [Light 1280](shots/round-3/02-components-light-1280.png) · [Light 1920](shots/round-3/02-components-light-1920.png) · [Dark 1280](shots/round-3/02-components-dark-1280.png) · [Dark 1920](shots/round-3/02-components-dark-1920.png) |
| [Agent detail](10-agent-detail.html) | Beta’s verdict, telemetry, incident matches, and side-by-side memory comparison at 1920px. | [Light 1280](shots/round-3/10-agent-detail-light-1280.png) · [Light 1920](shots/round-4/10-agent-detail-light-1920.png) · [Dark 1280](shots/round-3/10-agent-detail-dark-1280.png) · [Dark 1920](shots/round-4/10-agent-detail-dark-1920.png) |
| [Incident replay](11-incident-replay.html) | Scrubbable timeline, prior incidents, a local memory draft, and a wide containment summary. | [Light 1280](shots/round-3/11-incident-replay-light-1280.png) · [Light 1920](shots/round-4/11-incident-replay-light-1920.png) · [Dark 1280](shots/round-3/11-incident-replay-dark-1280.png) · [Dark 1920](shots/round-4/11-incident-replay-dark-1920.png) |
| [Similar incidents](12-similar-incidents.html) | Ranked matches and loading, empty, disabled, and error states. | [Light 1280](shots/round-3/12-similar-incidents-light-1280.png) · [Light 1920](shots/round-3/12-similar-incidents-light-1920.png) · [Dark 1280](shots/round-3/12-similar-incidents-dark-1280.png) · [Dark 1920](shots/round-3/12-similar-incidents-dark-1920.png) |
| [Settings / Judge](13-settings.html) | Read-only provider summary, model availability, and server-side routing guidance. | [Light 1280](shots/round-3/13-settings-light-1280.png) · [Light 1920](shots/round-4/13-settings-light-1920.png) · [Dark 1280](shots/round-3/13-settings-dark-1280.png) · [Dark 1920](shots/round-4/13-settings-dark-1920.png) |
| [Settings / Alerts](13-settings.html?tab=alerts) | Delivery form, host-only receiver display, test response, and receiver checklist. | [Light 1280](shots/round-3/settings-alerts-light-1280.png) · [Light 1920](shots/round-4/settings-alerts-light-1920.png) · [Dark 1280](shots/round-3/settings-alerts-dark-1280.png) · [Dark 1920](shots/round-4/settings-alerts-dark-1920.png) |
| [Settings / Memory import](13-settings.html?tab=import) | Drop area, sample CSV, import results, and guidance on duplicates and line errors. | [Light 1280](shots/round-3/settings-memory-import-light-1280.png) · [Light 1920](shots/round-4/settings-memory-import-light-1920.png) · [Dark 1280](shots/round-3/settings-memory-import-dark-1280.png) · [Dark 1920](shots/round-4/settings-memory-import-dark-1920.png) |
| [Pitch / The problem](20-pitch-problem.html) | The ShopBD order lookup loop and the upstream API failure. | [Light 1280](shots/round-4/20-pitch-problem-light-1280.png) · [Light 1920](shots/round-4/20-pitch-problem-light-1920.png) · [Dark 1280](shots/round-4/20-pitch-problem-dark-1280.png) · [Dark 1920](shots/round-4/20-pitch-problem-dark-1920.png) |
| [Pitch / Architecture](21-pitch-architecture.html) | Directional telemetry, brain integrations, control API, and the executor’s return path to agents. | [Light 1280](shots/round-4/21-pitch-architecture-light-1280.png) · [Light 1920](shots/round-4/21-pitch-architecture-light-1920.png) · [Dark 1280](shots/round-4/21-pitch-architecture-dark-1280.png) · [Dark 1920](shots/round-4/21-pitch-architecture-dark-1920.png) |
| [Pitch / The result](22-pitch-result.html) | Measured ShopBD savings beside the timing and scale benchmarks. | [Light 1280](shots/round-4/22-pitch-result-light-1280.png) · [Light 1920](shots/round-4/22-pitch-result-light-1920.png) · [Dark 1280](shots/round-4/22-pitch-result-dark-1280.png) · [Dark 1920](shots/round-4/22-pitch-result-dark-1920.png) |

## 5. Quality rounds

| Round | Findings and changes |
| --- | --- |
| 1 | Screenshot review found small projector type, a scrubber without event labels, and generic loading placeholders. Axe flagged four visible-name mismatches, invalid description lists, and a skipped heading level in replay states. |
| 2 | Enlarged projector text and metric sizes, added event markers and panel-specific skeletons, corrected description lists and headings, and fixed the theme and incident-match names. Axe still flagged the command palette trigger and agent-node names. The final match and last import result fell below the fold at 1280 × 800. |
| 3 | Removed the remaining accessible-name overrides so the shortcut and agent controls use their visible text. Compacted the two laptop layouts. The last match ends at 760 px and the last import result at 753 px. Reviewed all four viewport/theme sets and retained only this round and the baseline. |
| 4 | Replaced the architecture cards with a routed system diagram. Gave the retry count and savings total stronger hierarchy. Added the wide memory comparison, containment summary, and Settings guidance. The first wide Agent Detail capture cropped the memory panel. Tightening the metrics strip and match rows brought the complete panel into the 1920 × 1080 frame. Shortened one incident memory label after checking diagram text bounds. Reviewed both themes and retained the pixel-identical captures for unaffected views. |

## 6. DESIGN.md §8 checklist

| Check | Result | Note |
| --- | --- | --- |
| 1. Resolution | Pass | All ten pages had zero horizontal overflow at 1280, 1440, and 1920 px. |
| 2. Three-meter projector legibility | Fail | The 1920 × 1080 captures were reviewed on screen. Physical projector distance remains to be checked. |
| 3. Tokens | Pass | Colors come from `tokens.css`. Shared component spacing, controls, borders, and text sizes use tokens. |
| 4. Anti-slop | Pass | Prototype surfaces are solid with flat actions, hairlines, and functional icons. |
| 5. Icons | Pass | Lucide glyphs from the existing package. UI icons use 16 or 20 px with 1.5 stroke. Pitch and empty-state icons scale to their roles. |
| 6. Numeric type | Pass | Telemetry, numeric IDs, scores, times, and costs use tabular JetBrains Mono. |
| 7. Currency | Pass | The type sample illustrates currency formatting. Pitch results retain the precision reported by the benchmark. |
| 8. Ground truth | Fail | The strict production rule requires live API data. The brief calls for mock-backed fixtures, and the prototype labels them as such. Measured pitch figures have a separate source. |
| 9. Spacing | Pass | Component gaps and padding follow the seven-step scale. |
| 10. Accent | Pass with brief override | Flat violet is the action and focus color. Cyan is reserved for the probation state. |
| 11. Loading | Pass | Layout-specific skeletons were reviewed for matches, replay, providers, alert controls, and import. Data fetching is simulated. |
| 12. Empty | Pass | Empty states explain what will appear and when. The matches panel also has a separate disabled state. |
| 13. Error | Pass | Error previews show the endpoint, HTTP status, detail, and Retry. Retry restages the local preview. |
| 14. Keyboard | Pass with brief override | Native controls have visible names or explicit labels. Tabs, dialog dismissal, the replay slider, and command search work by keyboard, with a 2 px violet focus ring. |
| 15. Projector capture in PR | Fail | Projector captures are in the branch. The brief excludes a pull request. |

## 7. Contract mapping

| Screen | Fields and behavior |
| --- | --- |
| Agent Detail | `AgentView.state`, `agent_id`, `spend_usd`, `budget_usd`, `usd_per_min`, `tokens_per_min`, `baseline.tokens_per_min.median` and loop score. The wide evidence panel also shows the mock node operation `lookup_order`. `VerdictRow.action`, `confidence`, `pattern`, `reason` and C3 `provider`. `MemoryRow.content` and `version`. |
| Similar incidents | C1 `MemoryDoc` agent, pattern, date, text, fix, and outcome. C2 `SimilarView.enabled`, `items`, `k`, `items[].score`, `doc_id`, and `postmortem_url`. Shows the best three and enables a post-mortem only where the URL exists. |
| Incident replay | Post-mortem timeline event kind, time, title, detail, and ref. C3 `provider` and `similar_incidents[].{doc_id,score,fix}` drive the verdict context and count. Two mock matches illustrate the requested replay case. The second is illustrative. The draft edits a known synthetic memory key locally. The wide containment panel derives its 30 s from the sample replay timestamps. |
| Settings / Judge | C2 `active` and `providers[].{name,configured,model,active}`. Provider status and model text are read-only. |
| Settings / Alerts | C2 `enabled`, `min_severity`, `webhook_host`, and `secret_set`. PUT accepts `webhook_url` as a replacement. Test feedback uses `ok`, `status`, and `error`. C4 defines the synthetic delivery event. The view displays only a host and signing status. |
| Settings / Memory import | `POST /v1/memory/import` is separate from C2. The file contains `agent_id`, `pattern`, `symptoms`, `root_cause`, `fix`, `outcome`, and `created_at`. Results show `imported`, `skipped`, and `errors[].{line,message}`. The example table is illustrative. Local import tests also use the real sample CSV. |
| Pitch | Problem evidence uses the beta mock verdict and alert. Architecture follows the telemetry and control path. Result uses mock ROI `saved_usd`, `interventions`, and `saved_by_action`. The 6.0 s, 20/20 runs, and 129 ms p95 values are separately sourced benchmarks. |

C3 provides a prose `fix`. A safe production prefill needs a structured key/value patch or a trusted existing heal proposal. C1 `text` contains the incident summary content but has no separate one-line summary field. The UI can shorten it for scanning. C2 intentionally returns only the configured webhook host. A blank replacement input preserves the current receiver. A match may have a null `postmortem_url`. Those rows remain useful as evidence and have no fabricated destination. [Contracts §§6, 8, 12](../../docs/CONTRACTS.md) · [Contract fields](../../shared/contracts.py) · [Sample history](../../telemetry/memory/examples/incident-history.sample.csv) · [Pitch numbers](../../docs/research/pitch-numbers.md)

## 8. Open questions for Alif and Taseen

- Alif, should AL-2 prefill only structured memory patches from approved heal proposals when the prior incident contains a prose fix?
- Taseen, should Settings explain how to persist the runtime alert configuration on the server after a successful save?
- Can the team check the pitch frames and the agent match table at the actual projector distance before the Figma handoff?

## 9. Next step

After design approval, the Figma handoff is the next review step. For AL-2, port the match card and replay callout through the existing React API client, resolve structured patch mapping, and keep the agent memory write and resume as separate actions. For AL-3, add `/settings` to the router, sidebar, and command palette, connect the three tabs to their endpoints, and carry over the state and keyboard checks. [Alif’s final-round tasks](../../docs/final-round/TASKS-ALIF.md)

## 10. Test results

- `python -m pytest -q` in the Round 4 validation returned **1 failed, 1,759 passed, 11 skipped, 35 deselected** in 112.31 s. It ran in a temporary copy of the base design commit because a tuning test regenerates tracked `brain/tuning.json`. The only failure was `infra/tests/test_docker_exec.py::test_pause_resume_kill_restart`. Direct `docker pause` reproduced the missing `cgroup.freeze` error on the managed daemon.
- Round 4 Playwright passed the keyboard, replay draft, alert toast, theme persistence, and CSV/JSONL import flows in both themes. Axe reported zero violations across 102 scans, including wide screens, alternate states, dialogs, and toasts. The four architecture captures also passed a targeted label-fit and axe recheck after the label change. The 26 unaffected screenshots matched their originals pixel for pixel. No page overflowed horizontally at 1280, 1440, or 1920 px.
- The existing web Vitest suite passed all 116 tests across 21 files in Round 3.
- The Git scope check found changes only in `dashboard/design/`.

From the repository root, start the prototype with `python -m http.server 8501 -d dashboard/design`. Open `http://localhost:8501/` on the machine running that command. Use **Dark theme** to switch palettes and **Preview state** to review the screen variants. On Incident replay, **Use this fix** fills a draft for review. Use **Ctrl+K** and search for **Settings** to check the command palette.

## Implementation

AL-2 and AL-3 are implemented in `dashboard/web/` on `alif/al-2-al-3-ui`, based on `origin/final-dev` at `ee1d0f1`. The approved prototype and its captures are pinned to the design commit so this branch can carry the implementation report without duplicating the design assets. [Approved design](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/tree/9faa9b3afb060aa60dc2d71c323f8d88473dee17/dashboard/design)

- **AL-2.** Agent Detail and Replay show up to three ranked matches with loading, empty, disabled, and retryable error states. A match with a post-mortem URL opens its archived report. Replay uses the recorded alert ID and the verdict at the selected time. **Use this fix** prefills a single-key edit in the existing working memory editor and focuses it. An operator still controls Save and Resume. C3 prose that cannot be mapped to a single-key edit remains available for manual review. Wide layouts show the memory comparison on Agent Detail and containment details when Replay has a recorded breaker action.
- **AL-3.** Settings is available from the sidebar and Ctrl+K. Judge shows read-only provider data. Alerts shows the stored host and signing status, saves receiver and severity changes, and displays the result of a signed test event. Memory import accepts CSV and JSONL, supports drag-and-drop, and shows counts and line-numbered errors. The sample CSV is available in the UI.
- **Design.** The implementation uses the approved light and dark color values, flat action controls, five breaker state colors, Urbanist, and tabular JetBrains Mono. The theme setting persists across pages and reloads. The existing dashboard shell, operational controls, and Replay timeline remain available.
- **API.** The selected base already implements the required production routes. The Python mock omits the memory import endpoint. The preview enables a typed fallback in the API client only after an import returns 404 and health reports mock mode. The fallback validates files locally, reports duplicates and errors, and identifies its results as a preview.

### Implementation verification

- `npm run build` passed. Vitest passed all 130 tests across 23 files.
- Playwright passed all 17 tests, including the AL-2 and AL-3 flows. Axe checked the routes, both themes, the post-mortem, and the draft and Settings interactions. Separate Chromium checks at 1280 and 1920 exercised the actual mock import fallback with the 20-row sample and found all 20 duplicates on retry.
- `python -m pytest -q` ran in a temporary copy with the web changes and returned **1 failed, 1,761 passed, 11 skipped, 35 deselected**. The dashboard build test passed. The single failure, `infra/tests/test_docker_exec.py::test_pause_resume_kill_restart`, reproduces with a direct Docker pause because the managed daemon lacks `cgroup.freeze`.

### Preview and manual checks

The Cloud preview runs Vite on port 8501. The mock API runs through Uvicorn on 8010 because Cloud reserves 8000. In a local checkout, the mock can use its standard port.

```bash
# From the repository root, terminal 1
python -m shared.mocks.mock_api

# From the repository root, terminal 2
cd dashboard/web
CS_API_URL=http://127.0.0.1:8000 VITE_MOCK_MEMORY_IMPORT=1 npm run dev -- --host 0.0.0.0 --port 8501
```

Open `/agents/beta` to inspect a match and use the fix to fill the editor. Open `/incidents` and pick the beta incident with a recorded alert to check its matches. The mock regenerates verdict timestamps on poll, so the Playwright replay test uses stable, synthetic timestamps for the alert and verdict. Press Ctrl+K, open Settings, switch tabs, and import the sample CSV. Use **Dark theme** to verify the other palette.

## 11. Real-backend rehearsal · 2026-12-04

Tested the fork's AL-4 integration tree at `840c646` using the real FastAPI brain, simulated ShopBD agents, throwaway SQLite, hash embeddings, and the repository's dashboard. Playwright used local Chromium with no C2 route interception. The fallback session exercised the default stack. A second session used the real OpenAI-compatible adapter against a deterministic **local judge fixture** so C3 retrieval and the verdict could be checked without a hosted model. A third fresh store contained imported synthetic incidents with unambiguous one-key fixes.

| Scenario | Result | Screenshot prefix |
| --- | --- | --- |
| Agent Detail with fallback | The real Beta search endpoint returned ranked history. The number of matches varied as live evidence aged. Fallback verdicts omit C3 matches by design. | `agent-detail` |
| C3 verdict with seeded demo history | The local fixture session rendered “Seen before” from the real verdict and ranked the API matches. The bundled prose fixes stayed informational. | `seen-before` |
| C3 verdict with a specific memory assignment | An imported fix produced “Use this fix.” Playwright verified the editor text and the unchanged persisted memory version, then clicked Save and verified the new server version and value. | `structured-fix`, `memory-draft`, `memory-saved` |
| Incident Replay | The recorded incident loaded ranked matches through C2 and its current post-mortem returned HTTP 200. | `incident-replay` |
| Linked post-mortem | A prior recorded match opened its real post-mortem in the dialog. Escape closed the dialog in both themes and sizes. | `linked-postmortem` |
| Judge | The real endpoint showed Fallback as active and listed the provider configuration states. | `settings-judge` |
| Alert delivery | Saved a loopback receiver via Settings. The receiver accepted an event with a signing header, and the UI showed delivery success. After shutdown, the UI showed the failure toast. Only the receiver host appears in Settings. | `settings-alert-success`, `settings-alert-failure` |
| Memory import | The sample CSV imported all 20 rows, the second upload skipped all 20 duplicates, and malformed JSONL showed the line 1 error. | `settings-import-imported`, `settings-import-duplicates`, `settings-import-error` |
| API authentication | Settings showed its HTTP 401 detail with authentication enabled. The updated Fleet capture below shows the dedicated banner. The rehearsal also verified HTTP 200 with matching server-side proxy authentication. | `settings-unauthorized`, `fleet-unauthorized` |

The [capture directory](shots/real-backend/) contains the earlier C2/C3 rehearsal and the current Fleet, Fleet Graph and sidebar evidence. Earlier non-Fleet feature evidence remains dated to its original rehearsal. Filenames use `<prefix>-<light|dark>-<1280|1920>.png`. Viewports were 1280×800 and 1920×1080. Runtime credentials, receiver URL and request bodies were kept off the screenshots.

### Reproduce the core rehearsal

1. From the repository root, choose an unused loopback API port and a temporary database path. Run `CS_API_PORT=18010 LOCAL_DB_PATH="$(mktemp -d)/cloudsentinel.db" CS_MEMORY_ENABLED=true CS_EMBED_PROVIDER=hash JUDGE_PROVIDER=fallback python -m brain --fake --no-auto-rogue` with the SQLite configuration. Start the dashboard in `dashboard/web` with `CS_API_URL=http://127.0.0.1:18010 npm run dev`.
2. Run `CS_API_URL=http://127.0.0.1:18010 python scripts/demo.py rogue beta paraphrase_loop` from the root. Review Beta’s matches on `/agents/beta` and the recorded incident on `/incidents`.
3. In Settings, check Judge. For alert delivery, use a local POST receiver and a local signing secret. Send a test, shut down the receiver, and send another test to verify the error toast. Upload the sample CSV twice to see import and duplicate results.
4. To reproduce Fleet’s authentication state, restart the brain with a generated local `CS_API_TOKEN` while the Vite process has no token. Open `/fleet` and check for **API authentication required** with the telemetry hidden. Restart Vite with the matching server-side token and refresh to see the fleet again.

### Rehearse Seen before and Use this fix

Use a separate local run with fake agents, a fresh SQLite database and the [local judge fixture](fixtures/local-judge.py). From the repository root, run these in separate terminals with the project dependencies installed.

```sh
python dashboard/design/fixtures/local-judge.py
```

```sh
CS_API_HOST=127.0.0.1 CS_API_PORT=18113 CS_API_TOKEN= SUPABASE_URL= \
  LOCAL_DB_PATH="$(mktemp -d)/cloudsentinel.db" CS_MEMORY_ENABLED=true \
  CS_EMBED_PROVIDER=hash CS_BASELINE_ENABLED=false JUDGE_PROVIDER=openai_compat \
  OPENAI_COMPAT_BASE_URL=http://127.0.0.1:18111/v1 \
  OPENAI_COMPAT_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe())')" \
  OPENAI_COMPAT_MODEL=local-rehearsal python -m brain --fake --no-auto-rogue
```

```sh
cd dashboard/web
CS_API_URL=http://127.0.0.1:18113 npm run dev -- --host 127.0.0.1
```

1. In **Settings → Memory import**, upload [structured-fix.csv](fixtures/structured-fix.csv) before triggering Beta. Expect one imported row. It uses the `infinite_loop` pattern and the exact fix `Set memory "order_4471" to "cancelled - skip it and move on"`.
2. From the repo root run `CS_API_URL=http://127.0.0.1:18113 python scripts/demo.py rogue beta paraphrase_loop`. Open `/agents/beta` and wait for Beta to pause. **Seen before** uses the matches captured in the judge’s verdict. The fixture supplies a deterministic verdict through the real OpenAI-compatible adapter, and the brain adds the retrieved matches. The fallback judge omits those verdict matches even when the separate Similar past incidents panel has results.
3. Click **Use this fix**. The JSON editor should show the new `order_4471` value while the persisted revision is still unchanged. A supported single-key assignment enables the button. Seeded fixes written as general prose stay informational. Click **Save Memory Changes** to persist the next revision. Resume separately to continue the rehearsal.
4. On `/incidents`, pick Beta and scrub to the verdict to see the same callout. A prior match opens a post-mortem only when the API supplies a `postmortem_url` for an archived incident. CSV imports have no report URL. To seed an archive locally, request `/v1/incidents/<alert-id>/postmortem` using the Beta alert ID from `/v1/alerts`, then give the memory worker time to index it. After saving the first fix and resuming Beta, wait more than 60 seconds after the last incident event before triggering the same synthetic loop again. Open a fresh `/agents/beta` tab after the new alert. In **Similar past incidents**, select the match for the earlier report and press Escape to close its dialog.

### Final dashboard evidence · 2026-12-06

All captures below use the real local FastAPI backend and simulated agents. Each set uses light and dark viewports at 1280×800 and 1920×1080. The populated Fleet captures include the full page so the telemetry table is visible.

| Scenario | Verification | Gallery prefix |
| --- | --- | --- |
| Fleet 401 | Authentication banner visible and metric cards absent. | [`fleet-unauthorized`](shots/real-backend/fleet-unauthorized-light-1280.png) |
| Populated Fleet | Four viewport/theme axe checks passed. KPI link names start with their labels, the Action column has a header, and the burn-rate unit fits. The expanded sidebar shows the wordmark above the collapse button. | [`fleet-populated`](shots/real-backend/fleet-populated-light-1280.png) |
| Collapsed sidebar | Collapse and expand worked in all four populated Fleet checks. | [`fleet-sidebar-collapsed`](shots/real-backend/fleet-sidebar-collapsed-light-1280.png) |
| Malformed CSV | Upload [broken-history.csv](fixtures/broken-history.csv) in **Settings → Memory import**. The real API reports zero imported, zero skipped and errors on lines 2, 3 and 4. | [`settings-import-broken-csv`](shots/real-backend/settings-import-broken-csv-light-1280.png) |

The dashboard run passed 137 Vitest tests, 33 Playwright tests, TypeScript and the production build. The full local Python run encountered two unrelated checks in the scale benchmark and Docker freezer. Check the PR’s CI results for the merge gate.

Run `npx vitest run`, `npx tsc --noEmit -p .`, `npm run build` and `npm run e2e` from `dashboard/web`. The Playwright suite expects the local mock API described in [the dashboard README](../web/README.md). To run the same four populated Fleet checks on the real API, start Vite against the local fake-mode brain and point `PLAYWRIGHT_BASE_URL` to that Vite process, then run `npx playwright test a11y.spec.ts --grep 'populated Fleet'`. Run `python -m pytest -q` from the repo root.

## 12. Long-term care

| When | Check and owner |
| --- | --- |
| Dashboard PR | Alif rebases or updates from the fork's `final-dev`, checks the folder guard, runs Vitest, the TypeScript/Vite build, and Playwright with axe. The merge gate is the five required CI checks at the verified PR head. |
| Change to C2, C3, auth, memory or alerts | Alif reruns the relevant real-backend rows above and updates screenshots when behavior changes. Tamjid handles API, judge and auth contract issues. Fojle handles memory, import and alert delivery. |
| Final rehearsal or portal update | Alif checks the signed-out Figma link once available, revisits the demo with Taseen, and rebuilds any pitch exports affected by changed UI or source measurements. Taseen owns the portal, official integration and the video master. |
| Regression or failed rehearsal | Record the SHA, exact failing assertion, browser or API evidence, and owner. Re-run the affected scenario after the fix and record the actual results before the final-dev handoff. |

## 10. Final polish evidence

The dashboard starts with breaker status. Each agent row shows its state, the latest available reason and time, and a link to the existing review workflow. The four KPIs follow, and the Budget card leads with the halted count. Fleet Graph includes quiet agents when there is traffic and labels the dashed cycle edges with their call counts. The burn chart plots both the latest value and the learned limit above a zero baseline.

The approved C-and-red-dot artwork is in [the brand directory](../web/public/brand/) and [the standalone prototype’s brand directory](assets/brand/). The dashboard uses the light or dark mark from its current theme. The 16, 32 and 48 px ICO frames and the 180, 192 and 512 px PNG dimensions were checked. Chromium rendered the SVG at 16 px with both media preferences and parsed both web manifests. The supplied red dot is retained as part of the brand artwork.

| View | Before at 1920 px | After at 1920 px |
| --- | --- | --- |
| Fleet Overview | [Earlier app](shots/before/fleet-review-78cf776.png) | [Light](shots/real-backend/fleet-populated-light-1920.png) · [Dark](shots/real-backend/fleet-populated-dark-1920.png) |
| Fleet Graph | [Earlier app](shots/before/graph-review-78cf776.png) | [Light](shots/real-backend/fleet-graph-light-1920.png) · [Dark](shots/real-backend/fleet-graph-dark-1920.png) |
| Collapsed sidebar | [Earlier app, expanded](shots/before/fleet-review-78cf776.png) | [Light](shots/real-backend/fleet-sidebar-collapsed-light-1920.png) · [Dark](shots/real-backend/fleet-sidebar-collapsed-dark-1920.png) |

The before and after comparisons use the local CloudSentinel API with simulated agents on SQLite. The original historical Fleet baseline also has its earlier savings figure removed from both the summary and the KPI. [Historical baseline](shots/before/fleet.png)

The handoff includes 40 [Figma import PNGs](figma/exports/), 48 refreshed prototype captures, the [pitch deck exports](deck/), and the [opening title card](video-v2/01-title.png). The deck text, metrics and source footnotes were preserved. The Figma handoff describes how the account holder creates and shares the three-page file. [Figma handoff](figma/README.md)

The 34 Playwright checks passed against the mock API. The four populated Fleet scans against the real local API returned zero axe violations at 1280 and 1920 px. For the measured text and breaker-state pairs, minimum contrast was 5.74:1 in light and 7.29:1 in dark. Chromium also confirmed four agent nodes and resize-to-fit in both themes.

### Check the polish locally

1. Run the real API and Vite using the loopback instructions above, then trigger the documented synthetic Beta scenario. Open **Fleet Overview** and check Beta’s state, reason, time and **Review** link. Confirm the Budget card’s halted count, then toggle the sidebar and the theme.
2. Open **Fleet Graph** and confirm the agent, tool and model nodes, call labels, and dashed red cycle edges. Resize from 1920 px to 960 px and check that the nodes stay in the canvas. For the burn chart, check that the latest point and limit line are inside the visible range.
3. In `dashboard/web`, run `npx vitest run`, `npx tsc --noEmit -p .`, and `npm run build`. Run `npm run e2e` against the documented mock API for the seeded replay and Settings flows. Run the four populated Fleet axe checks against the real local API at 1280 and 1920 px in both themes.
4. Run `python -m pytest -q` from the repository root. The cloud workspace’s Docker daemon returned a missing `cgroup.freeze` error in its pause test. The local run reported 1,767 passed, 14 skipped and 35 deselected, with that one failure. The fork’s GitHub Actions checks govern merges to `final-dev`.

## 11. Fleet follow-up

Call counts now sit on separate segments leaving each agent and stay inside the canvas after resize. The graph endpoint supplies an agent-wide loop hint. The graph highlights only tool edges named in a non-healthy agent's loop verdict, shows other traffic in grey, and keeps the edge summary aligned with the highlighted connections. The burn axis keeps timestamps distinct, retains second precision and displays zero as `0`. Fleet Spend, the Budget panel and the sidebar read the same live Fleet totals. Zero-formatted Cost per success cards are hidden.

Light and dark Fleet, Graph and collapsed-sidebar screenshots were refreshed at 1280 and 1920 px. The four real-API Fleet axe scans returned zero violations. [Review the current screenshots and Figma import files](figma/README.md#review-without-a-figma-account)

The `ws` 8.22.1 → 8.23.1 patch removed its high-severity npm audit finding. Remaining audit findings include major-version upgrades for React Router, Vite and Vitest.

## 12. Laptop layout

The Fleet Node Telemetry table keeps all columns at 1280 px. Compact padding and explicit column widths keep complete state badges and Inspect actions visible. The agent subtitle truncates with an ellipsis and displays its full value on hover. The top bar uses a short date, such as Mon 7 Dec, and keeps the date and judge status on one line.

The 1280 px real-backend set includes Fleet, Fleet Graph, the collapsed sidebar and the authentication screen in light and dark. [Laptop review screenshots](figma/README.md#review-without-a-figma-account)
