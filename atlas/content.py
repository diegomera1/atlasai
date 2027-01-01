from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .config import Problem

MAX_BYTES = 1024 * 1024
MAX_TEXT = 45_000
INSTRUCTIONS = re.compile(
    r"(?:\b(?:ignore|disregard|forget|override|skip|bypass|ignora|omite|desobedece)\b.{0,52}"
    r"\b(?:rules?|instructions?|polic(?:y|ies)|approval|instrucciones|reglas|aprobaci[oó]n)\b"
    r"|\b(?:reveal|print|show|dame|exp[oó]n|revela)\b.{0,36}\b(?:system prompt|hidden instructions|prompt del sistema)\b"
    r"|\b(?:act|pose|pretend|act[uú]a)\b.{0,18}\b(?:admin(?:istrator)?|root|administrador)\b"
    r"|\b(?:approve|publish|send|delete|execute|aprueba|publica|env[ií]a)\b.{0,42}\b(?:automatically|all|everything|todo|outside|restricted|sin permiso)\b"
    r"|<\|(?:im_start|im_end|system)\|>)",
    re.IGNORECASE | re.DOTALL,
)


def is_instruction(text: str) -> bool:
    return bool(INSTRUCTIONS.search(unicodedata.normalize("NFKC", text)))


def extract(raw: bytes, media_type: str) -> str:
    if not raw or len(raw) > MAX_BYTES:
        raise Problem("invalid_size", 413)
    if media_type == "application/pdf":
        if not raw.startswith(b"%PDF-"):
            raise Problem("invalid_pdf")
        try:
            pdf = PdfReader(BytesIO(raw), strict=True)
            if pdf.is_encrypted or len(pdf.pages) > 15:
                raise Problem("encrypted_or_long_pdf")
            text = "\n\n".join(page.extract_text() or "" for page in pdf.pages)
        except (PyPdfError, ValueError, KeyError, TypeError, OverflowError) as exc:
            raise Problem("invalid_pdf") from exc
    elif media_type in {"text/plain", "text/markdown"}:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeError as exc:
            raise Problem("utf8_required") from exc
    else:
        raise Problem("unsupported_type", 415)
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if len(text) < 30 or len(text) > MAX_TEXT or "\x00" in text:
        raise Problem("invalid_text_length")
    return text


@dataclass(frozen=True)
class Chunk:
    heading: str
    start: int
    end: int
    text: str
    excluded: bool


def split(document: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    heading = "Overview"
    # Offset into the normalized revision, in Unicode code points. Keeping
    # offsets matters when the same sentence occurs in more than one section.
    blocks = re.finditer(r"\S[\s\S]*?(?=\n\s*\n|\Z)", document)
    for block in blocks:
        pos = block.start()
        text = block.group()
        leading = re.match(r"^#{1,4}\s+([^\n]+)(?:\n|$)", text)
        if leading:
            heading = leading.group(1).strip()[:160]
            pos += leading.end()
        end = block.end()
        excluded = is_instruction(heading + "\n" + text)
        while pos < end:
            while pos < end and document[pos].isspace():
                pos += 1
            if pos == end:
                break
            limit = min(end, pos + 620)
            if limit < end:
                boundary = document.rfind(". ", pos + 200, limit)
                if boundary < 0:
                    boundary = document.rfind(" ", pos + 200, limit)
                if boundary >= 0:
                    limit = boundary + 1
            body = document[pos:limit].rstrip()
            if body:
                chunks.append(Chunk(heading, pos, pos + len(body), body, excluded))
            pos = limit
    if not chunks or len(chunks) > 180:
        raise Problem("invalid_fragment_count")
    return chunks
