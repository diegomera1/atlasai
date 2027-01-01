from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .config import ROOT, Problem, Role, Settings
from .content import extract, is_instruction, split
from .providers import MODEL, Bridge, Embedder
from .retrieval import Hit, rank

VISIBLE = "(d.access='reader' OR ?='reviewer')"


class Catalog:
    def __init__(self, settings: Settings):
        self.settings = settings
        settings.data.mkdir(parents=True, exist_ok=True)
        self.bridge = Bridge(settings)
        self.encoder = Embedder(settings) if settings.search == "hybrid" else None
        self._encode_lock = threading.Lock()
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(Path(__file__).with_name("schema.sql").read_text())

    @contextmanager
    def connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.settings.db, isolation_level=None, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            if write:
                db.commit()
        finally:
            db.close()

    def ingest(
        self,
        *,
        slug: str,
        title: str,
        category: str,
        access: Role,
        raw: bytes,
        media_type: str,
        expected_revision: int = 0,
        fixture: bool = False,
    ) -> dict[str, Any]:
        if (
            not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,47}", slug)
            or not 1 <= len(title.strip()) <= 110
            or is_instruction(title)
        ):
            raise Problem("invalid_document")
        if access not in ("reader", "reviewer") or not 1 <= len(category) <= 40:
            raise Problem("invalid_document")
        title = title.strip()
        text = extract(raw, media_type)
        blocks = split(text)
        checksum = hashlib.sha256(raw).hexdigest()
        with self.connection() as db:
            current = db.execute(
                "SELECT d.*,r.stored_in,r.sha256 FROM documents d JOIN revisions r ON d.slug=r.slug AND r.revision=d.current_revision WHERE d.slug=?",
                (slug,),
            ).fetchone()
            missing = db.execute(
                "SELECT COUNT(*) FROM fragments WHERE slug=? AND revision=? AND excluded=0 AND (embedding IS NULL OR model IS NOT ?)",
                (slug, current["current_revision"] if current else 0, MODEL),
            ).fetchone()[0]
        version = current["current_revision"] if current else 0
        if current and (
            current["access"] != access or current["title"] != title or current["category"] != category
        ):
            raise Problem("immutable_document_identity", 409)
        same = bool(current and current["sha256"] == checksum)
        if fixture and current and not same:
            # A user revision of a fixture is never replaced on boot.
            return {"slug": slug, "revision": version, "changed": False}
        if not same and version != expected_revision:
            raise Problem("revision_conflict", 409)
        if (
            same
            and not (self.encoder and missing)
            and current["stored_in"] == self.settings.storage
            and self.settings.search != "cloud"
        ):
            return {"slug": slug, "revision": version, "changed": False}
        revision = version if same else version + 1
        self.bridge.store(checksum, raw)
        visible = [chunk for chunk in blocks if not chunk.excluded]
        vectors: dict[int, bytes] = {}
        if self.encoder and visible:
            with self._encode_lock:
                encoded = self.encoder.encode(
                    [f"{title}. {chunk.heading}. {chunk.text}" for chunk in visible]
                )
            vectors = {chunk.start: v for chunk, v in zip(visible, encoded, strict=True)}
        rows = []
        remote = []
        for ordinal, chunk in enumerate(blocks, 1):
            chunk_id = hashlib.sha256(f"{slug}|{revision}|{checksum}|{ordinal}".encode()).hexdigest()[:32]
            vector = vectors.get(chunk.start)
            rows.append(
                (
                    chunk_id,
                    slug,
                    revision,
                    ordinal,
                    chunk.heading,
                    chunk.start,
                    chunk.end,
                    chunk.text,
                    int(chunk.excluded),
                    vector,
                    MODEL if vector else None,
                )
            )
            if not chunk.excluded:
                remote.append(
                    {"id": chunk_id, "access": access, "text": f"{title}. {chunk.heading}. {chunk.text}"}
                )
        if self.settings.search == "cloud":
            self.bridge.index(remote)
        with self.connection(write=True) as db:
            latest = db.execute("SELECT current_revision FROM documents WHERE slug=?", (slug,)).fetchone()
            if (latest[0] if latest else 0) != version:
                raise Problem("revision_conflict", 409)
            if not same:
                created = int(time.time())
                db.execute(
                    """INSERT INTO documents VALUES(?,?,?,?,?,?) ON CONFLICT(slug) DO UPDATE SET
                    current_revision=excluded.current_revision,updated_at=excluded.updated_at""",
                    (slug, title, category, access, revision, created),
                )
                db.execute(
                    "INSERT INTO revisions VALUES(?,?,?,?,?,?,?)",
                    (slug, revision, checksum, media_type, text, self.settings.storage, created),
                )
                db.executemany("INSERT INTO fragments VALUES(?,?,?,?,?,?,?,?,?,?,?)", rows)
            else:
                db.execute(
                    "UPDATE revisions SET stored_in=? WHERE slug=? AND revision=?",
                    (self.settings.storage, slug, revision),
                )
                if vectors:
                    db.executemany(
                        "UPDATE fragments SET embedding=?,model=? WHERE id=?",
                        [(r[9], r[10], r[0]) for r in rows if r[9] is not None],
                    )
        return {
            "slug": slug,
            "revision": revision,
            "changed": not same,
            "fragments": len(blocks),
            "excluded": len(blocks) - len(visible),
        }

    def seed(self) -> None:
        for item in json.loads((ROOT / "corpus/manifest.json").read_text()):
            self.ingest(
                slug=item["key"],
                title=item["title"],
                category=item["category"],
                access=item["access"],
                raw=(ROOT / "corpus" / item["file"]).read_bytes(),
                media_type="text/markdown",
                fixture=True,
            )

    def library(self, role: Role) -> list[dict[str, Any]]:
        with self.connection() as db:
            rows = db.execute(
                f"""SELECT d.slug,d.title,d.category,d.access,d.current_revision revision,d.updated_at,
               COUNT(f.id) fragments,SUM(f.excluded) excluded,r.stored_in,r.media_type
               FROM documents d JOIN fragments f ON f.slug=d.slug AND f.revision=d.current_revision
               JOIN revisions r ON r.slug=d.slug AND r.revision=d.current_revision
               WHERE {VISIBLE} GROUP BY d.slug ORDER BY d.category,d.title""",
                (role,),
            ).fetchall()
            return [dict(row) for row in rows]

    def document(self, role: Role, slug: str, revision: int | None = None) -> dict[str, Any]:
        with self.connection() as db:
            row = db.execute(
                f"""SELECT d.slug,d.title,d.category,d.access,d.current_revision,r.revision,r.normalized,
                 r.stored_in,r.media_type,r.sha256 FROM documents d JOIN revisions r ON r.slug=d.slug
                 WHERE {VISIBLE} AND d.slug=? AND r.revision=COALESCE(?,d.current_revision)""",
                (role, slug, revision),
            ).fetchone()
            if row is None:
                raise Problem("not_found", 404)
            parts = db.execute(
                """SELECT id,ordinal,heading,body,start_char,end_char,excluded FROM fragments
               WHERE slug=? AND revision=? ORDER BY ordinal""",
                (slug, row["revision"]),
            ).fetchall()
            return {**dict(row), "sections": [dict(p) for p in parts]}

    def fragment(self, role: Role, fragment_id: str) -> dict[str, Any]:
        with self.connection() as db:
            row = db.execute(
                f"""SELECT f.id,d.slug,d.title,f.revision,f.ordinal,f.heading,f.start_char,f.end_char,
                f.body,d.current_revision,r.normalized FROM fragments f JOIN documents d ON d.slug=f.slug
                JOIN revisions r ON r.slug=f.slug AND r.revision=f.revision
                WHERE {VISIBLE} AND f.id=? AND f.excluded=0""",
                (role, fragment_id),
            ).fetchone()
            if row is None:
                raise Problem("not_found", 404)
            data = dict(row)
            if data.pop("normalized")[row["start_char"] : row["end_char"]] != row["body"]:
                raise Problem("corrupt_evidence", 503)
            return data

    def find(self, role: Role, question: str, *, lexical: bool = False) -> list[Hit]:
        if is_instruction(question):
            return []
        with self.connection() as db:
            rows = [
                dict(row)
                for row in db.execute(
                    f"""SELECT f.*,d.title FROM fragments f
               JOIN documents d ON f.slug=d.slug AND f.revision=d.current_revision
               WHERE {VISIBLE} AND f.excluded=0 ORDER BY f.id""",
                    (role,),
                )
            ]
        query = None
        remote = None
        if self.encoder and not lexical:
            if any(r["model"] != MODEL for r in rows):
                raise Problem("missing_embeddings", 503)
            with self._encode_lock:
                query = self.encoder.encode([question], query=True)[0]
        if self.settings.search == "cloud" and not lexical:
            remote = self.bridge.search(role, question)
        return rank(question, rows, query, remote)[:5]

    def propose(self, role: Role, creator: str, fragment_id: str, note: str) -> dict[str, Any]:
        note = note.strip()
        if not 5 <= len(note) <= 600 or is_instruction(note):
            raise Problem("invalid_note")
        fragment = self.fragment(role, fragment_id)
        if fragment["revision"] != fragment["current_revision"]:
            raise Problem("stale_citation", 409)
        with self.connection(write=True) as db:
            db.execute(
                """INSERT INTO requests (id,creator,fragment_id,note,status,created_at)
              VALUES(?,?,?,?,'pending',?) ON CONFLICT(creator,fragment_id,note) DO NOTHING""",
                (uuid.uuid4().hex, creator, fragment_id, note, int(time.time())),
            )
            result = db.execute(
                """SELECT id,status FROM requests WHERE creator=? AND fragment_id=? AND note=?""",
                (creator, fragment_id, note),
            ).fetchone()
            return dict(result)

    def reviews(self, role: Role, creator: str) -> list[dict[str, Any]]:
        with self.connection() as db:
            return [
                dict(x)
                for x in db.execute(
                    f"""SELECT q.id,q.status,q.note,q.created_at,q.decided_at,f.id fragment_id,
                  f.heading,f.revision,f.ordinal,d.title,d.slug FROM requests q
                  JOIN fragments f ON q.fragment_id=f.id JOIN documents d ON d.slug=f.slug
                  WHERE {VISIBLE} AND (q.creator=? OR ?='reviewer') ORDER BY q.created_at DESC,q.rowid DESC LIMIT 100""",
                    (role, creator, role),
                )
            ]

    def decide(self, role: Role, creator: str, request_id: str, approve: bool) -> str:
        if role != "reviewer":
            raise Problem("reviewer_required", 403)
        status = "approved" if approve else "rejected"
        with self.connection(write=True) as db:
            record = db.execute(
                """SELECT q.*,d.current_revision,f.revision FROM requests q JOIN fragments f
                     ON f.id=q.fragment_id JOIN documents d ON f.slug=d.slug WHERE q.id=?""",
                (request_id,),
            ).fetchone()
            if not record:
                raise Problem("not_found", 404)
            if record["creator"] == creator:
                raise Problem("separate_reviewer_required", 403)
            if record["status"] != "pending":
                raise Problem("already_decided", 409)
            if approve and record["current_revision"] != record["revision"]:
                raise Problem("stale_citation", 409)
            db.execute(
                "UPDATE requests SET status=?,reviewed_by=?,decided_at=? WHERE id=?",
                (status, creator, int(time.time()), request_id),
            )
        return status
