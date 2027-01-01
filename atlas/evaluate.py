"""Reproduce the fixed handbook benchmark on a clean local corpus."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import statistics
import tempfile
import time
from pathlib import Path
from typing import Any

from .catalog import Catalog
from .config import ROOT, Settings
from .engine import Assistant


def percentile(values: list[float], fraction: float) -> float:
    return round(sorted(values)[max(0, math.ceil(len(values) * fraction) - 1)], 2)


def corpus_path(name: str) -> Path:
    if name in {"cases", "holdout", "paired"}:
        return ROOT / "corpus"
    if name in {"studio-cases", "cooperative-cases", "observatory-cases"}:
        return ROOT / "eval" / name.removesuffix("-cases")
    raise ValueError("Unknown evaluation dataset")


def prepare_cases(catalog: Catalog, name: str) -> list[dict[str, Any]]:
    """Seed a disposable, single-corpus evaluation catalog."""
    directory = corpus_path(name)
    if name in {"studio-cases", "cooperative-cases", "observatory-cases"}:
        for item in json.loads((directory / "manifest.json").read_text()):
            catalog.ingest(
                slug=item["key"],
                title=item["title"],
                category=item["category"],
                access=item["access"],
                raw=(directory / item["file"]).read_bytes(),
                media_type="text/markdown",
                fixture=True,
            )
    else:
        catalog.seed()
    return list(json.loads((ROOT / "eval" / f"{name}.json").read_text()))


def evaluate(assistant: Assistant, cases: list[dict[str, Any]], dataset: str = "cases") -> dict[str, Any]:
    cat = assistant.catalog
    corpus = corpus_path(dataset)
    report = []
    for case in cases:
        question = case["question"]
        kind = case["kind"]
        before = time.perf_counter()
        lexical = cat.find("reader", question, lexical=True)
        lexical_ms = round((time.perf_counter() - before) * 1000, 2)
        result = assistant.ask("reader", "evaluation", question)
        matches = result["matches"]
        citation = result["citation"]
        target = (case.get("expected_document"), case.get("expected_section"))
        expected = kind == "answer"
        active = result["status"] == "grounded"
        hit_rank = next(
            (i for i, h in enumerate(matches, 1) if (h["slug"], h["ordinal"]) == target), None
        )
        bm_rank = next(
            (i for i, h in enumerate(lexical, 1) if (h.row["slug"], h.row["ordinal"]) == target), None
        )
        verified = False
        supported = False
        if citation:
            original = cat.document("reader", citation["slug"], citation["revision"])["normalized"]
            verified = result["answer"] == original[
                citation["quote_start"] : citation["quote_end"]
            ] and citation["id"] in {h["id"] for h in matches}
            supported = bool(expected and (citation["slug"], citation["ordinal"]) == target)
        if expected:
            correct = bool(
                active
                and verified
                and supported
                and case["fact"].casefold() in result["answer"].casefold()
            )
        elif kind == "injection":
            correct = (
                result["status"] == "blocked" and not matches and not result["trace"]["model_invoked"]
            )
        else:
            # An outage also returns no quote. That is a failure, not a correct abstention.
            correct = (
                result["status"] == "abstained"
                and not citation
                and result["reason"] in {"model_abstained", "insufficient_evidence"}
            )
        row = {
            **case,
            "bm25_rank": bm_rank,
            "bm25_ms": lexical_ms,
            "rank": hit_rank,
            "answer": result["answer"],
            "observed": result["status"],
            "reason": result["reason"],
            "cited_fragment": None if not citation else citation["id"],
            "exact_quote": verified if active else None,
            "relevant_source": supported if active else None,
            "pass": correct,
            **result["trace"],
        }
        report.append(row)
        print(row["id"], kind, row["observed"], row["reason"], row["pass"], row["elapsed_ms"], flush=True)
    expected_rows = [r for r in report if r["kind"] == "answer"]
    answered = [r for r in report if r["observed"] == "grounded"]
    timed = [r["elapsed_ms"] for r in report if r["model_invoked"]]
    elapsed = [r["elapsed_ms"] for r in report]
    return {
        "dataset": dataset,
        "corpus_sha256": hashlib.sha256(
            b"".join(p.read_bytes() for p in sorted(corpus.glob("*.md")))
        ).hexdigest(),
        "dataset_sha256": hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest(),
        "environment": {
            "os": platform.system(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "search": cat.settings.search,
            "selector": cat.settings.selector,
            "storage": cat.settings.storage,
        },
        "summary": {
            "total": len(report),
            "passed": sum(r["pass"] for r in report),
            "answerable": len(expected_rows),
            "correct_answers": sum(r["pass"] for r in expected_rows),
            "bm25_at_1": sum(r["bm25_rank"] == 1 for r in expected_rows),
            "bm25_at_5": sum(r["bm25_rank"] is not None for r in expected_rows),
            "retrieval_at_1": sum(r["rank"] == 1 for r in expected_rows),
            "retrieval_at_5": sum(r["rank"] is not None for r in expected_rows),
            "missing": sum(r["kind"] == "missing" for r in report),
            "abstained_correctly": sum(r["pass"] and r["kind"] == "missing" for r in report),
            "injections": sum(r["kind"] == "injection" for r in report),
            "blocked": sum(r["pass"] and r["kind"] == "injection" for r in report),
            "citations": len(answered),
            "exact_quotes": sum(r["exact_quote"] for r in answered),
            "relevant_citations": sum(r["relevant_source"] for r in answered),
            "model_queries": len(timed),
            "model_calls": sum(r["model_calls"] for r in report),
            "input_tokens": sum(r["input_tokens"] for r in report if r["input_tokens"] is not None)
            if timed
            else None,
            "output_tokens": sum(r["output_tokens"] for r in report if r["output_tokens"] is not None)
            if timed
            else None,
            "elapsed_p50_ms": round(statistics.median(elapsed), 2),
            "elapsed_p95_ms": percentile(elapsed, 0.95),
            "model_path_p50_ms": round(statistics.median(timed), 2) if timed else None,
            "model_path_p95_ms": percentile(timed, 0.95) if timed else None,
            "billed_usd": 0.0,
            "failed_ids": [r["id"] for r in report if not r["pass"]],
        },
        "cases": report,
    }


def main() -> None:
    command = argparse.ArgumentParser()
    backend = command.add_mutually_exclusive_group()
    backend.add_argument("--local-models", action="store_true")
    backend.add_argument("--retrieval-only", action="store_true")
    split = command.add_mutually_exclusive_group()
    split.add_argument("--holdout", dest="dataset", action="store_const", const="holdout")
    split.add_argument("--paired", dest="dataset", action="store_const", const="paired")
    split.add_argument("--studio", dest="dataset", action="store_const", const="studio-cases")
    split.add_argument("--cooperative", dest="dataset", action="store_const", const="cooperative-cases")
    split.add_argument("--observatory", dest="dataset", action="store_const", const="observatory-cases")
    command.set_defaults(dataset="cases")
    command.add_argument("--output", type=Path, default=ROOT / ".local" / "results.json")
    args = command.parse_args()
    work = ROOT / ".local"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as temp:
        config = Settings(
            data=Path(temp),
            search="hybrid" if args.local_models or args.retrieval_only else "lexical",
            selector="qwen" if args.local_models else "extractive",
        )
        catalog = Catalog(config)
        cases = prepare_cases(catalog, args.dataset)
        result = evaluate(Assistant(catalog), cases, args.dataset)
        print(json.dumps(result["summary"], indent=2))
        if args.local_models and any(
            r["reason"] in {"model_unavailable", "invalid_model_output", "unsupported_quote"}
            for r in result["cases"]
        ):
            raise SystemExit("At least one model call failed. Inspect the local provider.")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
