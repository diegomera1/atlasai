"""Start only the selected local components and shut them down with the parent."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import FrameType

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def private_text(path: Path, contents: str) -> None:
    try:
        file = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return
    with os.fdopen(file, "w") as out:
        out.write(contents)


@contextmanager
def component(name: str, command: list[str], folder: Path, url: str, check: str) -> Iterator[None]:
    env = {**os.environ, "WRANGLER_HIDE_BANNER": "true", "WRANGLER_SEND_METRICS": "false"}
    with (folder / f"{name}.log").open("w") as log:
        child = subprocess.Popen(
            command, cwd=ROOT, stdout=log, stderr=log, env=env, start_new_session=True
        )
        try:
            with httpx.Client(timeout=1, trust_env=False) as client:
                for _ in range(300):
                    if child.poll() is not None:
                        raise RuntimeError(f"{name} stopped. Inspect {log.name}")
                    try:
                        response = client.get(url)
                        if response.status_code == 200 and check in response.text:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.2)
                else:
                    raise RuntimeError(f"Timeout waiting for {name}. Inspect {log.name}")
            yield
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()


def model_command(folder: Path, port: int, model: str) -> list[str]:
    runtime = shutil.which("llama-server")
    if not runtime:
        raise RuntimeError("Install llama.cpp with llama-server or use the default lexical mode.")
    name = "Qwen3-4B-Q4_K_M.gguf" if model == "large" else "Qwen3-1.7B-Q8_0.gguf"
    file = ROOT / ".local/models" / name
    if not file.is_file():
        raise RuntimeError("Download and verify the selected model first.")
    private_text(folder / "model.key", secrets.token_urlsafe(36))
    return [
        runtime,
        "-m",
        str(file),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--alias",
        "atlas-qwen",
        "--offline",
        "--no-ui",
        "--cors-origins",
        "localhost",
        "--api-key-file",
        str(folder / "model.key"),
        "-t",
        "4",
        "-c",
        "4096",
        "--parallel",
        "1",
        "--reasoning",
        "off",
        "--no-warmup",
    ]


def stop(_number: int, _frame: FrameType | None) -> None:
    # Uvicorn restores and re-raises SIGTERM on shutdown. Unwind ExitStack
    # so the Worker and inference subprocesses cannot outlive the session.
    raise SystemExit(0)


def main() -> None:
    signal.signal(signal.SIGTERM, stop)
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-models", action="store_true")
    parser.add_argument("--model", choices=["large", "small"], default="large")
    parser.add_argument(
        "--disk",
        action="store_true",
        help="Use a private filesystem object store instead of the R2 binding",
    )
    parser.add_argument(
        "--test", action="store_true", help="Start on isolated browser-test ports with ephemeral data"
    )
    parser.add_argument("--evaluate", action="store_true")
    split = parser.add_mutually_exclusive_group()
    for name in ("holdout", "paired", "studio", "cooperative", "observatory"):
        split.add_argument(f"--{name}", dest="split", action="store_const", const=f"--{name}")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    base = ROOT / ".local"
    base.mkdir(exist_ok=True)
    os.environ.update(
        {
            "ATLAS_MODEL_PORT": "6513",
            "ATLAS_BRIDGE_PORT": "6414" if args.test else "6313",
            "ATLAS_SELECTOR": "qwen" if args.local_models else "extractive",
            "ATLAS_SEARCH": "hybrid" if args.local_models else "lexical",
            "ATLAS_STORAGE": "disk" if args.disk else "r2",
        }
    )
    with ExitStack() as stack:
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=base))) if args.test else base
        os.environ["ATLAS_DATA"] = str(folder / ("hybrid" if args.local_models else "baseline"))
        if args.local_models:
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/fetch_models.py"),
                    "--model",
                    args.model,
                    "--verify-only",
                ],
                check=True,
            )
            stack.enter_context(
                component(
                    "model",
                    model_command(folder, 6513, args.model),
                    folder,
                    "http://127.0.0.1:6513/health",
                    "ok",
                )
            )
        if args.evaluate:
            cmd = [sys.executable, "-m", "atlas.evaluate"]
            if args.local_models:
                cmd.append("--local-models")
            if args.split:
                cmd.append(args.split)
            if args.output:
                cmd.extend(["--output", str(args.output.resolve())])
            subprocess.run(cmd, cwd=ROOT, check=True)
            return
        if not args.disk:
            private_text(folder / "bridge.key", secrets.token_urlsafe(36))
            private_text(
                folder / "bridge.env",
                "BRIDGE_SECRET=" + (folder / "bridge.key").read_text().strip() + "\n",
            )
            port = os.environ["ATLAS_BRIDGE_PORT"]
            command = [
                str(ROOT / "node_modules/.bin/wrangler"),
                "dev",
                "--local",
                "--persist-to",
                str(folder / "objects"),
                "--ip",
                "127.0.0.1",
                "--port",
                port,
                "--inspector-port",
                "9513" if args.test else "9413",
                "--env-file",
                str(folder / "bridge.env"),
                "--no-show-interactive-dev-session",
            ]
            stack.enter_context(
                component("worker", command, folder, f"http://127.0.0.1:{port}/health", "atlasai-objects")
            )
        import uvicorn

        from atlas.api import create_app

        app = create_app()
        print(
            json.dumps({"search": os.environ["ATLAS_SEARCH"], "storage": os.environ["ATLAS_STORAGE"]}),
            flush=True,
        )
        uvicorn.run(
            app, host="127.0.0.1", port=6413 if args.test else 6213, access_log=False, proxy_headers=False
        )


if __name__ == "__main__":
    main()
