"""Chinese text embeddings with BAAI/bge-small-zh-v1.5 (ONNX runtime).

The model is loaded lazily, so pages that do not use semantic search start
quickly.  Vectors are CLS-pooled and L2-normalized, matching the BGE model card
and the query instruction used by the course's lab 3.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path

import numpy as np

import config

logger = logging.getLogger(__name__)

QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："
EMBEDDING_DIM = 512
MAX_LENGTH = 512


class EmbeddingUnavailable(RuntimeError):
    pass


class BGEEmbedder:
    def __init__(self, model_dir: Path | str):
        self.model_dir = Path(model_dir)
        self._lock = threading.RLock()
        self._tokenizer = None
        self._session = None
        self._input_names: set[str] = set()

    def _load(self) -> None:
        if self._session is not None and self._tokenizer is not None:
            return
        with self._lock:
            if self._session is not None and self._tokenizer is not None:
                return
            model_path = self.model_dir / "model.onnx"
            tokenizer_path = self.model_dir / "tokenizer.json"
            if not model_path.exists() or not tokenizer_path.exists():
                raise EmbeddingUnavailable(
                    f"未找到 BGE 模型文件：{self.model_dir}。请先运行 "
                    "`python tools/download_model.py`，或设置 SMART_INV_MODEL_DIR。"
                )
            try:
                import onnxruntime as ort
                from tokenizers import Tokenizer
            except ImportError as exc:  # pragma: no cover
                raise EmbeddingUnavailable(
                    "缺少 onnxruntime 或 tokenizers，请执行 `pip install -r requirements.txt`。"
                ) from exc

            options = ort.SessionOptions()
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            options.intra_op_num_threads = 2
            options.inter_op_num_threads = 1
            self._session = ort.InferenceSession(
                str(model_path), sess_options=options, providers=["CPUExecutionProvider"]
            )
            self._input_names = {item.name for item in self._session.get_inputs()}
            tokenizer = Tokenizer.from_file(str(tokenizer_path))
            tokenizer.enable_truncation(max_length=MAX_LENGTH)
            tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
            self._tokenizer = tokenizer
            logger.info("BGE embedding model loaded from %s", self.model_dir)

    @property
    def is_available(self) -> bool:
        return (self.model_dir / "model.onnx").exists() and (self.model_dir / "tokenizer.json").exists()

    @property
    def dimension(self) -> int:
        return EMBEDDING_DIM

    def encode(self, texts: list[str], *, is_query: bool = False, batch_size: int = 16) -> np.ndarray:
        if not texts:
            return np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
        self._load()
        assert self._tokenizer is not None and self._session is not None
        prepared = [QUERY_INSTRUCTION + text if is_query else text for text in texts]
        vectors: list[np.ndarray] = []
        with self._lock:
            for start in range(0, len(prepared), batch_size):
                batch = prepared[start:start + batch_size]
                encodings = self._tokenizer.encode_batch(batch)
                input_ids = np.asarray([enc.ids for enc in encodings], dtype=np.int64)
                attention_mask = np.asarray([enc.attention_mask for enc in encodings], dtype=np.int64)
                feeds: dict[str, np.ndarray] = {}
                if "input_ids" in self._input_names:
                    feeds["input_ids"] = input_ids
                if "attention_mask" in self._input_names:
                    feeds["attention_mask"] = attention_mask
                if "token_type_ids" in self._input_names:
                    feeds["token_type_ids"] = np.asarray(
                        [enc.type_ids for enc in encodings], dtype=np.int64
                    )
                outputs = self._session.run(None, feeds)
                hidden = outputs[0]
                if hidden.ndim == 3:
                    pooled = hidden[:, 0, :]
                elif hidden.ndim == 2:
                    pooled = hidden
                else:
                    raise EmbeddingUnavailable(f"无法识别的 BGE 输出维度：{hidden.shape}")
                pooled = np.asarray(pooled, dtype=np.float32)
                norms = np.linalg.norm(pooled, axis=1, keepdims=True)
                norms[norms == 0] = 1.0
                vectors.append(pooled / norms)
        result = np.vstack(vectors).astype(np.float32)
        if result.shape[1] != EMBEDDING_DIM:
            raise EmbeddingUnavailable(f"BGE 向量维度应为 {EMBEDDING_DIM}，实际为 {result.shape[1]}")
        return result

    def encode_one(self, text: str, *, is_query: bool = False) -> np.ndarray:
        return self.encode([text], is_query=is_query)[0]


_embedder: BGEEmbedder | None = None
_embedder_lock = threading.Lock()


def get_embedder() -> BGEEmbedder:
    global _embedder
    if _embedder is None:
        with _embedder_lock:
            if _embedder is None:
                _embedder = BGEEmbedder(config.MODEL_DIR)
    return _embedder


def vector_literal(vector: np.ndarray | list[float]) -> str:
    values = np.asarray(vector, dtype=np.float32).reshape(-1)
    if values.size != EMBEDDING_DIM:
        raise ValueError(f"vector must have {EMBEDDING_DIM} dimensions, got {values.size}")
    return "[" + ",".join(f"{float(value):.7f}" for value in values) + "]"


def product_text(name: str, description: str | None) -> str:
    return f"{name}。{description or ''}".strip()


def similarity_from_l2(distance: float | None) -> float:
    """For normalized vectors, L2^2 = 2 - 2cos, so cos = 1 - d^2/2."""
    if distance is None:
        return 0.0
    cosine = 1.0 - (float(distance) ** 2) / 2.0
    return max(0.0, min(1.0, cosine))
