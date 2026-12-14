# CloudSentinel Pitch Deck & Video Script (Owner: Orin)

---

# Part 1: 10-Slide Hackathon Pitch Deck

### Slide 1: Title & Tagline
* **Title:** CloudSentinel
* **Subtitle:** The Circuit Breaker & Control Tower for AI Agent Fleets
* **Visual:** Dark mission-control dashboard screenshot with glowing state badges and active token flows.
* **Core Tagline:** *"AgentOps tools are the black-box flight recorder. CloudSentinel is the circuit breaker."*
* **Speaker Notes:** "Good morning judges. AI agents are autonomous, powerful, and increasingly operate unsupervised. But when an agent goes rogue at 3 AM, who stops it before your company's credit card is wiped out? Introducing CloudSentinel."

---

### Slide 2: The Problem — The Runaway Agent Crisis
* **Key Points:**
  * **Silent Loops:** Agents get stuck in recursive semantic retry loops that keyword regexes never catch.
  * **Uncapped Dollar Waste:** A single runaway agent can burn through thousands of dollars in tokens in minutes.
  * **The In-Process Vulnerability:** Traditional safeguards live *inside* the agent's code—if the process hangs or is compromised by prompt injection, the guard is bypassed.
* **Visual:** Headlines of runaway AI bills and a graph showing token spend skyrocketing exponentially.
* **Speaker Notes:** "Runaway loops aren't edge cases—they are an architectural inevitability in probabilistic LLMs. For startups and SMEs in Bangladesh and worldwide operating on capped USD cards, one runaway agent can kill a business overnight."

---

### Slide 3: The Solution — Observe, Decide, Act, Prove
* **Key Points:**
  * **Observe:** Native OpenTelemetry SDK emitting GenAI semantic conventions with zero vendor lock-in.
  * **Decide:** 3-layer defense (hard rules $\rightarrow$ semantic similarity detector $\rightarrow$ runtime LLM judge).
  * **Act (Outside the Agent):** Container pausing/killing + tool gating at the infrastructure boundary.
  * **Prove:** Granular ROI engine pricing every intervention in real dollars saved.
* **Visual:** Architecture loop diagram: Spans $\rightarrow$ Collector $\rightarrow$ Brain Engine $\rightarrow$ Docker/K8s + Approvals UI $\rightarrow$ ROI Report.
* **Speaker Notes:** "CloudSentinel closes the full loop. We don't just log what happened after you've lost money. We observe via OpenTelemetry, decide in seconds, act from the outside where the agent cannot tamper with it, and prove the exact dollars saved."

---

### Slide 4: LIVE DEMO — "The 3 AM Incident"
* **Scenario Setup:**
  * Fictional Bangladeshi e-commerce platform: **ShopBD** running 4 agents (Alpha, Beta, Gamma, Delta).
  * 03:00 AM: `beta` encounters a failed order API and enters a paraphrase retry loop.
  * CloudSentinel catches the loop in **3 seconds**, freezes the container, and alerts the operator.
* **Visual:** Split screen: Web control tower (`:5173`) showing `beta` turning yellow (PAUSED) while `lookup_order ↔ retry` cycle turns red.
* **Speaker Notes:** "Let's watch a real incident live. It's 3 AM. ShopBD's agents are running. Beta gets stuck on order 4471. Notice: it paraphrases each retry, so exact-repeat rules see nothing. But our semantic loop detector flags it, our judge confirms (on the hosted demo that is the deterministic fallback judge; with an API key it is Claude or Gemini), and beta is paused in 3 seconds."

---

### Slide 5: The Magic — "Heal, Don't Just Kill"
* **Key Points:**
  * **Why Kill Fails:** Killing an agent loses in-flight context, active user sessions, and intermediate state.
  * **CloudSentinel Memory Heal:** The operator (or automated judge dry-run) edits the corrupt belief in memory (`order_4471: "cancelled - skip"`).
  * **Probation State:** The agent is resumed into a monitored probation state and smoothly returns to healthy work.
* **Visual:** Dashboard Memory Editor side-by-side with the diff viewer and the Resume button.
* **Speaker Notes:** "Most tools stop or alert. We pause, repair and resume. We open beta's memory, fix the bad belief, and resume it on probation. We didn't just stop the bleeding—we cured the patient."

---

### Slide 6: Human-in-the-Loop & Tool Approval Gate
* **Key Points:**
  * **The Danger:** Agent `delta` attempts to disburse an unauthorized 50,000 BDT ($410) refund.
  * **Pre-Execution Gate:** CloudSentinel intercepts money-moving and dangerous tools before execution.
  * **Operator Power:** Approve, Deny, or inline **Rewrite** (e.g., rewriting 50,000 $\rightarrow$ 500 BDT) with keyboard shortcuts.
* **Visual:** The Approvals Inbox card displaying `issue_refund(50,000 BDT)` with highlighted Approve / Deny / Rewrite actions.
* **Speaker Notes:** "When an agent moves real money, policy enforces human approval. Here delta tries a 50,000 BDT refund. The SDK halts execution, the dashboard alerts us, and we rewrite the refund to 500 BDT with one keypress."

---

### Slide 7: Hard Results — The Numbers
* **Key Verified Metrics:**
  * **Detect-to-pause (virtual clock):** **3 s** paraphrase loop, **4 s** tool cycle, token bomb killed in **2 s**. **Full cycle** detect → judge → act → heal: **6 s**.
  * **Spend cut vs no CloudSentinel (90 s window):** **75.6%** paraphrase loop, **90.0%** exact loop, **98.4%** token bomb; the 50,000 BDT refund is held before it runs.
  * **Precision & Recall:** **1.0 Precision / 1.0 Recall** across 115 security cases (prompt injection, secret leaks, tool poisoning).
  * **Zero False Kills:** 0.0% false positives on legitimate bursts and busy agents.
* **Visual:** The "With vs Without CloudSentinel" benchmark table from `eval/RESULTS.md`.
* **Speaker Notes:** "These are measured numbers from our virtual clock harness. In 20/20 runs, CloudSentinel held every assertion. We cut runaway loop spend by over 96% and maintain a 0% false positive rate on healthy traffic."

---

### Slide 8: Technical Architecture & Standards
* **Key Pillars:**
  * **OTel GenAI Standard:** Framework-agnostic spans; one-line adapters for LangGraph & CrewAI.
  * **Dual Interface:** Production React 18 web control tower + **Standalone MCP Server** (18 tools) for Claude Desktop operators.
  * **Tamper-evident audit log (optional):** hash-chained, so an edited past decision fails `python -m brain.audit verify`.
  * **1,000-Agent Scale:** Tick p95 of **129 ms** at 1,000 agents (just 12.9% of the 1,000 ms budget).
* **Visual:** Architecture diagram highlighting OTel Collector, Engine, MCP Server, and Docker Socket Proxy.
* **Speaker Notes:** "We built CloudSentinel on open standards. We don't invent proprietary telemetry—we ingest OpenTelemetry GenAI spans. And our MCP server lets operators manage the entire fleet using natural language in Claude Desktop."

---

### Slide 9: Business Model & Market Opportunity
* **Open-Core Commercial Strategy:**
  * **Community (Free/OSS):** SDK, single-node sentinel, local SQLite/Docker, community policy templates.
  * **Team ($5/agent/month):** Multi-node C2, managed Supabase storage, team approvals inbox, Arize Phoenix integration.
  * **Enterprise:** Kubernetes Operator, custom RBAC, SSO, compliance exports, and SLA support.
  * **Sales Flywheel:** The ROI Attribution panel *is* the sales pitch—it calculates how many thousands of dollars CloudSentinel saved you this week.
* **Visual:** Tier comparison matrix and ROI savings graph.
* **Speaker Notes:** "Our business model is open-core. Any developer can install our SDK in 3 lines. But for enterprises running 500 agents, our $5/agent/month fee is paid for by the first 3 AM incident we prevent."

---

### Slide 10: The Team & Submission
* **Team HECTORS (product: CloudSentinel):**
  * **Taseen:** Team lead, Infra, Docker/K8s Execution, Release & Integration
  * **Alif:** Design System, Figma, Dashboard Redesign, Final Deck & Video (round 1: Brain Engine)
  * **Tamjid:** Brain: RAG-aware Judge, API & MCP Upgrades (round 1: Web Control Tower)
  * **Fojle:** Telemetry SDK, Collector, Incident Memory, Alert Webhooks & n8n
  * **Orin:** Evaluation, ROI Attribution Engine, QA & Release Checks
* **Submission Links:** GitHub Repository, Live Demo Replay, Unlisted Demo Video, Pitch Deck.
* **Speaker Notes:** "CloudSentinel was built in 8 days with over 1,000 tests and full offline capabilities. Thank you, and we welcome your questions!"

---

# Part 2: Demo video script

The final-round video is **2:56** (limit 3:01). Its timed voice script, with the current dashboard
labels ("Run the 3 AM demo", "Review beta"), is in [video-script.md](video-script.md).
The old 4-minute OBS script was removed because its timings and button labels no longer match the product.
