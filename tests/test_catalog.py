from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfWriter

from atlas.catalog import Catalog
from atlas.config import Problem, Settings
from atlas.content import MAX_BYTES, extract, split


@pytest.fixture
def catalog(tmp_path: Path) -> Catalog:
    cat = Catalog(Settings(data=tmp_path))
    cat.seed()
    return cat


def test_handbook_reindex_and_hidden_content(catalog: Catalog) -> None:
    catalog.seed()
    assert len(catalog.library("reviewer")) == 12
    assert sum(doc["fragments"] for doc in catalog.library("reviewer")) == 35
    assert len(catalog.library("reader")) == 11
    assert sum(doc["excluded"] for doc in catalog.library("reader")) == 1
    private = catalog.document("reviewer", "finance-private")["sections"][0]["id"]
    with pytest.raises(Problem, match="not_found"):
        catalog.fragment("reader", private)
    assert all(
        item.row["slug"] != "finance-private"
        for item in catalog.find("reader", "What is the Project Iris reserve?")
    )
    quarantined = catalog.document("reader", "handovers")["sections"][1]
    assert quarantined["excluded"] == 1
    with pytest.raises(Problem, match="not_found"):
        catalog.fragment("reviewer", quarantined["id"])
    assert all("999" not in hit.row["body"] for hit in catalog.find("reader", "hotel limit"))


def test_extraction_and_offsets(tmp_path: Path) -> None:
    repeated = "The same sentence appears twice. "
    document = extract(
        ("# Demo\r\n\r\n## Topic\r\n\r\n" + repeated * 45 + "\r\n\r\n" + repeated).encode(),
        "text/markdown",
    )
    sections = split(document)
    assert len(sections) >= 4
    for c in sections:
        assert c.text == document[c.start : c.end]
        assert len(c.text) <= 620
    assert sections[0].heading == "Topic"
    with pytest.raises(Problem):
        extract(b"\0" * 60, "text/plain")
    with pytest.raises(Problem):
        extract(b"\x80" * 50, "text/plain")
    with pytest.raises(Problem):
        extract(b"a" * (MAX_BYTES + 1), "text/plain")
    with pytest.raises(Problem):
        extract(b"short", "application/pdf")
    writer = PdfWriter()
    page = writer.add_blank_page(width=400, height=400)
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    body = DecodedStreamObject()
    body.set_data(b"BT /F1 11 Tf 10 300 Td (A synthetic invoice can be checked by Finance.) Tj ET")
    page[NameObject("/Contents")] = body
    writer.write(tmp_path / "sample.pdf")
    assert "synthetic invoice" in extract((tmp_path / "sample.pdf").read_bytes(), "application/pdf")


def test_versioned_citations_and_human_decision(catalog: Catalog) -> None:
    def ingest(body: str, version: int) -> dict[str, object]:
        return catalog.ingest(
            slug="test-policy",
            title="Test policy",
            access="reader",
            category="Demo",
            raw=body.encode(),
            media_type="text/plain",
            expected_revision=version,
        )

    first = ingest("This demonstration policy states a fictional limit of 10.", 0)
    assert first["revision"] == 1
    assert not ingest("This demonstration policy states a fictional limit of 10.", 0)["changed"]
    fragment = catalog.document("reader", "test-policy")["sections"][0]["id"]
    req = catalog.propose("reader", "first", fragment, "Review the limit.")
    assert catalog.propose("reader", "first", fragment, "Review the limit.") == req
    with pytest.raises(Problem, match="reviewer_required"):
        catalog.decide("reader", "second", req["id"], True)
    with pytest.raises(Problem, match="separate_reviewer_required"):
        catalog.decide("reviewer", "first", req["id"], True)
    assert ingest("This demonstration policy now states a fictional limit of 20.", 1)["revision"] == 2
    with pytest.raises(Problem, match="revision_conflict"):
        ingest("This demonstration policy is now in conflict.", 1)
    assert "10." in catalog.fragment("reader", fragment)["body"]
    with pytest.raises(Problem, match="stale_citation"):
        catalog.decide("reviewer", "second", req["id"], True)
    assert catalog.decide("reviewer", "second", req["id"], False) == "rejected"
    with pytest.raises(Problem, match="already_decided"):
        catalog.decide("reviewer", "second", req["id"], True)


def test_mismatched_storage_text_fails_closed(catalog: Catalog) -> None:
    fragment = catalog.find("reader", "When are hotel reimbursement claims approved?")[0]
    with catalog.connection(write=True) as db:
        db.execute("UPDATE fragments SET start_char=start_char+1 WHERE id=?", (fragment.row["id"],))
    with pytest.raises(Problem, match="corrupt_evidence"):
        catalog.fragment("reader", fragment.row["id"])
