# Dashboard design

CloudSentinel's dashboard gives an operator an overview of agent health, then a route to act or inspect evidence. The [audit](design/AUDIT.md) records the original layouts and the changes.

- Put the current breaker state and affected agent first. Show actions beside exceptions, and keep ordinary agents reachable by name.
- Use a semibold page title and neutral surfaces. Reserve stronger color for the main action, status, and meaningful thresholds.
- Use 8 px increments for panel spacing and 4 px increments for compact relationships such as status labels and icons. Set regular body text and use semibold for headings and emphasis.
- Put a fleet metric where users make the corresponding decision. Show aggregate spend and remaining funds in the Fleet budget. Use the Cost & ROI page to explain estimates and per-agent cost.
- Align comparable numeric columns and use the common currency formatter for amount and rate precision. Keep a zero baseline for token use, and reserve help text for concepts such as the learned limit and estimated savings.
- Begin empty states with the current status and one next step. Retain explicit retry controls for request failures and labels for keyboard navigation.
- Use line width for call volume and dashing plus a text summary for cycles. Expose exact counts on hover and keyboard focus. Use ordinary tables or lists when the relationship can be read without a chart.

The live Vercel and Linear dashboards were unavailable from this Cloud environment. Their published product design prompted the comparison topics in the brief: short titles, compact tables, actionable empty states and readable status. These are CloudSentinel's implementation choices. [Vercel Dashboard](https://vercel.com/dashboard) · [Linear](https://linear.app)
