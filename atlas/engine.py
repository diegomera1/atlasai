from __future__ import annotations

import json
import string
import threading
import time
import uuid
from typing import Any

from . import providers
from .catalog import Catalog
from .config import Problem, Role
from .content import is_instruction
from .measures import mismatch
from .retrieval import Hit

SLOT_LIMIT = 2 * 4096  # Retrieval selection and optional evidence check.


class Assistant:
    def __init__(self, catalog: Catalog):
        self.catalog = catalog
        self.settings = catalog.settings
        self.model_lock = threading.Lock()

    def _start(self, trace_id: str, session: str, role: Role, question: str, reserve: bool) -> None:
        moment = int(time.time())
        with self.catalog.connection(write=True) as db:
            amount = SLOT_LIMIT if reserve else 0
            if amount:
                day = moment - (moment % 86400)
                usage = db.execute(
                    """SELECT COALESCE(SUM(COALESCE(input_tokens,0)+COALESCE(output_tokens,0)+reserved_tokens),0)
                   FROM traces WHERE created_at>=?""",
                    (day,),
                ).fetchone()[0]
                if usage + amount > self.settings.daily_token_limit:
                    raise Problem("daily_token_limit", 429)
            db.execute(
                """INSERT INTO traces (id,session_id,access,created_at,status,search,selector,elapsed_ms,reserved_tokens,question)
              VALUES(?,?,?,?,'pending',?,?,0,?,?)""",
                (
                    trace_id,
                    session,
                    role,
                    moment,
                    self.settings.search,
                    self.settings.selector,
                    amount,
                    question,
                ),
            )

    def ask(self, role: Role, session: str, question: str) -> dict[str, Any]:
        begin = time.perf_counter()
        question = question.strip()
        if not 3 <= len(question) <= 500:
            raise Problem("invalid_question")
        trace_id = uuid.uuid4().hex
        blocked = is_instruction(question)
        hits = [] if blocked else self.catalog.find(role, question)
        retrieval_ms = round((time.perf_counter() - begin) * 1000, 2)
        ready = bool(hits and hits[0].accepted)
        use_model = ready and self.settings.selector == "qwen"
        self._start(trace_id, session, role, "[blocked input]" if blocked else question, use_model)
        status = "blocked" if blocked else "abstained"
        reason = "instruction_detected" if blocked else "insufficient_evidence"
        input_tokens = output_tokens = None
        citation = None
        answer = ""
        executed = False
        calls = 0
        missing_measure = None
        try:
            if ready:
                shortlist = hits[:5]
                candidates = dict(zip(string.ascii_uppercase[: len(shortlist)], shortlist, strict=True))
                if use_model:
                    options = {
                        key: {"title": h.row["title"], "section": h.row["heading"], "text": h.row["body"]}
                        for key, h in candidates.items()
                    }
                    with self.model_lock:
                        executed = True
                        result = providers.select(self.settings, question, options)
                    input_tokens = result.input_tokens
                    output_tokens = result.output_tokens
                    calls = result.model_calls
                    hit = candidates.get(result.choice)
                    quote = result.quote.strip().strip('"')
                else:
                    hit = hits[0]
                    quote = hit.row["body"]
                if hit is None:
                    reason = "model_abstained"
                elif len(quote) < 8 or quote not in hit.row["body"]:
                    reason = "unsupported_quote"
                elif (missing_measure := mismatch(question, quote)) is not None:
                    reason = "insufficient_evidence"
                else:
                    citation = self._citation(role, hit, quote)
                    status = "grounded"
                    reason = "verified_excerpt"
                    answer = quote
        except Problem as exc:
            reason = exc.code
        elapsed = round((time.perf_counter() - begin) * 1000, 2)
        response = {
            "id": trace_id,
            "question": "[blocked input]" if blocked else question,
            "status": status,
            "reason": reason,
            "answer": answer,
            "citation": citation,
            "matches": [h.public() for h in hits],
            "trace": {
                "retrieval_ms": retrieval_ms,
                "elapsed_ms": elapsed,
                "search": self.settings.search,
                "selector": self.settings.selector,
                "model_invoked": executed,
                "model_calls": calls,
                "missing_measure": missing_measure,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "billed_usd": None if self.settings.search == "cloud" else 0.0,
            },
        }
        accounted = input_tokens is not None and output_tokens is not None
        # Keep the maximum reservation on ambiguous provider failures.
        held = SLOT_LIMIT if use_model and not accounted else 0
        with self.catalog.connection(write=True) as db:
            db.execute(
                """UPDATE traces SET status=?,elapsed_ms=?,input_tokens=?,output_tokens=?,reserved_tokens=?,response=?
               WHERE id=?""",
                (status, elapsed, input_tokens, output_tokens, held, json.dumps(response), trace_id),
            )
        return response

    def _citation(self, role: Role, hit: Hit, quote: str) -> dict[str, Any]:
        source = self.catalog.fragment(role, hit.row["id"])
        if source["current_revision"] != source["revision"]:
            raise Problem("stale_citation", 409)
        pos = source["body"].find(quote)
        if pos < 0:
            raise Problem("unsupported_quote")
        return {
            **source,
            "quote": quote,
            "quote_start": source["start_char"] + pos,
            "quote_end": source["start_char"] + pos + len(quote),
        }

    def recent(self, session: str, role: Role) -> list[dict[str, Any]]:
        with self.catalog.connection() as db:
            return [
                dict(r)
                for r in db.execute(
                    """SELECT id,question,status,elapsed_ms,created_at
              FROM traces WHERE session_id=? AND access=? AND status<>'pending' ORDER BY created_at DESC,rowid DESC LIMIT 12""",
                    (session, role),
                )
            ]

    def trace(self, session: str, role: Role, trace_id: str) -> dict[str, Any]:
        with self.catalog.connection() as db:
            res = db.execute(
                "SELECT response FROM traces WHERE session_id=? AND access=? AND id=?",
                (session, role, trace_id),
            ).fetchone()
            if not res or not res[0]:
                raise Problem("not_found", 404)
            return dict(json.loads(res[0]))
