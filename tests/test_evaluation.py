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
    for name, count in [
        ("paired", 32),
        ("studio-cases", 24),
        ("cooperative-cases", 24),
        ("observatory-cases", 24),
    ]:
        cat = Catalog(Settings(tmp_path / name))
        items = prepare_cases(cat, name)
        library = cat.library("reader")
        assert len(library) == (11 if name == "paired" else 6)
        assert all(x["slug"].startswith("studio-") == (name == "studio-cases") for x in library)
        assert all(x["slug"].startswith("bike-") == (name == "cooperative-cases") for x in library)
        assert all(x["slug"].startswith("sky-") == (name == "observatory-cases") for x in library)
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


def test_saved_reports_match_source_files_and_can_be_recounted() -> None:
    import hashlib
    import statistics

    from atlas.api import REPORT_LABELS
    from atlas.evaluate import percentile

    registry = {}
    for name in ("cases", "holdout", "paired", "studio-cases", "cooperative-cases", "observatory-cases"):
        questions = json.loads((ROOT / "eval" / (name + ".json")).read_text())
        registry[hashlib.sha256(json.dumps(questions, sort_keys=True).encode()).hexdigest()] = (
            name,
            questions,
        )
    for key in REPORT_LABELS:
        report = json.loads((ROOT / "eval" / (key + ".json")).read_text())
        name, questions = registry[report["dataset_sha256"]]
        corpus = (
            ROOT / "eval" / name.removesuffix("-cases") if name.endswith("-cases") else ROOT / "corpus"
        )
        raw = b"".join(p.read_bytes() for p in sorted(corpus.glob("*.md")))
        assert hashlib.sha256(raw).hexdigest() == report["corpus_sha256"]
        rows, totals = report["cases"], report["summary"]
        for label, row in zip(questions, rows, strict=True):
            assert all(row[field] == value for field, value in label.items())
            if row["pass"] and row["kind"] == "missing":
                assert row["observed"] == "abstained"
                assert row["reason"] in {"model_abstained", "insufficient_evidence"}
        assert len(rows) == totals["total"]
        assert sum(row["pass"] for row in rows) == totals["passed"]
        assert [row["id"] for row in rows if not row["pass"]] == totals["failed_ids"]
        assert sum(row["pass"] and row["kind"] == "answer" for row in rows) == totals["correct_answers"]
        assert (
            sum(row["pass"] and row["kind"] == "missing" for row in rows) == totals["abstained_correctly"]
        )
        assert sum(row["observed"] == "grounded" for row in rows) == totals["citations"]
        assert sum(row["relevant_source"] is True for row in rows) == totals["relevant_citations"]
        times = [row["elapsed_ms"] for row in rows]
        assert round(statistics.median(times), 2) == totals["elapsed_p50_ms"]
        assert percentile(times, 0.95) == totals["elapsed_p95_ms"]


def test_measurement_runs_use_consistent_labels_and_report_every_trial() -> None:
    evidence = ROOT / "eval"
    history = json.loads((evidence / "verification-selection.json").read_text())
    last = history["qualified"]["runs"]
    assert set(last) == {"cases", "holdout", "paired", "studio", "cooperative", "observatory"}
    for name, entry in last.items():
        raw = json.loads((evidence / f"{name}-verified.json").read_text())
        assert raw["summary"] == entry["summary"]
        for variant in history.values():
            other = variant["runs"].get(name)
            if other:
                for field in ("dataset_sha256", "corpus_sha256"):
                    assert other[field] == entry[field] == raw[field]
        for row in raw["cases"]:
            if row.get("missing_measure"):
                assert row["observed"] == "abstained" and not row["answer"]
                assert row["cited_fragment"] is None
    assert sum(r["summary"]["total"] for r in last.values()) == 146
