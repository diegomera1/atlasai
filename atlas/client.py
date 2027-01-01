"""A local client that exercises MCP through pipes rather than direct Python calls."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from mcp import ClientSession, types
from mcp.client.stdio import StdioServerParameters, stdio_client

from .config import ROOT


@asynccontextmanager
async def connect(data: Path, *, proposal: bool = False) -> AsyncIterator[ClientSession]:
    env = {
        "ATLAS_DATA": str(data),
        "ATLAS_MCP_CAN_PROPOSE": "1" if proposal else "0",
        "ATLAS_SEARCH": os.environ.get("ATLAS_SEARCH", "lexical"),
        "ATLAS_SELECTOR": os.environ.get("ATLAS_SELECTOR", "extractive"),
        "ATLAS_STORAGE": os.environ.get("ATLAS_STORAGE", "disk"),
    }
    params = StdioServerParameters(command=sys.executable, args=["-m", "atlas.tools"], cwd=ROOT, env=env)
    async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
        await session.initialize()
        yield session


async def call(session: ClientSession, name: str, params: dict[str, Any]) -> dict[str, Any]:
    result = await session.call_tool(name, params, read_timeout_seconds=60)
    if (
        not isinstance(result, types.CallToolResult)
        or result.is_error
        or result.structured_content is None
    ):
        raise ValueError("MCP call did not return a successful structured result")
    return dict(result.structured_content)


async def demo() -> None:
    data = Path(os.environ.get("ATLAS_DATA", ROOT / ".local" / "mcp-demo"))
    async with connect(data, proposal=os.environ.get("ATLAS_MCP_CAN_PROPOSE") == "1") as session:
        names = [item.name for item in (await session.list_tools()).tools]
        answer = await call(
            session,
            "ask_handbook",
            {"question": "What is the nightly hotel reimbursement limit including taxes?"},
        )
        print(
            json.dumps({"tools": names, "answer": answer["answer"], "status": answer["status"]}, indent=2)
        )
        if answer["citation"]:
            source = await call(session, "open_citation", {"fragment_id": answer["citation"]["id"]})
            assert answer["answer"] in source["body"]
            print(
                json.dumps(
                    {
                        "document": source["title"],
                        "revision": source["revision"],
                        "section": source["heading"],
                    }
                )
            )


if __name__ == "__main__":
    asyncio.run(demo())
