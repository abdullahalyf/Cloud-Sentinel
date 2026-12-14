# CloudSentinel — business, market and competition

> Added 14 Dec 2026 after the mentor review (B1–B3, C1). Every number marked **assumption** is our own
> estimate, not a measurement. We have **no paying customers yet**.

## Pitch in three lines

1. **Catch it** — find a runaway agent in seconds, from outside the agent.
2. **Fix it** — pause it, repair its memory, resume it; hold risky tool calls for a human.
3. **Prove it** — price every intervention and keep an audit trail.

## Who buys

- **Buyer:** the platform / DevOps lead or the FinOps owner who pays the LLM bill.
- **User:** the on-call engineer who gets the 3 AM alert.
- **Pain:** an agent that loops overnight burns money and can take risky actions (refunds, emails) with nobody watching. Public example: the Mandiant *AI Risk and Resilience Report 2026* describes an agent that made 15,000+ calls in under an hour, about $50,000 of spend.

## Market size

| View | Number | Source / basis |
|---|---|---|
| Top-down | AI agents market about **US$10.9B in 2026**, growing ~**49.6%** a year | Grand View Research, AI agents market report |
| Adoption | **71%** of enterprises say they run AI agents in production | Zapier, 2026 enterprise AI survey |
| Bottom-up (**assumption**) | 10,000 companies × 50 agents × $5 per agent per month ≈ **$30M ARR** | our pricing below |

## What a bad night costs (projection, **assumption**)

50 agents, each looping at 20 calls a minute, 8,000 input + 500 output tokens per call, from 1 AM to 8 AM,
on Gemini 3.8 Flash ($0.75 / $3.75 per 1M tokens):
50 × 20 × 60 × 7 = 420,000 calls → 3.36B input + 0.21B output tokens → **≈ $3,300** in one night.
CloudSentinel's harness stops a loop in 2–4 s (virtual clock), so the same night costs cents.

## Pricing

| Tier | Price | For |
|---|---|---|
| Open source | Free (SDK, self-hosted breaker) | Developers, trials |
| Team | **$5 per agent per month** + usage tier (500 agents ≈ $2,500 / month) | Startups and SMEs |
| Enterprise | Custom (SSO, Kubernetes, support, on-prem) | Regulated companies |

**Pricing check:** a single prevented night like the one above ($3,300) pays for a 50-agent Team plan
($250 / month) for over a year.

## Go-to-market

1. **Bangladesh first:** fintech and e-commerce teams that pay for LLMs with **capped USD cards**, where one
   runaway night can hit the card limit and stop the business.
2. Free open-source SDK → self-hosted trial → paid Team tier.
3. Community: local meetups, GitHub, a short "3 AM demo" video.
4. Then South-East Asia and global SMEs through the same open-source funnel.

**Traction:** none yet. Each team member is contacting 2–3 local companies for feedback and a pilot.

## Competition

| Type | Examples | What they do | What they miss |
|---|---|---|---|
| Watch-only observability | LangSmith, Arize Phoenix, AgentOps | Traces and dashboards | Act after the bill; no pause or repair |
| LLM gateways | LiteLLM, Portkey, Helicone | Budgets, rate limits, key revoke | Stop or alert only; no memory repair, no per-tool human hold |
| Guardrails | NeMo Guardrails, Guardrails AI | Check prompts and outputs in-process | Run inside the agent; a hung agent bypasses them |
| **CloudSentinel** | — | Detect from traces, **pause / repair / resume** from outside, hold risky tools, price every action | Needs containers today (gateway mode on the roadmap) |

## Roadmap for non-container agents (C1)

**Gateway mode:** put a self-hosted LiteLLM proxy in front of the agent. When CloudSentinel decides to pause,
it lowers the agent's budget or revokes its virtual key at the proxy, so serverless and hosted agents can be
paused without Docker.
