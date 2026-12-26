"""
The normal CloudSentinel brain, watching only our own agents: no simulated fleet, no Docker.
It also serves the built dashboard, so the live demo needs no npm: http://localhost:8000

An agent without a container is stopped through the SDK (tool gate and pause check).
The brain already works that way for any agent that is not in the container list.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import brain.__main__ as brain_main  # noqa: E402
from shared.contracts import ExecResult  # noqa: E402

DIST = ROOT / "dashboard" / "web" / "dist"


class NoContainers:
    """An executor with no containers to list."""

    def list_agents(self):
        return []

    def _none(self, agent_id):
        return ExecResult(False, f"{agent_id} has no container")

    pause = resume = kill = restart = _none


def with_dashboard(make_app):
    def make(*args, **kwargs):
        from fastapi import HTTPException
        from fastapi.responses import FileResponse

        app = make_app(*args, **kwargs)

        @app.get("/{path:path}", include_in_schema=False)
        def dashboard(path: str):
            if path.startswith("v1/"):
                raise HTTPException(404, "not found")
            file = (DIST / path).resolve()
            inside = DIST.resolve() in file.parents
            return FileResponse(file if inside and file.is_file() else DIST / "index.html")

        return app
    return make


if __name__ == "__main__":
    brain_main.build_executor = lambda kind, store, args: NoContainers()
    if (DIST / "index.html").exists():
        brain_main.create_app = with_dashboard(brain_main.create_app)
    sys.argv = ["brain"]
    brain_main.main()
