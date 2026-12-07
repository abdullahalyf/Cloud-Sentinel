# Tooling & IDE disclosure (submission section 6)

| Person | IDE / assistant | Rules / memory files |
|---|---|---|
| Alif | Codex Cloud | `AGENTS.md` |
| Taseen | Google Antigravity | `AGENTS.md`, `.agents/rules/cloudsentinel.md` |
| Tamjid | Claude Code (VS Code extension and `claude` CLI) with Claude Sonnet 5.5 and Claude Opus 5.5 | `AGENTS.md` |
| Fojle | Codex desktop app, with the GitHub connector (PRs and issues) and Supabase MCP (his own `cloudsentinel-staging` project) | `AGENTS.md` |
| Orin | Codex | `AGENTS.md` |

MCP: CloudSentinel **exposes** an MCP server, the `cloudsentinel-mcp` package (`brain/mcp_pkg/`, 18 tools, 11 in read-only mode; install steps in `brain/MCP.md`). Tamjid used it as a client from Claude Code over stdio and over Streamable HTTP with a bearer token (`CS_API_TOKEN`), and from a small Python MCP client in the tests. Claude Desktop install steps are documented but were not tested.
Models called at runtime: Claude Haiku 5.5 (judge), optional Gemini 3.8 Flash (`gemini-3.8-flash`), optional local Ollama models. Local models measured for the judge eval (TM-1/TM-3): qwen2.5:3b, llama3.2:3b, qwen2.5:7b via Ollama. The OpenAI-compatible judge (TM-2) is supported but no cloud model was benchmarked. Data: synthetic only.

## Alif’s dashboard work

- Codex Cloud produced the design prototype, dashboard polish, final-round assets and rehearsal evidence.
- Playwright drove headless Chromium for interaction checks, viewport captures and slide and video frames. axe ran the accessibility checks through Playwright.
- Pillow generated review contact sheets. FFmpeg encoded and validated the video clips.
- For the final polish, FontTools outlined the Geist wordmark, CairoSVG and Pillow exported raster icons, and Tesseract checked the historical screenshot for the removed value. Chromium also checked the browser assets and manifests.
