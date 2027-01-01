"""Fetch optional pinned public model files. No authentication, telemetry, or remote inference."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[1] / ".local" / "models"
E5 = "intfloat/multilingual-e5-small/resolve/614241f622f53c4eeff9890bdc4f31cfecc418b3"
QWEN = "Qwen/Qwen3-1.7B-GGUF/resolve/90862c4b9d2787eaed51d12237eafdfe7c5f6077"
LARGE = "Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b"
FILES = [
    (
        E5,
        "onnx/model.onnx",
        470268510,
        "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665",
    ),
    (E5, "tokenizer.json", 17082730, "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"),
    (
        QWEN,
        "Qwen3-1.7B-Q8_0.gguf",
        1834426016,
        "061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a",
    ),
    (
        LARGE,
        "Qwen3-4B-Q4_K_M.gguf",
        2497280256,
        "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5",
    ),
]


def verified(path: Path, size: int, expected: str) -> bool:
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest() == expected


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--embeddings-only", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--model", choices=["small", "large"], default="large")
    args = parser.parse_args()
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for base, remote, size, expected in FILES:
        if base != E5 and (args.embeddings_only or base != (QWEN if args.model == "small" else LARGE)):
            continue
        target = MODEL_DIR / Path(remote).name
        if not verified(target, size, expected):
            if args.verify_only:
                raise SystemExit(f"Missing or invalid model file: {target.name}")
            temp = target.with_suffix(target.suffix + ".part")
            print(f"Downloading {target.name} ({size:,} bytes)", flush=True)
            subprocess.run(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--location",
                    "--retry",
                    "3",
                    "--max-time",
                    "2400",
                    "--continue-at",
                    "-",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    f"https://huggingface.co/{base}/{remote}",
                    "-o",
                    str(temp),
                ],
                check=True,
            )
            if not verified(temp, size, expected):
                raise SystemExit(f"Integrity check failed for {target.name}")
            temp.replace(target)
        print(f"Verified {target.name}", flush=True)


if __name__ == "__main__":
    main()
