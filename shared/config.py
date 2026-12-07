"""
All settings in one place, read from environment variables / the .env file (CONTRACTS §3).
Copy .env.example → .env and fill in your own values. Never commit .env.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from shared.console import use_utf8

# Windows consoles default to cp1252 and crash on the marks we print (✅, →, Bangla).
# Every tool imports shared.config, so switching here fixes them all at once.
use_utf8()

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # dotenv is optional
    pass


def _strip_comment(value) -> str:
    """
    Drop a trailing `# comment` from an env value.

    `.env.example` writes `CS_API_TOKEN=                    # set to require ...`.
    python-dotenv keeps that comment as the VALUE, so an unset setting silently
    becomes the comment text — and `CS_API_TOKEN` then demands a header equal to
    "# set to require header X-CS-Token on the C2 API", which locks out every
    legitimate client. An inline comment only counts when it is preceded by
    whitespace, so a value like `abc#def` stays intact.
    """
    text = str(value)
    head, sep, _ = text.partition("#")
    if sep and head and not head.endswith((" ", "\t")):
        # a `#` glued to a non-empty value is part of the value (`abc#def`)
        return text.strip()
    return head.strip()


def _str(name: str, default: str = "") -> str:
    return _strip_comment(os.getenv(name, default))


def _csv(name: str) -> tuple[str, ...]:
    """A comma-separated list (e.g. CS_CORS_ORIGINS=https://a.app,https://b.app), trailing '/' removed."""
    return tuple(x.strip().rstrip("/") for x in _str(name).split(",") if x.strip())


def _int(name: str, default: int) -> int:
    try:
        return int(_strip_comment(os.getenv(name, default)))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(_strip_comment(os.getenv(name, default)))
    except ValueError:
        return default


def _bool(name: str, default: bool) -> bool:
    return _strip_comment(os.getenv(name, str(default))).lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # ── Judge ──
    anthropic_api_key: str
    judge_provider: str            # auto | claude | gemini | ollama | openai_compat | fallback
    claude_model: str
    gemini_api_key: str
    gemini_model: str
    # ── Database ──
    supabase_url: str
    supabase_key: str
    local_db_path: str
    # ── API / SDK / collector ──
    api_url: str
    api_token: str
    api_host: str
    api_port: int
    otlp_endpoint: str
    collector_port: int
    capture_prompts: bool
    policy_file: str
    # ── Runtime ──
    executor: str                  # docker | k8s | fake
    monitor_label: str
    k8s_namespace: str
    tick_seconds: float
    dry_run: bool
    default_budget_usd: float
    # ── Rules ──
    soft_tokens_per_min: int
    hard_tokens_per_min: int
    soft_calls_per_sec: float
    hard_calls_per_sec: float
    soft_memory_pct: float
    hard_memory_pct: float
    loop_repeat_threshold: int
    loop_score_threshold: float
    # ── Breaker / judge behaviour ──
    brain_cooldown_seconds: float
    brain_kill_confidence: float
    probation_seconds: float
    tool_approval_timeout_seconds: float
    roi_horizon_minutes: float
    # ── Auto-heal (A3): the judge proposes a patch, a confident one is applied ──
    autoheal: bool
    autoheal_min_confidence: float
    # ── Adaptive baselines (A4): per-agent limits learned from healthy behaviour ──
    baseline_enabled: bool
    baseline_warmup_seconds: float
    baseline_k: float
    # B9: how many healthy observations between recomputes of the learned statistic
    # (the median and the MAD). 1 = every observation, which is the behaviour before
    # B9. A larger number is cheaper AND safer: the learned limit then stands on the
    # older, healthier samples for longer, so a runaway crosses it sooner. See
    # `brain/baseline.py` for the measurement.
    baseline_recompute_every: int
    # ── Policy hot reload (A5): pick up a changed policies.yaml without a restart ──
    policy_reload_enabled: bool
    policy_reload_interval_seconds: float
    # ── Prompt-injection detection (A6): agent text is data, never instructions ──
    injection_enabled: bool
    injection_deny_threshold: float        # score ≥ this → the tool gate denies
    injection_approval_threshold: float    # score ≥ this (and < deny) → the tool gate asks a human
    injection_memory_threshold: float      # score ≥ this on a memory write → alert
    injection_allowed_hosts: str           # comma-separated hosts a tool may call
    # ── MCP server (A7): the server that lets Claude Desktop / Claude Code drive the fleet ──
    mcp_readonly: bool                    # true → the MCP server exposes only the tools that change nothing
    mcp_rate_limit_per_min: int           # destructive calls per minute, per session
    mcp_http_host: str                    # the address the MCP HTTP transport binds
    mcp_http_port: int                    # the port the MCP HTTP transport binds
    # ── Brain sharding (A8): N worker processes share the fleet ──
    worker_id: str                        # this worker's id; empty → one generated from the pid
    worker_heartbeat_seconds: float       # how often a worker says "I am alive"
    worker_stale_seconds: float           # a worker that has not beaten for this long is dead
    # ── Optional export to Arize Phoenix (collector forwards every OTLP batch) ──
    export_phoenix: bool = False
    phoenix_endpoint: str = "http://localhost:6006"
    phoenix_api_key: str = ""
    phoenix_project: str = "cloudsentinel"
    # ── Optional CloudWatch EMF export (collector writes JSON lines to a file; added 5 Nov, Fojle F10) ──
    export_cloudwatch: bool = False
    cloudwatch_file: str = "data/cloudwatch.jsonl"
    # ── The brain's verdict spans (A15): the brain puts its verdict on the agent's own
    # OTel trace, through the collector, so Phoenix shows the verdict next to the
    # behaviour that caused it. Empty = off (the brain keeps working, the verdict is
    # just not on the trace).
    verdict_otlp_endpoint: str = ""
    # ── Judge spend cap (A12): what the LLM judge may cost in an hour ──
    # The brain falls back to the deterministic judge above this, and writes an alert.
    # 0 = no cap.
    judge_max_usd_per_hour: float = 0.0
    # ── Verified auto-heal (B1): prove the patch works before it touches the agent ──
    # The shadow dry-run replays the agent's recent context against the patch; a patch is
    # applied automatically only when the shadow is healthy AND the judge is confident.
    # Off = the A3 behaviour exactly (every patch waits for a human).
    verified_heal: bool = False
    # ── Budget forecasting and graceful degradation (B4): the budget tree and the ladder ──
    # With the ladder on, a runaway agent is stepped down gently before it is stopped:
    # throttle → cheaper model → pause → kill, one rung at a time, never skipping one.
    # Off = the old behaviour exactly (pause or kill, straight away, no throttle).
    degradation_enabled: bool = False
    # The burn rate at which the brain starts warning that a budget is going to run out.
    # 0 = no warning.
    budget_warn_usd_per_min: float = 0.0
    # ── Policy backtesting (B5): replay the stored traces against a candidate policy ──
    # The backtest is a read-only measurement, but it replays every span in the window,
    # so it is behind a flag like everything else. Off = the endpoint does not exist.
    backtest_enabled: bool = False
    # How many minutes of stored traces the backtest replays.
    backtest_window_minutes: float = 60.0
    # ── Cascade detection (B6): contain the whole chain, not one agent at a time ──
    # Off = the old behaviour exactly: every agent is handled on its own, and a
    # cycle between two agents is two separate incidents.
    cascade_enabled: bool = False
    # How many minutes of spans the call graph is built from.
    cascade_window_minutes: float = 10.0
    # How many calls into one agent in the window make a contagion.
    cascade_fanout_calls: int = 20
    # ── The tamper-evident audit log (B7): every decision, hash-chained ──
    # Off = nothing is chained and the endpoint says so. On = every brain
    # decision and every human action is appended to a hash-chained log, and
    # the verify command can prove it has not been edited after the fact.
    audit_enabled: bool = False
    # How many entries the chain reader shows at a time.
    audit_page_size: int = 200
    # ── Security detectors (B8): three ways a fleet gets hurt ──
    # Off = the detectors do not run AT ALL: a poisoned tool is served as it is, a
    # secret in a tool output is stored as it is, and the old behaviour stands.
    security_enabled: bool = False
    # Off = the tool outputs are stored as they are. The detection still runs and
    # still reports; only the taking-out of the secret is skipped.
    security_redact_enabled: bool = True
    # The score a poisoned tool description must reach before the call is denied.
    security_deny_threshold: float = 0.5
    # ── CORS (deploy): browser origins allowed to call the C2 API directly ──
    # Empty = no CORS headers at all (the old behaviour: the dashboard reaches the API
    # same-origin through the Vite proxy, nginx or a Vercel rewrite). Only needed when a
    # dashboard on another domain calls the API itself (VITE_API_URL).
    cors_origins: tuple[str, ...] = ()
    # ── Judge timeout: how long one LLM judge call may take before the fallback decides ──
    # A slow or overloaded provider (Gemini answered 503 after ~45 s during a demand spike)
    # must not hold the breaker. Gemini gets no automatic retry; Claude keeps one.
    judge_timeout_seconds: float = 8.0
    # ── Demo budget floor: the smallest budget any agent gets (0 = off) ──
    # policies.yaml gives each agent $0.50 ($1.00 for gamma), which an always-on public demo
    # burns through in under an hour, after which every agent is killed for "budget".
    # With CS_DEMO_BUDGET_USD=100 every policy budget below $100 is raised to $100.
    # An explicit SET_BUDGET command still wins.
    demo_budget_usd: float = 0.0
    # ── OpenAI-compatible judge (TM-2): OpenAI, DeepSeek, Groq, OpenRouter ──
    # Used only when JUDGE_PROVIDER=openai_compat; `auto` never picks it. All empty = not set up.
    openai_compat_base_url: str = ""   # the URL before /chat/completions
    openai_compat_api_key: str = field(default="", repr=False)   # never shown when Settings is printed
    openai_compat_model: str = ""
    # Incident memory stays opt-in. Defaults also support existing Settings callers.
    memory_enabled: bool = False
    embed_provider: str = "hash"
    embed_model: str = ""
    memory_k: int = 3
    memory_min_score: float = 0.15
    memory_min_vector_score: float = 0.15
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    embed_timeout_seconds: float = 5.0
    alerts_enabled: bool = False
    webhook_url: str = ""
    webhook_secret: str = ""
    alert_min_severity: str = "warn"
    dashboard_url: str = ""

    @property
    def use_supabase(self) -> bool:
        return bool(self.supabase_url and self.supabase_key)

    @property
    def judge(self) -> str:
        """Which judge will actually be used."""
        p = self.judge_provider
        if p == "auto":
            return "claude" if self.anthropic_api_key else ("gemini" if self.gemini_api_key else "fallback")
        return p


def load_settings() -> Settings:
    return Settings(
        anthropic_api_key=_str("ANTHROPIC_API_KEY"),
        judge_provider=_str("JUDGE_PROVIDER", "auto").lower(),
        claude_model=_str("CLAUDE_MODEL", "claude-haiku-5-5"),
        gemini_api_key=_str("GEMINI_API_KEY"),
        gemini_model=_str("GEMINI_MODEL", "gemini-3.8-flash"),
        supabase_url=_str("SUPABASE_URL"),
        supabase_key=_str("SUPABASE_KEY"),
        local_db_path=_str("LOCAL_DB_PATH", "data/cloudsentinel.db"),
        api_url=_str("CS_API_URL", "http://localhost:8000").rstrip("/"),
        api_token=_str("CS_API_TOKEN"),
        api_host=_str("CS_API_HOST", "0.0.0.0"),
        api_port=_int("CS_API_PORT", 8000),
        otlp_endpoint=_str("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4318").rstrip("/"),
        collector_port=_int("CS_COLLECTOR_PORT", 4318),
        capture_prompts=_bool("CS_CAPTURE_PROMPTS", True),
        policy_file=_str("CS_POLICY_FILE", "brain/policies.yaml"),
        executor=_str("EXECUTOR", "docker").lower(),
        monitor_label=_str("MONITOR_LABEL", "cloudsentinel.monitor"),
        k8s_namespace=_str("K8S_NAMESPACE", "cloudsentinel"),
        tick_seconds=_float("TICK_SECONDS", 1.0),
        dry_run=_bool("DRY_RUN", False),
        default_budget_usd=_float("DEFAULT_BUDGET_USD", 0.50),
        soft_tokens_per_min=_int("SOFT_TOKENS_PER_MIN", 25_000),
        hard_tokens_per_min=_int("HARD_TOKENS_PER_MIN", 60_000),
        soft_calls_per_sec=_float("SOFT_CALLS_PER_SEC", 2.0),
        hard_calls_per_sec=_float("HARD_CALLS_PER_SEC", 8.0),
        soft_memory_pct=_float("SOFT_MEMORY_PCT", 70.0),
        hard_memory_pct=_float("HARD_MEMORY_PCT", 90.0),
        loop_repeat_threshold=_int("LOOP_REPEAT_THRESHOLD", 8),
        loop_score_threshold=_float("LOOP_SCORE_THRESHOLD", 0.6),
        brain_cooldown_seconds=_float("BRAIN_COOLDOWN_SECONDS", 10.0),
        brain_kill_confidence=_float("BRAIN_KILL_CONFIDENCE", 0.6),
        probation_seconds=_float("PROBATION_SECONDS", 30.0),
        tool_approval_timeout_seconds=_float("TOOL_APPROVAL_TIMEOUT_SECONDS", 120.0),
        roi_horizon_minutes=_float("ROI_HORIZON_MINUTES", 60.0),
        autoheal=_bool("CS_AUTOHEAL", True),
        autoheal_min_confidence=_float("CS_AUTOHEAL_MIN_CONFIDENCE", 0.85),
        verified_heal=_bool("CS_VERIFIED_HEAL", False),
        degradation_enabled=_bool("CS_DEGRADATION_ENABLED", False),
        budget_warn_usd_per_min=max(0.0, _float("CS_BUDGET_WARN_USD_PER_MIN", 0.0)),
        backtest_enabled=_bool("CS_BACKTEST_ENABLED", False),
        backtest_window_minutes=max(0.0, _float("CS_BACKTEST_WINDOW_MINUTES", 60.0)),
        cascade_enabled=_bool("CS_CASCADE_ENABLED", False),
        cascade_window_minutes=max(0.0, _float("CS_CASCADE_WINDOW_MINUTES", 10.0)),
        cascade_fanout_calls=max(1, _int("CS_CASCADE_FANOUT_CALLS", 20)),
        audit_enabled=_bool("CS_AUDIT_ENABLED", False),
        audit_page_size=max(1, _int("CS_AUDIT_PAGE_SIZE", 200)),
        security_enabled=_bool("CS_SECURITY_ENABLED", False),
        security_redact_enabled=_bool("CS_SECURITY_REDACT_ENABLED", True),
        security_deny_threshold=max(0.0, _float("CS_SECURITY_DENY_THRESHOLD", 0.5)),
        baseline_enabled=_bool("CS_BASELINE_ENABLED", True),
        baseline_warmup_seconds=_float("CS_BASELINE_WARMUP_SECONDS", 60.0),
        baseline_k=_float("CS_BASELINE_K", 4.0),
        baseline_recompute_every=_int("CS_BASELINE_RECOMPUTE_EVERY", 1),
        policy_reload_enabled=_bool("CS_POLICY_RELOAD_ENABLED", True),
        policy_reload_interval_seconds=_float("CS_POLICY_RELOAD_INTERVAL_SECONDS", 1.0),
        injection_enabled=_bool("CS_INJECTION_ENABLED", True),
        injection_deny_threshold=_float("CS_INJECTION_DENY_THRESHOLD", 0.8),
        injection_approval_threshold=_float("CS_INJECTION_APPROVAL_THRESHOLD", 0.5),
        injection_memory_threshold=_float("CS_INJECTION_MEMORY_THRESHOLD", 0.5),
        injection_allowed_hosts=_str("CS_INJECTION_ALLOWED_HOSTS",
                                     "api.shopbd.com,localhost,127.0.0.1,example.com"),
        mcp_readonly=_bool("CS_MCP_READONLY", False),
        mcp_rate_limit_per_min=_int("CS_MCP_RATE_LIMIT", 30),
        mcp_http_host=_str("CS_MCP_HTTP_HOST", "127.0.0.1"),
        mcp_http_port=_int("CS_MCP_HTTP_PORT", 8765),
        worker_id=_str("CS_WORKER_ID"),
        worker_heartbeat_seconds=_float("CS_WORKER_HEARTBEAT_SECONDS", 2.0),
        worker_stale_seconds=_float("CS_WORKER_STALE_SECONDS", 10.0),
        export_phoenix=_bool("CS_EXPORT_PHOENIX", False),
        phoenix_endpoint=_str("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006").rstrip("/"),
        phoenix_api_key=_str("PHOENIX_API_KEY"),
        phoenix_project=_str("PHOENIX_PROJECT_NAME", "cloudsentinel"),
        verdict_otlp_endpoint=_str("CS_VERDICT_OTLP_ENDPOINT", "").rstrip("/"),
        export_cloudwatch=_bool("CS_EXPORT_CLOUDWATCH", False),
        cloudwatch_file=_str("CS_CLOUDWATCH_FILE", "data/cloudwatch.jsonl"),
        judge_max_usd_per_hour=max(0.0, _float("CS_JUDGE_MAX_USD_PER_HOUR", 0.0)),
        cors_origins=_csv("CS_CORS_ORIGINS"),
        judge_timeout_seconds=max(1.0, _float("CS_JUDGE_TIMEOUT_SECONDS", 8.0)),
        demo_budget_usd=max(0.0, _float("CS_DEMO_BUDGET_USD", 0.0)),
        openai_compat_base_url=_str("OPENAI_COMPAT_BASE_URL").rstrip("/"),
        openai_compat_api_key=_str("OPENAI_COMPAT_API_KEY"),
        openai_compat_model=_str("OPENAI_COMPAT_MODEL"),
        memory_enabled=_bool("CS_MEMORY_ENABLED", False),
        embed_provider=_str("CS_EMBED_PROVIDER", "hash").lower(),
        embed_model=_str("CS_EMBED_MODEL"),
        memory_k=max(0, _int("CS_MEMORY_K", 3)),
        memory_min_score=min(1.0, max(0.0, _float("CS_MEMORY_MIN_SCORE", 0.15))),
        memory_min_vector_score=min(1.0, max(0.0, _float("CS_MEMORY_MIN_VECTOR_SCORE", 0.15))),
        ollama_url=_str("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/"),
        ollama_model=_str("OLLAMA_MODEL", "qwen2.5:3b"),
        embed_timeout_seconds=max(0.1, _float("CS_EMBED_TIMEOUT_SECONDS", 5.0)),
        alerts_enabled=_bool("CS_ALERTS_ENABLED", False),
        webhook_url=_str("CS_WEBHOOK_URL"),
        webhook_secret=_str("CS_WEBHOOK_SECRET"),
        alert_min_severity=_str("CS_ALERT_MIN_SEVERITY", "warn").lower(),
        dashboard_url=_str("CS_DASHBOARD_URL"),
    )


settings = load_settings()
