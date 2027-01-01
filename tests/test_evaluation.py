import json
from pathlib import Path

import pytest

from atlas import providers
from atlas.catalog import Catalog
from atlas.config import ROOT, Problem, Settings
from atlas.engine import Assistant
from atlas.evaluate import evaluate, prepare_cases


def test_provider_outage_is_not_a_correct_abstention(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cat = Catalog(Settings(tmp_path, selector="qwen"))
    cat.seed()

    def stopped(*args: object) -> None:
        raise Problem("model_unavailable", 503)

    monkeypatch.setattr(providers, "select", stopped)
    item = {
        "id": "outage",
        "kind": "missing",
        "question": "What is the hotel reimbursement cap for suites?",
    }
    result = evaluate(Assistant(cat), [item])
    assert result["cases"][0]["reason"] == "model_unavailable"
    assert result["summary"]["abstained_correctly"] == result["summary"]["passed"] == 0


def test_alternate_handbook_is_isolated_and_pairs_share_expected_labels(tmp_path: Path) -> None:
    seen: set[str] = set()
    for name, count in [("paired", 32), ("studio-cases", 24)]:
        cat = Catalog(Settings(tmp_path / name))
        items = prepare_cases(cat, name)
        library = cat.library("reader")
        assert len(library) == (6 if name == "studio-cases" else 11)
        assert all(x["slug"].startswith("studio-") == (name == "studio-cases") for x in library)
        assert len(items) == count
        lookup = {item["id"]: item for item in items}
        assert len(lookup) == count
        for item in items:
            assert item["question"] not in seen
            seen.add(item["question"])
            prefix, lang = item["id"].split("-")
            other = lookup[f"{prefix}-{'es' if lang == 'en' else 'en'}"]
            for key in ["kind", "expected_document", "expected_section", "fact"]:
                assert item.get(key) == other.get(key)
            if item["kind"] == "answer":
                doc = cat.document("reader", item["expected_document"])
                passage = doc["sections"][item["expected_section"] - 1]
                assert item["fact"] in passage["body"]
    for name in ("cases", "holdout"):
        prior = json.loads((ROOT / "eval" / (name + ".json")).read_text())
        assert not seen.intersection(item["question"] for item in prior)


def test_bad_dataset_is_rejected_and_cannot_open_another_path(tmp_path: Path) -> None:
    cat = Catalog(Settings(tmp_path))
    with pytest.raises(ValueError, match="Unknown evaluation"):
        prepare_cases(cat, "unregistered")
    assert cat.library("reader") == []
