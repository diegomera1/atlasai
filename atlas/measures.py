"""Conservative, bilingual quantity checks on the actual quoted bytes.

A quoted number can still describe the wrong thing. These guards check a small
set of explicit request shapes. They do not estimate semantic entailment and
never create or correct an answer.
"""

from __future__ import annotations

import re
import unicodedata


def _plain(text: str) -> str:
    return " ".join(
        "".join(
            c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)
        ).split()
    )


_NUMBER = (
    r"(?:\b\d+(?:[.,]\d+)?|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"twenty|thirty|forty|fifty|sixty|hundred|half|a|an|un|una|dos|tres|cuatro|cinco|seis|siete|"
    r"ocho|nueve|diez|once|doce|veinte|treinta|sesenta|medio|media))"
)
_DURATION_REQUEST = re.compile(
    r"\b(?:how (?:long|soon)|how much (?:advance )?(?:time|notice)|how many (?:business |working )?"
    r"(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)|"
    r"cuanto (?:tiempo|tarda|dura)|cuant[ao]s (?:segundos|minutos|horas|dias|semanas|meses|anos)|"
    r"(?:plazo|duracion) (?:de|del|se|para)|en que plazo)\b"
)
_DURATION = re.compile(
    _NUMBER + r"\s*[-– ]?\s*(?:(?:business|working|calendar|laborables?|naturales?)\s+)?"
    r"(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?|mins?|hrs?|"
    r"segundos?|minutos?|horas?|dias?|semanas?|mes(?:es)?|anos?)\b"
    r"|\b(?:until|once per|indefinitely|permanently|immediately|same day|overnight|"
    r"hasta que|indefinidamente|permanentemente|inmediatamente|mismo dia)\b"
)
_MONEY_REQUEST = re.compile(
    r"\b(?:cost of|how much (?:does|do|must) .{0,90}?(?:pay|cost|charge)|"
    r"(?:price|fee|cost|fine|tuition) (?:of|for|per|is)|"
    r"cuanto (?:cuesta|cuestan|se cobra|debe pagar|pago)|(?:precio|tarifa|costo) (?:de|del|por|tiene))\b"
)
_MONEY = re.compile(
    r"[$€£¥]\s*\d|\b(?:usd|eur|gbp|dollars?|dolares?|euros?|no charge|no cost|free of charge|"
    r"sin costo|sin cargo|gratis|gratuito|free)\b"
)
_CLOCK_REQUEST = re.compile(r"\b(?:at what time|what time (?:is|do|does|will)|a que hora)\b")
_CLOCK = re.compile(r"\b(?:\d{1,2}:\d{2}|\d{1,2}\s*(?:am|pm)|midnight|noon|mediodia|medianoche)\b")
# A shared paragraph can list several sites or days of operation. A clock
# value is useful only if the same statement covers explicit qualifiers.
_CLOCK_SCOPE = tuple(
    re.compile(r"\b(?:" + choice + r")\b")
    for choice in (
        "north(?:ern)?|norte|septentrional",
        "south(?:ern)?|sur|meridional",
        "east(?:ern)?|oriental|al este|del este|lado este",
        "west(?:ern)?|occidental|oeste",
        "monday[s]?|lunes",
        "tuesday[s]?|martes",
        "wednesday[s]?|miercoles",
        "thursday[s]?|jueves",
        "friday[s]?|viernes",
        "saturday[s]?|sabados?",
        "sunday[s]?|domingos?",
    )
)
_RATIO_REQUEST = re.compile(
    r"\b(?:what (?:fraction|proportion|percentage|percent)|que (?:porcentaje|proporcion|fraccion))\b"
)
_RATE_PATTERN = re.compile(r"\b([a-z]+)\s+rate\b|\b(?:tasa|indice)\s+de\s+([a-z]+)\b")
_RATIO = re.compile(_NUMBER + r"\s*(?:%|percent\b|por ciento\b|per\s+\d+|de cada\s+\d+)")
_GENERIC = {
    "a",
    "the",
    "which",
    "what",
    "our",
    "this",
    "that",
    "minimum",
    "maximum",
    "current",
    "higher",
    "hourly",
    "daily",
    "flat",
    "nightly",
    "hotel",
    "room",
    "users",
    "usuarios",
    "los",
    "las",
    "un",
    "una",
}
# Translate common metric names once at the boundary. Unknown names are compared
# conservatively after accent normalization. No fixture IDs or answers are used.
_ALIASES = {
    "failure": "failure",
    "failures": "failure",
    "fallos": "failure",
    "fallo": "failure",
    "falla": "failure",
    "errores": "error",
    "errors": "error",
    "renovacion": "renewal",
    "renovaciones": "renewal",
    "cancelacion": "cancellation",
    "cancelaciones": "cancellation",
    "resolucion": "resolution",
    "respuesta": "response",
    "respuestas": "response",
    "rechazo": "rejection",
    "exito": "success",
    "retencion": "retention",
    "aprobacion": "approval",
    "perdida": "loss",
    "crecimiento": "growth",
    "devolucion": "return",
    "rotacion": "turnover",
    "ocupacion": "occupancy",
    "utilizacion": "utilization",
    "defectos": "defect",
    "descuento": "discount",
    "averias": "breakdown",
}


def _metric_key(term: str) -> str:
    return _ALIASES.get(term, term)


# Timing must qualify the requested activity when it can be identified. A
# retention period is not a deadline for reviewing or responding to a record.
_ACTIVITIES = (
    re.compile(
        r"\b(?:remain\w*|stay\w*|wait\w*|await\w*|unclaimed|pickup|pick up|permanec\w*|quedar\w*|espera\w*|recog\w*)\b"
    ),
    re.compile(r"\b(?:review\w*|revis\w*|audit\w*|inspect\w*|inspecc\w*)\b"),
    re.compile(
        r"\b(?:retain\w*|retention|preserv\w*|archive\w*|keep|kept|hold|held|reserv\w*|conserv\w*|guard\w*|retenc\w*)\b"
    ),
    re.compile(r"\b(?:refund\w*|reembols\w*)\b"),
    re.compile(r"\b(?:respond\w*|repl(?:y|ies|ied)|response\w*|respuesta\w*|acknowledg\w*)\b"),
)


def _has_duration(question: str, statements: list[str]) -> bool:
    supported = [line for line in statements if _DURATION.search(line)]
    if not supported:
        return False
    # Prefer the action actually asked about over secondary verbs in the question.
    found = [
        (match.start(), index)
        for index, pattern in enumerate(_ACTIVITIES)
        if (match := pattern.search(question))
    ]
    activity = _ACTIVITIES[min(found)[1]] if found else None
    if activity is None:
        return True
    return any(activity.search(line) for line in supported)


def mismatch(question: str, quote: str) -> str | None:
    """Return an unsupported measurement category, or None for no detected mismatch."""
    request, evidence = _plain(question), _plain(quote)
    clauses = re.split(r"[;!?]|\.(?=\s|$)", evidence)
    if _DURATION_REQUEST.search(request) and not _has_duration(request, clauses):
        return "duration"
    if _MONEY_REQUEST.search(request) and not _MONEY.search(evidence):
        return "amount"
    if _CLOCK_REQUEST.search(request):
        times = [statement for statement in clauses if _CLOCK.search(statement)]
        if not times:
            return "clock"
        scope = [cue for cue in _CLOCK_SCOPE if cue.search(request)]
        if scope and not any(all(cue.search(statement) for cue in scope) for statement in times):
            return "clock_scope"
    if _RATIO_REQUEST.search(request) and not _RATIO.search(evidence):
        return "ratio"
    for match in _RATE_PATTERN.finditer(request):
        term = _metric_key(match[1] or match[2])
        if term in _GENERIC:
            continue
        # A policy may contain several sentences, each about a different measure.
        # A matching word elsewhere in the paragraph is not sufficient.
        if not any(
            _RATIO.search(s) and term in {_metric_key(w) for w in re.findall("[a-z]+", s)}
            for s in clauses
        ):
            return "named_rate"
    return None


def measurement_support(question: str, source: str) -> str | None:
    """Limit the verifier to statements bearing the requested type of value.

    None means the normal section verifier should be used. An empty string
    means no statement carries the requested measurement. This is a filter,
    never a source of text for an answer or a way to combine facts.
    """
    request = _plain(question)
    tests = (
        (_DURATION_REQUEST, _DURATION),
        (_CLOCK_REQUEST, _CLOCK),
        (_MONEY_REQUEST, _MONEY),
        (_RATIO_REQUEST, _RATIO),
    )
    checks = [value for cue, value in tests if cue.search(request)]
    if not checks:
        return None
    statements = re.split(r"(?<=[.!?;])\s+", source)
    return " ".join(
        statement for statement in statements if all(check.search(_plain(statement)) for check in checks)
    )
