"""03_build_semantic_seekdb.py — BGE 向量写入 SeekDB HNSW Collection。"""
from __future__ import annotations

import gc
import shutil
import time

import numpy as np
import pyseekdb
from pyseekdb import HNSWConfiguration

from common import (
    COLLECTION_NAME, DATA_DIR, DATABASE_NAME, DB_DIR, DIM, OUTPUT_DIR,
    encode, ensure_dirs, load_json, save_json, wait_for_results,
)

ensure_dirs()
corpus = load_json(DATA_DIR / "semantic_corpus.json")
ids = [x["id"] for x in corpus]
documents = [x["text"] for x in corpus]
metadatas = [{key: x[key] for key in ("domain", "topic", "role", "source_query_id")} for x in corpus]

print("=" * 68)
print("实验3：BGE + SeekDB HNSW 建库")
print("=" * 68)
t0 = time.perf_counter()
vectors = encode(documents, query=False).astype(np.float32)
t1 = time.perf_counter()
norms = np.linalg.norm(vectors, axis=1)
print("向量矩阵形状：", vectors.shape, vectors.dtype)
print("最小/最大/平均范数：", float(norms.min()), float(norms.max()), float(norms.mean()))
assert vectors.shape == (100, DIM)

if DB_DIR.exists():
    shutil.rmtree(DB_DIR, ignore_errors=True)
admin = pyseekdb.AdminClient(path=str(DB_DIR))
admin.create_database(DATABASE_NAME)
del admin
gc.collect()

client = pyseekdb.Client(path=str(DB_DIR), database=DATABASE_NAME)
configuration = HNSWConfiguration(dimension=DIM, distance="l2")
collection = client.create_collection(
    name=COLLECTION_NAME,
    configuration=configuration,
    embedding_function=None,
)
print("Collection 向量维度：", collection.dimension)
print("Collection Embedding Function：", collection.embedding_function)

t2 = time.perf_counter()
collection.add(ids=ids, documents=documents, embeddings=vectors.tolist(), metadatas=metadatas)
t3 = time.perf_counter()
try:
    collection.refresh_index()
    refresh_text = "ok"
except Exception as exc:  # pragma: no cover - native build differences
    refresh_text = f"skipped: {exc}"
t4 = time.perf_counter()
print("Collection 记录数量：", collection.count())
print("refresh_index：", refresh_text)

stored = collection.get(ids=[ids[0]], include=["documents", "metadatas", "embeddings"])
stored_vector = np.asarray(stored["embeddings"][0], dtype=np.float32)
assert stored_vector.shape == (DIM,)
assert np.allclose(stored_vector, vectors[0], atol=1e-5), "回读向量与原始向量不一致"
print("第一条记录回读向量维度：", stored_vector.shape)

# The HNSW index is built asynchronously; wait until the first query works.
wait_for_results(collection, vectors[0], n_results=3, timeout=30)
print("HNSW 首次查询已可用")
print(f"Embedding 耗时：{t1 - t0:.3f}s")
print(f"SeekDB 写入耗时：{t3 - t2:.3f}s")
print(f"refresh_index 耗时：{t4 - t3:.3f}s")

save_json(OUTPUT_DIR / "03_build_meta.json", {
    "collection": COLLECTION_NAME,
    "dimension": collection.dimension,
    "count": collection.count(),
    "embedding_seconds": round(t1 - t0, 4),
    "write_seconds": round(t3 - t2, 4),
    "refresh_seconds": round(t4 - t3, 4),
    "refresh": refresh_text,
    "norm_min": float(norms.min()),
    "norm_max": float(norms.max()),
    "norm_mean": float(norms.mean()),
})
del collection, client
gc.collect()
