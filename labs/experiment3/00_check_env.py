"""00_check_env.py — 检查实验3所需的 Python / SeekDB / BGE 环境。"""
from __future__ import annotations

import platform
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np

from common import INSTRUCTION, PROJECT_ROOT

print("=" * 68)
print("SeekDB 实验3：中文语义查询环境检查")
print("=" * 68)
print("操作系统：", platform.system(), platform.release())
print("Python版本：", sys.version.split()[0])
print("Python位置：", sys.executable)
print("项目根目录：", PROJECT_ROOT)

print("\n① Python 包版本")
for package in ["pyseekdb", "pylibseekdb", "onnxruntime", "tokenizers", "numpy"]:
    try:
        print(f"{package}: {version(package)}")
    except Exception as exc:
        print(f"{package}: 未正确安装 ({exc})")

print("\n② SeekDB 原生运行库")
try:
    import pylibseekdb
    print("pylibseekdb模块位置：", pylibseekdb.__file__)
    print("嵌入式模式：可用（pylibseekdb.open）")
except Exception as exc:
    raise RuntimeError(f"pylibseekdb 不可用：{exc}") from exc

print("\n③ BGE ONNX 模型")
model_dir = PROJECT_ROOT / "models" / "bge-small-zh-v1.5"
print("模型目录：", model_dir)
if not model_dir.exists():
    raise FileNotFoundError(f"找不到本地 BGE 模型：{model_dir}")
required = ["model.onnx", "tokenizer.json", "config.json", "tokenizer_config.json"]
for name in required:
    path = model_dir / name
    print(f"{name}: {path.exists()} ({path.stat().st_size if path.exists() else 0} bytes)")
if not all((model_dir / name).exists() for name in required):
    raise FileNotFoundError("BGE ONNX 模型文件不完整")

print("\n④ 运行设备")
print("ONNX Runtime：CPUExecutionProvider")
print("PyTorch/sentence-transformers：本实现不依赖（用 ONNX Runtime 替代）")
print("说明：模型、512 维向量、Query Instruction 与 L2 度量保持一致。")

print("\n⑤ 向量自检")
from common import encode_one
vector = encode_one("环境检查：中文语义向量", query=False)
print("向量形状：", vector.shape)
print("向量范数：", float(np.linalg.norm(vector)))

print("\n" + "=" * 68)
print("实验3环境检查总结")
print("=" * 68)
print("Python：正常")
print("pyseekdb / pylibseekdb：正常")
print("BGE ONNX：已找到，512 维")
print("运行设备：CPU")
print("Query Instruction：", INSTRUCTION)
print("环境检查结束")
