# CloudSentinel – Final · Figma handoff

The updated monochrome prototype and PNGs are ready for import. Alif owns the Figma file and sharing settings. Add the verified view-only URL here after completing the review below.

## Review without a Figma account

The public repository holds the current screenshots and the original PNGs for import.

| Area | Review files |
| --- | --- |
| Fleet and Fleet Graph at 1280 px | [Fleet light](../shots/real-backend/fleet-populated-light-1280.png) · [Fleet dark](../shots/real-backend/fleet-populated-dark-1280.png) · [Graph light](../shots/real-backend/fleet-graph-light-1280.png) · [Graph dark](../shots/real-backend/fleet-graph-dark-1280.png) |
| Fleet and Fleet Graph at 1920 px | [Fleet light](../shots/real-backend/fleet-populated-light-1920.png) · [Fleet dark](../shots/real-backend/fleet-populated-dark-1920.png) · [Graph light](../shots/real-backend/fleet-graph-light-1920.png) · [Graph dark](../shots/real-backend/fleet-graph-dark-1920.png) |
| Design system | [Foundations](../shots/round-3/01-foundations-light-1920.png) · [Components](../shots/round-3/02-components-light-1920.png) |
| Screen variants | [All 40 PNGs](exports/) |
| Pitch | [Deck](../deck/) · [Opening title](../video-v2/01-title.png) |


## Import the frames

From the repository root run `python -m http.server 8011 --bind 127.0.0.1 -d dashboard/design`. Open `http://localhost:8011/` in Chrome on the same computer and set the viewport to 1920 px wide. Use the **Dark theme** toggle for the second version of each frame. The HTML-to-Figma importer is optional. Capture the rendered state with its browser extension if it supports localhost, or place the exported PNG at its native dimensions. Use the state picker on each screen before sending alternate frames to Figma.

Create a Figma design file titled **CloudSentinel – Final** with these pages.

| Page | Prototype source | Frames in each theme |
| --- | --- | --- |
| Design system | [Foundations](../01-foundations.html), [Components](../02-components.html) | Palette, typography, spacing and radius, buttons, breaker badges, cards, status/toasts, table row, agent node |
| Screens | [Agent Detail](../10-agent-detail.html) | Ready, empty matches, error matches |
| Screens | [Incident Replay](../11-incident-replay.html) | Ready with “Seen before”, empty, error |
| Screens | [Similar incidents](../12-similar-incidents.html) | Ready, loading, empty, disabled, error |
| Screens | [Settings](../13-settings.html) | Judge, Alerts and Memory import, each in ready, empty and error |
| Pitch frames | [Problem](../20-pitch-problem.html), [Architecture](../21-pitch-architecture.html), [Result](../22-pitch-result.html) | All three hero frames |

The [40 screen variant exports](exports/) use names of the form `screen-state-theme-1920.png`. For the Design system and Pitch frames pages, use the [screenshot index](../REPORT.md#4-pages) to find the 1920 px exports of Foundations, Components, Problem, Architecture and Result in both themes. Replace imported page controls with named components where editability matters, then group evidence, controls and state examples into labeled frames.

## Build the shared styles and components

Create Light and Dark via Figma color variable modes. Copy the exact Canvas, Sidebar, Surface, Raised, Primary, Secondary, Muted, Hairline, Outline, Action, Action Hover and Action Text values from the [prototype tokens](../tokens.css) and the [app design rules](../../DESIGN.md). Bind healthy to green, suspicious and probation to amber, paused and killed to red, and unknown to the muted grey token. Keep separate text and fill variables for each interactive state.

Use Geist for interface typography at 12, 14, 16, 20 and 28 px, matching weights and line heights to the [Foundations page](../01-foundations.html) and [base stylesheet](../base.css). Use Geist Mono for IDs, costs, timestamps and telemetry. Use spacing tokens 4, 8, 12, 16, 24, 32 and 48 px, with 6 px control radii and 8 px panel radii. Make the badge a five-state component. Build button, panel/card, table row, toast and agent-node components from [Components](../02-components.html), and bind typography and colors before creating instances.

## Verify and share

1. Inspect the three pages in both palettes. Check the Settings tabs and required empty/error frames against the table.
2. In **Share**, select **Anyone with the link → Can view** and copy the link. Test in a private browser window signed out of Figma.
3. Add the URL and the method actually used to this README. If an importer was used, add its name to `docs/TOOLING.md`.
4. Send the tested link to Taseen for the final portal.
