# cloudsentinel-mcp

The CloudSentinel MCP server as a standalone package. It lets Claude Desktop, Claude Code
or Codex operate your AI-agent fleet: see which agent is burning money, pause the one that
is looping, fix its memory, and resume it.

It talks to the CloudSentinel C2 API over HTTP, so it works against a real deployment and
against the mock API in the repo's test suite.

## Install

```bash
pip install cloudsentinel-mcp      # from PyPI
pip install ./brain/mcp_pkg        # or from a clone of Cloud-Sentinel
cloudsentinel-mcp --help
```

Runtime dependencies are only `httpx`, `mcp` and `uvicorn` (for `--http`). The package does
not import the CloudSentinel repo. It needs a running CloudSentinel API (`CS_API_URL`).

## Configure

| variable | default | meaning |
|---|---|---|
| `CS_API_URL` | `http://localhost:8000` | the CloudSentinel API to talk to |
| `CS_API_TOKEN` | *(empty)* | sent as `X-CS-Token` and `Authorization: Bearer`; required for a public HTTP bind |
| `CS_MCP_READONLY` | `false` | expose only the tools that change nothing |
| `CS_MCP_RATE_LIMIT` | `30` | destructive calls per minute, per session |
| `CS_MCP_HTTP_HOST` | `127.0.0.1` | the address `--http` binds |
| `CS_MCP_HTTP_PORT` | `8765` | the port `--http` binds |

## Run

```bash
cloudsentinel-mcp                                  # stdio
cloudsentinel-mcp --http --port 8765               # Streamable HTTP
cloudsentinel-mcp --readonly                       # no write tools
cloudsentinel-mcp --api-url http://cs.internal:8000
```

`--http` on a **non-localhost** bind refuses to start unless `CS_API_TOKEN` is set. A
public bind without a token is a remote-control surface for your fleet, so the server
shuts down instead of serving it. With a token set, every HTTP request needs
`Authorization: Bearer <token>`, or the answer is `401`. The server speaks plain HTTP: from
another machine, put it behind an HTTPS proxy.

## Tools

**18 tools**: 11 read and 7 write.

**Read** — `list_agents`, `get_agent`, `explain_agent`, `get_memory`,
`list_pending_tool_calls`, `get_roi_report`, `get_policy`, `validate_policy`,
`list_heal_proposals`, `get_tool_risk`, `find_similar_incidents`.

`find_similar_incidents(agent_id | text, k=3)` returns past incidents like this one and what fixed
them. It needs incident memory on the CloudSentinel server (`CS_MEMORY_ENABLED=true`).

**Write** — `pause_agent`, `resume_agent`, `kill_agent`, `set_budget`, `edit_memory`,
`decide_tool_call`, `decide_heal`.

Every write tool requires a `reason`; it is written to the audit log.

## Resources and prompts

- `cloudsentinel://fleet` — the whole fleet as JSON
- `cloudsentinel://agents/{agent_id}` — one agent in full
- `postmortem://{incident_id}` — an incident's post-mortem as Markdown (the id is the alert's id)
- `memory://recent` — the 20 newest incident memory docs; `"enabled": false` when incident memory
  is off
- the `triage_fleet` prompt — a checklist for working through the fleet

## Connect a client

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

## Safety

- every argument is validated before it reaches the API — a bad id or a missing reason
  comes back as a readable message, not a stack trace
- destructive calls are rate limited per session; reads are never throttled
- `--readonly` hides every write tool

## License

MIT
