"""Shared helpers for the SeekDB experiment 3 reproduction.

The course guide uses sentence-transformers/torch.  This project uses the same
BGE-small-zh-v1.5 model through ONNX Runtime so the lab fits the offline course
environment (no 2 GB torch download).  The model, 512 dimensions, query
instruction, normalization and L2 metric are identical.
"""
from __future__ import annotations

import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from embeddings import get_embedder, similarity_from_l2, vector_literal  # noqa: E402

DATA_DIR = HERE / "data"
OUTPUT_DIR = HERE / "output"
DB_DIR = HERE / "seekdb_lab3.db"
DATABASE_NAME = "lab3"
COLLECTION_NAME = "semantic_passages"
DIM = 512
INSTRUCTION = "为这个句子生成表示以用于检索相关文章："


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def encode(texts: list[str], *, query: bool = False) -> np.ndarray:
    return get_embedder().encode(texts, is_query=query)


def encode_one(text: str, *, query: bool = True) -> np.ndarray:
    return encode([text], query=query)[0]


def metrics_for(ids: list[str], gold: set[str], ks=(1, 3, 5, 10)) -> tuple[dict, int | None, float]:
    ranks = [rank for rank, pid in enumerate(ids, start=1) if pid in gold]
    first = min(ranks) if ranks else None
    rr = 0.0 if first is None else 1.0 / first
    metrics: dict[str, float] = {}
    for k in ks:
        found = len(set(ids[:k]) & gold)
        metrics[f"recall_at_{k}"] = found / len(gold)
        metrics[f"hit_at_{k}"] = 1.0 if found else 0.0
    return metrics, first, rr


def print_metrics(prefix: str, metrics: dict, first: int | None, rr: float) -> None:
    print(f"{prefix} | GoldRank={first} | RR={rr:.4f}")
    for k in (1, 3, 5, 10):
        print(
            f"  Recall@{k}={metrics[f'recall_at_{k}']:.4f} "
            f"Hit@{k}={metrics[f'hit_at_{k}']:.0f}"
        )


def wait_for_results(collection, vector: np.ndarray, n_results: int = 10,
                     timeout: float = 20.0) -> dict:
    """HNSW index builds asynchronously; retry the first query until it is warm."""
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        try:
            result = collection.query(
                query_embeddings=vector.tolist(),
                n_results=n_results,
                include=["documents", "metadatas", "distances"],
            )
            if result and result.get("ids") and result["ids"][0]:
                return result
        except Exception as exc:  # index may still be initializing
            last_error = exc
        time.sleep(0.4)
    raise RuntimeError(f"HNSW 索引在 {timeout:.0f}s 内未返回结果，最后错误：{last_error}")


def query_collection(collection, vector: np.ndarray, n_results: int = 10) -> dict:
    return wait_for_results(collection, vector, n_results=n_results)


def cosine_from_l2(distance: float) -> float:
    return similarity_from_l2(distance)


def fmt_cos(distance: float) -> str:
    return f"{cosine_from_l2(distance) * 100:.1f}%"


def ngrams(text: str, ns=(2, 3)) -> list[str]:
    text = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", text.lower())
    result: list[str] = []
    for n in ns:
        result.extend(text[i:i + n] for i in range(max(0, len(text) - n + 1)))
    return result or ([text] if text else [])


def tf(count: int) -> float:
    return 0.0 if count <= 0 else 1.0 + math.log(count)


def vec(tokens: list[str], idf: dict[str, float], unseen: float) -> dict[str, float]:
    from collections import Counter
    return {token: tf(count) * idf.get(token, unseen) for token, count in Counter(tokens).items()}


def vnorm(vector: dict[str, float]) -> float:
    return math.sqrt(sum(value * value for value in vector.values()))


def cosine_dict(a: dict[str, float], na: float, b: dict[str, float], nb: float) -> float:
    if not na or not nb:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    return sum(value * b.get(token, 0.0) for token, value in a.items()) / (na * nb)
