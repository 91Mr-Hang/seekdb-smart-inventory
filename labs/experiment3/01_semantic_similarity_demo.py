"""01_semantic_similarity_demo.py — 先看 BGE 向量距离，不接 SeekDB。"""
from __future__ import annotations

import numpy as np

from common import cosine_from_l2, encode, ensure_dirs, save_json, OUTPUT_DIR

QUERY = "我忘记登录密码了，应该怎么办？"
PASSAGES = [
    ("A", "如果用户遗失账户口令，可以通过绑定手机号验证身份后重新设置。"),
    ("B", "登录密码至少需要8位字符，建议同时包含字母和数字。"),
    ("C", "账户连续多次输入错误密码后可能被暂时锁定，可联系客服处理。"),
    ("D", "用户可以在个人资料页面上传新的头像图片。"),
]

print("=" * 72)
print("实验3：中文语义相似度演示")
print("=" * 72)
query_vector = encode([QUERY], query=True)[0]
passage_vectors = encode([text for _, text in PASSAGES], query=False)

print("Query 向量形状：", query_vector.shape)
print("Passage 向量矩阵形状：", passage_vectors.shape)
print("Query 向量范数：", float(np.linalg.norm(query_vector)))
print("Passage 向量范数：", np.linalg.norm(passage_vectors, axis=1))

cosines = passage_vectors @ query_vector
distances = np.linalg.norm(passage_vectors - query_vector, axis=1)
for index, (pid, text) in enumerate(PASSAGES):
    print(f"Passage {pid}: Cosine={cosines[index]:.6f}, L2={distances[index]:.6f} | {text}")

cos_order = np.argsort(-cosines)
l2_order = np.argsort(distances)
print("\nCosine 排序：", [PASSAGES[i][0] for i in cos_order])
print("L2 排序：", [PASSAGES[i][0] for i in l2_order])
print("两种排序是否完全一致：", np.array_equal(cos_order, l2_order))
print("L2² = 2 - 2 × Cosine：", np.allclose(distances ** 2, 2 - 2 * cosines, atol=1e-5))
print("Top-1：", PASSAGES[cos_order[0]][0])
print("\n解释：Top-1 是 B 而不是人工认为最正确的 A，因为 B 直接包含“登录密码”，")
print("Embedding Retriever 只做语义近邻，不做阅读理解；这也说明 Hard Negative 会排得很高。")

ensure_dirs()
save_json(OUTPUT_DIR / "01_similarity_demo.json", {
    "query": QUERY,
    "passages": [{"id": pid, "text": text, "cosine": float(cosines[i]), "l2": float(distances[i])}
                 for i, (pid, text) in enumerate(PASSAGES)],
    "cosine_order": [PASSAGES[i][0] for i in cos_order],
    "l2_order": [PASSAGES[i][0] for i in l2_order],
    "top1": PASSAGES[cos_order[0]][0],
    "l2_equals_cosine_relation": bool(np.allclose(distances ** 2, 2 - 2 * cosines, atol=1e-5)),
})
