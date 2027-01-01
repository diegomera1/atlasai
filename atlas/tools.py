"""Run as a local stdio MCP server. The reader role is fixed by server code."""

from __future__ import annotations

import os
from typing import Any

from mcp.server import MCPServer

from .catalog import Catalog
from .config import Problem, Settings
from .engine import Assistant


def server(settings: Settings, allow_proposal: bool = False) -> MCPServer:
    catalog = Catalog(settings)
    catalog.seed()
    bot = Assistant(catalog)
    instance = MCPServer("AtlasAI")

    @instance.tool()
    def ask_handbook(question: str) -> dict[str, Any]:
        """Answer a question with a verifiable passage, or return a reason for abstention."""
        try:
            answer = bot.ask("reader", "mcp-reader", question)
            return {key: answer[key] for key in ("id", "status", "reason", "answer", "citation", "trace")}
        except Problem as exc:
            return {"error": exc.code}

    @instance.tool()
    def open_citation(fragment_id: str) -> dict[str, Any]:
        """Read one allowed, non-quarantined source fragment by its exact identifier."""
        try:
            return catalog.fragment("reader", fragment_id)
        except Problem as exc:
            return {"error": exc.code}

    if allow_proposal:

        @instance.tool()
        def request_review(fragment_id: str, note: str) -> dict[str, Any]:
            """Create a pending internal review proposal. This never approves, publishes or sends anything."""
            try:
                return catalog.propose("reader", "mcp-reader", fragment_id, note)
            except Problem as exc:
                return {"error": exc.code}

    return instance


if __name__ == "__main__":
    server(Settings.environment(), os.environ.get("ATLAS_MCP_CAN_PROPOSE") == "1").run(transport="stdio")
