# AL-F3 dashboard verification

8 December 2026 (Asia/Dhaka). Baseline `eb24bdb` is the AL-F2 PR head. The after captures show `2a0137e` with the same local synthetic Fleet fixture, Chromium, and the same two viewport sizes and themes.

The baseline desktop rail remained beside the page at phone width. Fixed-width replay, cost and import layouts pushed content outside the viewport. The floating demo panel also depended on the expanded browser viewport when positioning its controls. AL-F3 moves phone navigation into the page, stacks the narrow layouts, and anchors the demo panel to the bottom with a scrollable step list and reachable actions.

The logo is a keyboard-focusable link to `/fleet`. The collapse control sits at the bottom of the desktop rail and beside the logo on the phone. Agent Detail uses “Reason,” “Suggested fix,” “Terminate agent” and “Telemetry.” Breaker rows display the status and show a reason or timestamp when one is present.

## Before and after

| View | Before | After |
| --- | --- | --- |
| Fleet with navigation expanded | [Light 375](before/fleet-expanded-light-375.png) · [Dark 375](before/fleet-expanded-dark-375.png) · [Light 1280](before/fleet-expanded-light-1280.png) · [Dark 1280](before/fleet-expanded-dark-1280.png) | [Light 375](after/fleet-expanded-light-375.png) · [Dark 375](after/fleet-expanded-dark-375.png) · [Light 1280](after/fleet-expanded-light-1280.png) · [Dark 1280](after/fleet-expanded-dark-1280.png) |
| Fleet with navigation collapsed | [Light 375](before/fleet-collapsed-light-375.png) · [Dark 375](before/fleet-collapsed-dark-375.png) · [Light 1280](before/fleet-collapsed-light-1280.png) · [Dark 1280](before/fleet-collapsed-dark-1280.png) | [Light 375](after/fleet-collapsed-light-375.png) · [Dark 375](after/fleet-collapsed-dark-375.png) · [Light 1280](after/fleet-collapsed-light-1280.png) · [Dark 1280](after/fleet-collapsed-dark-1280.png) |
| Demo panel | [Light 375](before/demo-light-375.png) · [Dark 375](before/demo-dark-375.png) · [Light 1280](before/demo-light-1280.png) · [Dark 1280](before/demo-dark-1280.png) | [Light 375](after/demo-light-375.png) · [Dark 375](after/demo-dark-375.png) · [Light 1280](after/demo-light-1280.png) · [Dark 1280](after/demo-dark-1280.png) |
| Gamma with missing breaker details | [Light 375](before/gamma-light-375.png) · [Dark 375](before/gamma-dark-375.png) · [Light 1280](before/gamma-light-1280.png) · [Dark 1280](before/gamma-dark-1280.png) | [Light 375](after/gamma-light-375.png) · [Dark 375](after/gamma-dark-375.png) · [Light 1280](after/gamma-light-1280.png) · [Dark 1280](after/gamma-dark-1280.png) |
| Agent Details | [Light 375](before/agent-light-375.png) · [Dark 375](before/agent-dark-375.png) · [Light 1280](before/agent-light-1280.png) · [Dark 1280](before/agent-dark-1280.png) | [Light 375](after/agent-light-375.png) · [Dark 375](after/agent-dark-375.png) · [Light 1280](after/agent-light-1280.png) · [Dark 1280](after/agent-dark-1280.png) |

## Reproduction

- Start the mock API with `python -m uvicorn shared.mocks.mock_api:app --host 127.0.0.1 --port 8011`. In `dashboard/web`, run `CS_API_URL=http://127.0.0.1:8011 npm run dev -- --host 127.0.0.1 --port 5179 --strictPort`.
- Run `PLAYWRIGHT_BASE_URL=http://127.0.0.1:5179 PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium npm run e2e -- --workers=2`. The touch cases exercise Start and Reset, agent navigation, and the viewport width. Desktop accessibility cases exercise focus, logo navigation, and the collapse control in both themes.
- The local rerun uses [Orin’s OR-5 script](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/blob/7c5e12eef670e4d36cec592ce13d8358ef49969b/eval/live_responsive_check.cjs). A scratch copy points to the loopback dashboard, uses Linux Chromium, accepts “Fleet Overview,” and pauses the synthetic beta immediately before each theme run so Review beta is deterministic. The three original assertions were retained. Run the scratch copy with `ORIN_LOCAL_ORIGIN=http://127.0.0.1:5179 node /workspace/work/live_responsive_check.cjs --run-live-demo --playwright-root dashboard/web --output /workspace/work/al-f3-orin-local`. All six layout, Review and Reset probes passed. [OR-5 rerun results](orin-local/responsive-results.json)
- On a phone, open and close navigation, tap the logo from Agent Details, then open the demo from Fleet. Tap Start and Reset while the menu is expanded. At desktop width, collapse the rail, tap the logo, and expand it again.

[Baseline viewport measurements](before-layout.json) · [Updated viewport measurements](after-layout.json)
