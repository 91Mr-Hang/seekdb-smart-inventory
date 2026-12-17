# BGE-small-zh-v1.5 ONNX

本目录用于放置中文 Embedding 模型：

- 模型：`BAAI/bge-small-zh-v1.5`
- 转换/导出：`Xenova/bge-small-zh-v1.5` 的 ONNX 版本（Hugging Face）
- 维度：512
- 用途：商品标题 + 简介编码；查询侧加中文检索指令
- 推理：ONNX Runtime，CPU
- 文件：`model.onnx`、`tokenizer.json`、`config.json`、`tokenizer_config.json`、`special_tokens_map.json`、`vocab.txt`

如果 `model.onnx` 缺失，执行：

```bash
python tools/download_model.py
```

模型只用于课程实验的语义检索，不再分发模型权重之外的数据。使用时应遵守 BAAI 模型卡的许可与引用要求。
