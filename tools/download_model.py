"""Download the BGE small Chinese ONNX model through the Hugging Face mirror.

The model is not a runtime dependency of the business logic, but semantic
search needs it once.  The default target is ``models/bge-small-zh-v1.5``.
"""
from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

BASE = "https://hf-mirror.com/Xenova/bge-small-zh-v1.5/resolve/main"
FILES = [
    "config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "vocab.txt",
    "onnx/model.onnx",
]


def download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "smart-inventory-course/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        total = int(response.headers.get("Content-Length", "0"))
        written = 0
        with target.open("wb") as handle:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
                written += len(chunk)
                if total:
                    print(f"\r{target.name}: {written / 1024 / 1024:.1f}/{total / 1024 / 1024:.1f} MB",
                          end="", flush=True)
    print(f"\r{target.name}: {written / 1024 / 1024:.1f} MB done")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default=str(Path(__file__).resolve().parents[1] / "models" / "bge-small-zh-v1.5"))
    args = parser.parse_args()
    root = Path(args.target)
    try:
        for name in FILES:
            destination = root / name.replace("onnx/", "")
            if destination.exists() and destination.stat().st_size > 0:
                print(f"skip existing {destination.name}")
                continue
            download(f"{BASE}/{name}", destination)
    except Exception as exc:
        print(f"下载失败：{exc}", file=sys.stderr)
        print("也可以手动把 BGE 模型放到 models/bge-small-zh-v1.5/ 目录。", file=sys.stderr)
        return 1
    print(f"模型已准备：{root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
