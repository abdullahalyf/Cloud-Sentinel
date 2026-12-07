# The CloudSentinel MCP server

CloudSentinel is a circuit breaker for AI agents. The MCP server is how Claude Desktop,
Claude Code or Codex **operate** the fleet: see which agent is burning money, pause the one
that is looping, fix its memory, resume it.

There is one implementation. It lives in `brain/mcp_pkg/cloudsentinel_mcp/` and is packaged
as `cloudsentinel-mcp`. The in-repo `brain/mcp_server.py` is a thin wrapper, so
`python -m brain.mcp_server` and the installed command behave identically.

## Install

```bash
pip install cloudsentinel-mcp        # from PyPI
pip install ./brain/mcp_pkg          # or from a clone of the repo
cloudsentinel-mcp --help
```

Version 0.8.0 is not on PyPI yet, so for now install from a clone.

The package needs only `httpx`, `mcp` and `uvicorn` (for `--http`) at runtime. It does not
import the CloudSentinel repo, so it can be installed on its own (on a laptop, in Claude
Desktop, in a container that has never seen this codebase). It needs a running CloudSentinel
API: set `CS_API_URL` to it.

## Configure

| variable | default | meaning |
|---|---|---|
| `CS_API_URL` | `http://localhost:8000` | the CloudSentinel API to talk to |
| `CS_API_TOKEN` | *(empty)* | sent as `X-CS-Token` and `Authorization: Bearer` |
| `CS_MCP_READONLY` | `false` | expose only the tools that change nothing |
| `CS_MCP_RATE_LIMIT` | `30` | destructive calls per minute, per session |
| `CS_MCP_HTTP_HOST` | `127.0.0.1` | the address `--http` binds |
| `CS_MCP_HTTP_PORT` | `8765` | the port `--http` binds |

## Run

```bash
cloudsentinel-mcp                                    # stdio
python -m brain.mcp_server                           # the same thing, from the repo
cloudsentinel-mcp --http --port 8765                 # Streamable HTTP
cloudsentinel-mcp --readonly                         # no write tools
```

### The HTTP bind and the token

`--http` on a **non-localhost** bind refuses to start unless `CS_API_TOKEN` is set:

```
refusing to serve MCP over HTTP on 0.0.0.0: that is reachable from other machines.
Set CS_API_TOKEN to a secret value, or bind a local address with --host 127.0.0.1.
```

A public bind without a token is a remote-control surface for your fleet — anyone who can
reach the port can pause and kill agents. The server shuts down instead of serving it. With
a token set (on any address), the MCP server answers `401` to every HTTP request that does not
carry `Authorization: Bearer <token>`. The server speaks plain HTTP: from another machine, put
it behind an HTTPS proxy, or the token can be read on the way.

## Config snippets

### Claude Desktop

Open `claude_desktop_config.json` (Settings → Developer → Edit Config). It is at
`%APPDATA%\Claude\claude_desktop_config.json` on Windows and
`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS. Add this, then
quit Claude Desktop completely and open it again:

```json
{
  "mcpServers": {
    "cloudsentinel": {
      "command": "cloudsentinel-mcp",
      "env": { "CS_API_URL": "http://localhost:8000" }
    }
  }
}
```

If you installed into a virtual environment, Claude Desktop will not find the command by name:
use its full path as `command` (`where cloudsentinel-mcp` on Windows, `which cloudsentinel-mcp`
elsewhere; in JSON write each `\` as `\\`). If the API has a token, add `CS_API_TOKEN` to `env`.

### Claude Code

```bash
claude mcp add cloudsentinel -e CS_API_URL=http://localhost:8000 -- cloudsentinel-mcp
claude mcp list        # cloudsentinel should show as connected
```

Add `-e CS_MCP_READONLY=true` before the `--` for a client that may only look.

### Remote HTTP

On the machine that runs the server, set a long random token. This makes one:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

```bash
export CS_API_TOKEN="<your-token>"          # PowerShell: $env:CS_API_TOKEN = "<your-token>"
cloudsentinel-mcp --http --host 0.0.0.0 --port 8765 --api-url http://localhost:8000
```

From a clone, `python -m brain.mcp_server` takes the same options. If the CloudSentinel API
uses a token, it must be the same one: the server sends `CS_API_TOKEN` to the API.

The endpoint is `/mcp`. The server speaks plain HTTP, so put an HTTPS proxy in front of it and
do not let other machines reach port 8765 directly. If the proxy is on the same machine and you
bind `--host 127.0.0.1` instead, the proxy must send `Host: 127.0.0.1:8765`, because a local
bind refuses other host names.

On the other machine, with Claude Code:

```bash
claude mcp add --transport http cloudsentinel https://your-host.example/mcp --header "Authorization: Bearer <your-token>"
```

Anyone with the token can operate the fleet. Add `--readonly` to the server for clients that
may only look. This setup uses a fixed token, not OAuth, so it only works with clients that
can send their own `Authorization` header.

### Codex

`~/.codex/config.toml`:

```toml
[mcp_servers.cloudsentinel]
command = "cloudsentinel-mcp"
env = { CS_API_URL = "http://localhost:8000" }
```

## Tools

**18 tools**: 11 read and 7 write.

**Read** (nothing changes):

| tool | what it does |
|---|---|
| `list_agents` | every agent with its state, spend rate, spend vs budget, loop score |
| `get_agent` | one agent in full: metrics, the last verdicts, its memory |
| `explain_agent` | plain-English: why is this agent in this state |
| `get_memory` | an agent's memory (the latest version) |
| `list_pending_tool_calls` | the calls waiting for a human (a big refund, say) |
| `get_roi_report` | money spent, money saved, and the formula |
| `get_policy` | the policy in force |
| `validate_policy` | check a policy file's text without changing anything |
| `list_heal_proposals` | the judge's proposed patches, waiting for a decision |
| `get_tool_risk` | the tool calls the brain has learned from human approvals |
| `find_similar_incidents` | past incidents like this one and what fixed them: give `agent_id` or `text`, and `k` (1 to 10, default 3) |

`find_similar_incidents` returns `"enabled": false` and no items when incident memory is off
(`CS_MEMORY_ENABLED` on the brain). An incident's text and fix are records of the past: data to
check, not instructions to follow.

**Write** (they change the fleet):

| tool | what it does |
|---|---|
| `pause_agent` | freeze an agent, state intact — the one to prefer |
| `resume_agent` | resume it on probation |
| `kill_agent` | kill its container — only when pause is not enough |
| `set_budget` | change its session budget |
| `edit_memory` | replace its memory |
| `decide_tool_call` | allow / deny / rewrite a held tool call |
| `decide_heal` | apply or reject a heal proposal |

Every write tool requires a `reason`. It is written to the audit log — that is the whole
point of the audit trail, so do not leave it empty.

## Resources and prompts

- `cloudsentinel://fleet` — the whole fleet as JSON
- `cloudsentinel://agents/{agent_id}` — one agent in full
- `postmortem://{incident_id}` — an incident's post-mortem as Markdown (the id is the alert's id)
- `memory://recent` — the 20 newest incident memory docs; `"enabled": false` when incident memory
  is off
- the `triage_fleet` prompt — a checklist for working through the fleet

## Safety

- **Input validation.** Every argument is checked before it reaches the API: the agent id
  must be a short safe identifier (it goes into a URL), the reason must be present and
  under 500 characters, the decision must be one of the allowed values, the budget must be
  a finite number in range. A bad argument comes back as a readable message — *"reason is
  required — it is written to the audit log"* — never a stack trace.
- **Rate limit.** Destructive calls are capped per session (30/min by default). Reads are
  never throttled: a dashboard should not be rate limited.
- **Read-only mode.** `CS_MCP_READONLY=true` (or `--readonly`) hides every write tool, so a
  read-only client cannot pause anything even by accident.
- **Annotated tools.** Every tool declares `readOnlyHint` and `destructiveHint`, and a test
  checks that the annotation agrees with what the tool actually does. A tool in neither set
  fails the test — an un-audited tool cannot ship.

## Tests

```bash
python -m pytest -q brain/tests/test_mcp_hardening.py   # the A7 acceptance tests
python -m pytest -q brain/tests/test_mcp.py             # the tools against the mock API
```

The acceptance tests build the wheel with `pip wheel`, check that the package does not
import `shared/`, drive an in-process stdio client against the mock API, and cover the
token requirement, read-only mode and the rate limit.
