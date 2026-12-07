# CloudSentinel pitch · speaker notes

## Problem
It’s 3 AM at the fictional ShopBD and Beta is trying to check an order. The upstream API fails and Beta keeps rephrasing the same lookup. Each retry consumes resources while the team sleeps.

## Why now
Durable workflows and scheduled agents can keep moving long after an operator signs off. OpenTelemetry GenAI and MCP give teams shared surfaces for telemetry and tool access. An external breaker gives on-call staff a way to contain repeat failures from the control plane. The [landscape research](../../../docs/research/landscape.md) records 2026-11-04 as the consultation date for both LangGraph and OpenTelemetry GenAI. The MCP date identifies the spec release.

## How it works
We ingest OpenTelemetry spans and evaluate hard limits and semantic loops. A judge handles uncertain cases, the external runtime can pause or stop the agent, and the dashboard lets the operator review and heal it. The recorded evidence connects the decision to the resulting intervention.

## Live demo
Open the live demo and follow Beta through repeated requests, containment, and review of a corrective memory edit. Point out the paused state before moving to the editor. Save and resume deliberately so the judges can see the agent return on probation.

## Incident memory
Similar past incidents explain what previously worked. When a historical fix can be interpreted as an unambiguous memory edit, “Use this fix” opens a draft for review. The two figures are separate local SQLite measurements, one for retrieval quality and one for search timing.

## Results
The offline judge reached 91.4% accuracy on the labelled evaluation set. The virtual-clock ShopBD demo estimated $2.2344 in model spend saved, and the initial synthetic warehouse export plus report finished in 10.82 seconds. Each metric comes from a separate run with its own workload.

## MCP
The packaged MCP server is a second interface to the fleet. We verified use from Claude Code and can expose a read-only subset for operators who only need to inspect evidence. Write-capable deployments can use the same server for approved operator actions.

## Business model
Teams can adopt the open SDK and single-node sentinel locally. The roadmap proposes a paid multi-node service at about five dollars per agent per month, with an enterprise tier. The proposed price is a planning figure.

## Roadmap
Next we want to measure the hosted judges on the labelled set, with accuracy, latency and cost reported together. The team roadmap also calls for governance features, more framework adapters and a TypeScript SDK.

## Team
Team HECTORS spans infrastructure, the brain and breaker, the control tower, telemetry, and evaluation. Thank the judges and keep the live demo and results ready for questions.
