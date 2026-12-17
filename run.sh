#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
if [ ! -d "instance/seekdb_data" ]; then
  echo "首次运行，正在初始化 SeekDB 数据库和 BGE 向量..."
  .venv/bin/python init_db.py
fi
echo "启动 http://127.0.0.1:5000 ..."
.venv/bin/python run.py
