"""The verification pass must not join a subject to a nearby, unrelated value."""

from pathlib import Path
from typing import Any

import pytest

from atlas import providers
from atlas.config import Settings
from atlas.measures import measurement_support


@pytest.mark.parametrize(
    ("question", "paragraph", "kept"),
    [
        (
            "How much does express handling cost?",
            "A standard letter costs $4. Express handling is available.",
            "A standard letter costs $4.",
        ),
        (
            "¿A qué hora abre el área de juego?",
            "The cafe opens at 7:00. The play area is upstairs.",
            "The cafe opens at 7:00.",
        ),
        (
            "How long do we store the completed forms?",
            "Keep blank forms for 2 years. Send completed forms to accounts.",
            "Keep blank forms for 2 years.",
        ),
        (
            "What percentage is sampled?",
            "Check 8.5% of the stream. Report faults.",
            "Check 8.5% of the stream.",
        ),
        ("¿Cuánto cuesta el seguro?", "Insure the parcel. Ask about payment plans.", ""),
        ("Which desk receives samples?", "Office B takes samples. Use the red box.", None),
    ],
)
def test_eligible_text(question: str, paragraph: str, kept: str | None) -> None:
    assert measurement_support(question, paragraph) == kept


def test_verifier_sees_only_the_sentence_with_the_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests: list[dict[str, Any]] = []
    paragraph = "Economy seats cost EUR 10. A premium seat can be requested."

    def generate(
        settings: Settings, system: str, fields: dict[str, Any], schema: dict[str, Any]
    ) -> tuple[dict[str, Any], int, int]:
        requests.append(fields)
        if len(requests) == 1:
            return {"choice": "A", "quote": paragraph}, 50, 25
        return {"asked": "premium seat", "measured": "economy seat", "supported": "NO"}, 27, 5

    monkeypatch.setattr(providers, "_generate", generate)
    selection = providers.select(
        Settings(tmp_path),
        "How much does a premium seat cost?",
        {"A": {"title": "Premium seat booking", "section": "Booking", "text": paragraph}},
    )
    assert selection.choice == "NONE" and selection.model_calls == 2
    assert selection.input_tokens == 77 and selection.output_tokens == 30
    assert requests[1]["section"] == {
        "title": "Premium seat booking",
        "section": "Booking",
        "text": "Economy seats cost EUR 10.",
    }
