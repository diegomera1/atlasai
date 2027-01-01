from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Any

import numpy as np

STOP = set(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "before",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "give",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "its",
        "many",
        "may",
        "my",
        "of",
        "on",
        "or",
        "our",
        "per",
        "should",
        "that",
        "the",
        "their",
        "then",
        "there",
        "they",
        "this",
        "to",
        "us",
        "was",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "with",
        "would",
        "you",
        "your",
        "about",
        "after",
        "el",
        "la",
        "los",
        "las",
        "para",
        "se",
        "un",
        "una",
        "es",
        "del",
        "de",
        "en",
        "por",
        "y",
        "a",
        "que",
        "cuanto",
        "cuantos",
        "como",
        "cual",
        "cuando",
        "las",
        "puedo",
        "su",
        "al",
        "una",
        "unos",
        "hay",
        "que",
        "from",
        "me",
        "my",
    ]
)


def terms(text: str) -> list[str]:
    clean = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return [word for word in re.findall(r"[a-z0-9]+", clean) if word not in STOP and len(word) > 1]


@dataclass(frozen=True)
class Hit:
    row: dict[str, Any]
    bm25: float
    cosine: float | None
    coverage: float
    score: float

    @property
    def accepted(self) -> bool:
        if self.cosine is None:
            return self.bm25 > 0 and self.coverage >= 0.45
        return self.cosine >= 0.78 or (self.coverage >= 0.3 and self.bm25 > 0 and self.cosine >= 0.7)

    def public(self) -> dict[str, Any]:
        return {
            "id": self.row["id"],
            "slug": self.row["slug"],
            "revision": self.row["revision"],
            "ordinal": self.row["ordinal"],
            "heading": self.row["heading"],
            "title": self.row["title"],
            "body": self.row["body"],
            "start_char": self.row["start_char"],
            "end_char": self.row["end_char"],
            "bm25": round(self.bm25, 4),
            "cosine": None if self.cosine is None else round(self.cosine, 5),
            "score": round(self.score, 5),
        }


def rank(
    question: str,
    rows: list[dict[str, Any]],
    query: bytes | None = None,
    cloud: dict[str, float] | None = None,
) -> list[Hit]:
    """Blend normalized BM25, lexical query coverage and cosine. Raw scores are not probabilities."""
    if not rows:
        return []
    q = set(terms(question))
    bags = [Counter(terms(r["title"] + " " + r["heading"] + " " + r["body"])) for r in rows]
    df = Counter(token for bag in bags for token in bag)
    avg = max(1, sum(sum(bag.values()) for bag in bags) / len(rows))
    vector = np.frombuffer(query, dtype="<f4") if query is not None else None
    hits = []
    for bag, row in zip(bags, rows, strict=True):
        length = sum(bag.values())
        k1, b = 1.45, 0.75
        weight = 0.0
        for token in sorted(q):
            freq = bag[token]
            inverse = math.log(1 + (len(rows) - df[token] + 0.5) / (df[token] + 0.5))
            weight += inverse * freq * (k1 + 1) / (freq + k1 * (1 - b + b * length / avg))
        overlap = len(q.intersection(bag)) / max(1, len(q))
        similarity = None
        if vector is not None and row.get("embedding"):
            similarity = float(np.dot(vector, np.frombuffer(row["embedding"], dtype="<f4")))
        elif cloud is not None:
            similarity = cloud.get(row["id"], 0.0)
        normalized = weight / (weight + 6)
        score = (
            0.70 * similarity + 0.18 * normalized + 0.12 * overlap if similarity is not None else weight
        )
        if score > 0:
            hits.append(Hit(row, weight, similarity, overlap, score))
    return sorted(hits, key=lambda h: (-h.score, h.row["id"]))
