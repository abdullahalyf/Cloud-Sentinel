# CloudSentinel design system

## CloudSentinel rules

- The Fleet Overview starts with each agent’s breaker state, latest available reason, time, and review action. A single row of four KPIs follows. The Budget panel leads with the halted count.
- Keep the hierarchy status, numbers, and detail. Use neutral cards and informative controls. Reserve sparklines for spend and burn rate. Use dotted metric hints only in the first Fleet summary sentence, with accessible info icons elsewhere.
- Render USD amounts to two decimal places and USD per-minute rates to four. Abbreviate thousands with the unit, such as 6.2k tokens/min. Use shared formatters and tabular Geist Mono figures.
- Fleet Graph includes reporting agents, tools and models. Keep nodes and labels in Geist, fit the graph to its canvas, identify breaker states on agent nodes, and draw cyclic connections in dashed red with call counts. Show a message when there is no traffic.
- Token burn starts at zero, with space above the latest sample, the peak, and the learned limit.

## Foundations

The design reference from the Awesome Design MD collection informed the neutral hierarchy, hairline borders, and restrained typography. The rules above take precedence.

- Use a black, white, and grey scale for surfaces, copy, actions and ordinary telemetry. Use green for healthy, amber for probation or suspicion, red for halted and errors, and grey for unknown. Carry the state in text as well as color.
- Use bundled Geist for interface text and bundled Geist Mono for numeric figures, IDs and code. The core type sizes are 12, 14, 16, 20 and 28 px with larger values at wide viewports. Use tabular figures in numeric columns.
- Use the 8 px spacing grid (8, 16, 24, 32 and 48 px) for major gaps, with half steps for dense controls. Use 6 px radii for controls, 8 px for cards, and 1 px borders. Use solid fills.
- Use Lucide icons with a 1.5 px stroke. Use a visible focus ring and keep text and controls legible in both themes.

The [web token file](web/src/styles/tokens.css) defines the light and dark modes. Apply the semantic tokens to new components, and check text against its actual surface for a minimum contrast ratio of 4.5:1.
