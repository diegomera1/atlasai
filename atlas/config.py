from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
Role = Literal["reader", "reviewer"]


class Problem(Exception):
    def __init__(self, code: str, status: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class Settings:
    data: Path
    search: str = "lexical"
    selector: str = "extractive"
    storage: str = "disk"
    models: Path = ROOT / ".local" / "models"
    model_port: int = 6513
    bridge_port: int = 6313
    daily_token_limit: int = 120_000

    def __post_init__(self) -> None:
        if self.search not in {"lexical", "hybrid", "cloud"}:
            raise ValueError("Unsupported search mode")
        if self.storage not in {"disk", "r2"} or self.selector not in {"extractive", "qwen"}:
            raise ValueError("Unsupported backend")
        if self.search == "cloud" and os.environ.get("ATLAS_ALLOW_CLOUD") != "explicitly-authorized":
            raise ValueError("Remote search disabled")

    @classmethod
    def environment(cls) -> Settings:
        return cls(
            data=Path(os.environ.get("ATLAS_DATA", ROOT / ".local" / "data")),
            search=os.environ.get("ATLAS_SEARCH", "lexical"),
            selector=os.environ.get("ATLAS_SELECTOR", "extractive"),
            storage=os.environ.get("ATLAS_STORAGE", "disk"),
            model_port=int(os.environ.get("ATLAS_MODEL_PORT", "6513")),
            bridge_port=int(os.environ.get("ATLAS_BRIDGE_PORT", "6313")),
            daily_token_limit=int(os.environ.get("ATLAS_DAILY_TOKENS", "120000")),
        )

    @property
    def db(self) -> Path:
        return self.data / "atlas.sqlite"

    def secret(self, name: str) -> str:
        value = (self.data.parent / (name + ".key")).read_text().strip()
        if len(value) < 32:
            raise Problem("local_configuration_missing", 503)
        return value
