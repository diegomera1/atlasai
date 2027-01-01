"""Unit and integration cases for dimension-sensitive quotation acceptance."""

from pathlib import Path

import pytest

from atlas import providers
from atlas.catalog import Catalog
from atlas.config import Settings
from atlas.engine import Assistant
from atlas.measures import mismatch


@pytest.mark.parametrize(
    ("request_text", "evidence", "missing"),
    [
        ("How long are meeting notes kept?", "Take notes at the end of each meeting.", "duration"),
        ("¿Por cuánto tiempo guardamos un acta?", "Archive each record on Friday.", "duration"),
        ("How long are the notes retained?", "Retain the notes for 60 calendar days.", None),
        ("¿Cuánto tarda el informe?", "The report is available within two business days.", None),
        ("How long do we wait?", "Wait until the coordinator signs the form.", None),
        ("How long are the archives kept?", "Archives are kept indefinitely.", None),
        ("How long do we keep the stock reserved?", "Reserve the stock for two days.", None),
        ("What is the failure rate?", "The initial test covers ten percent of orders.", "named_rate"),
        (
            "¿Cuál es la tasa de error?",
            "Sample size is 10 percent. Record an error separately.",
            "named_rate",
        ),
        ("¿Cuál es la tasa de error?", "The error rate is two percent.", None),
        ("What is the cancellation rate?", "The cancellation rate is 4.5%.", None),
        ("¿Cuál es la tasa de conversión?", "The conversion rate dropped to 8 percent.", None),
        ("How much does the courier cost?", "The courier arrives at 14:00.", "amount"),
        ("¿Cuánto cuesta el servicio?", "The service is free of charge.", None),
        ("What time is equipment collection?", "Only the customer can collect the equipment.", "clock"),
        ("What time is the next inspection?", "The next inspection is at 18:00.", None),
        (
            "At what time is the north gate unlocked?",
            "Open the east gate at 10:00. North gate on request.",
            "clock_scope",
        ),
        ("¿A qué hora abre la oficina del oeste?", "The western office opens at noon.", None),
        ("¿A qué hora sale el tren este jueves?", "The train leaves at 14:45 on Thursdays.", None),
        ("What time does the ferry depart on Sunday?", "It leaves on Saturday at 9 am.", "clock_scope"),
        (
            "¿A qué hora llega la ruta norte el lunes?",
            "Northbound on Monday. A west bus arrives at 8 am.",
            "clock_scope",
        ),
        (
            "What time does the southern depot open on Friday?",
            "El depósito sur abre los viernes a las 9 am.",
            None,
        ),
        ("¿A qué hora empieza la reunión?", "Comienza a mediodía.", None),
        ("What colour do we use?", "Use blue ink for signatures.", None),
        ("What is the nightly room rate?", "A room costs USD 85 a night.", None),
        (
            "How long does the assessment review take?",
            "Keep the record for 30 days. Managers review it.",
            "duration",
        ),
        ("¿En qué plazo se revisa el pedido?", "A coordinator reviews the order within 48 hours.", None),
        (
            "How soon can I get a refund?",
            "File requests within five days. Refunds require approval.",
            "duration",
        ),
        ("What occupancy rate was reported?", "The occupancy rate was 80.5 percent.", None),
        (
            "¿Qué porcentaje de paneles se inspecciona?",
            "Inspect six percent of all incoming panels.",
            None,
        ),
        ("What percentage of orders are reviewed?", "Orders are reviewed in 6 days.", "ratio"),
        (
            "¿Cuánto tiempo puede permanecer un envío en el depósito?",
            "Retain each signed record for 30 days.",
            "duration",
        ),
        (
            "How long may a parcel remain in a depot?",
            "Packages may remain in the depot for 72 hours.",
            None,
        ),
    ],
)
def test_required_measurement(request_text: str, evidence: str, missing: str | None) -> None:
    assert mismatch(request_text, evidence) == missing


def test_related_quote_is_not_published_even_when_selected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalog = Catalog(Settings(tmp_path, selector="qwen"))
    catalog.ingest(
        slug="notices",
        title="Meeting records",
        category="Demo",
        access="reader",
        raw=b"Add a note about each meeting when the meeting ends. Keep the signed meeting record.",
        media_type="text/plain",
    )

    def approve_first(
        settings: Settings, question: str, options: dict[str, dict[str, str]]
    ) -> providers.Selection:
        return providers.Selection("A", options["A"]["text"], 40, 12, 2)

    monkeypatch.setattr(providers, "select", approve_first)
    answer = Assistant(catalog).ask("reader", "example", "How long do we keep the signed meeting record?")
    assert answer["trace"]["model_invoked"]
    assert answer["trace"]["input_tokens"] == 40
    assert answer["trace"]["missing_measure"] == "duration"
    assert answer["status"] == "abstained"
    assert not answer["answer"] and not answer["citation"]
    assert answer["matches"], "A reviewer can still inspect the authorized candidates"


def test_lexical_path_cannot_promote_related_text_with_no_quantity(tmp_path: Path) -> None:
    catalog = Catalog(Settings(tmp_path))
    catalog.ingest(
        slug="storage",
        title="Record storage",
        category="Demo",
        access="reader",
        raw=b"Keep the final dispatch record next to the dispatch desk.",
        media_type="text/plain",
    )
    result = Assistant(catalog).ask("reader", "example", "How long do we keep the final dispatch record?")
    assert not result["trace"]["model_invoked"]
    assert result["trace"]["missing_measure"] == "duration"
    assert result["status"] == "abstained" and result["citation"] is None
