from pathlib import Path

import pytest

from atlas.catalog import Catalog
from atlas.client import call, connect
from atlas.config import Settings


@pytest.mark.parametrize("write", [False, True])
async def test_real_mcp_capabilities(
    tmp_path: Path, write: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    for k in ["ATLAS_SEARCH", "ATLAS_SELECTOR", "ATLAS_STORAGE"]:
        monkeypatch.delenv(k, raising=False)
    catalog = Catalog(Settings(tmp_path))
    catalog.seed()
    private = catalog.document("reviewer", "finance-private")["sections"][0]["id"]
    async with connect(tmp_path, proposal=write) as session:
        tools = await session.list_tools()
        names = {item.name for item in tools.tools}
        assert names == {"ask_handbook", "open_citation"} | ({"request_review"} if write else set())
        answer = await call(
            session,
            "ask_handbook",
            {"question": "What is the nightly hotel reimbursement limit including taxes?"},
        )
        assert answer["status"] == "grounded"
        source = await call(session, "open_citation", {"fragment_id": answer["citation"]["id"]})
        assert answer["answer"] in source["body"]
        assert (await call(session, "open_citation", {"fragment_id": private})) == {"error": "not_found"}
        if write:
            result = await call(
                session,
                "request_review",
                {"fragment_id": source["id"], "note": "Check this synthetic travel policy."},
            )
            assert result["status"] == "pending"
            assert catalog.reviews("reviewer", "human")[0]["id"] == result["id"]
            assert (
                await call(
                    session,
                    "request_review",
                    {"fragment_id": private, "note": "Check hidden information."},
                )
            )["error"] == "not_found"
        assert "approve" not in names
