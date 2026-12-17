"""Run the complete experiment 3 sequence (00 → 09) and capture the log."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parents[1]
DOCS = PROJECT_ROOT / "docs"
DOCS.mkdir(parents=True, exist_ok=True)

SCRIPTS = [
    "00_check_env.py",
    "01_semantic_similarity_demo.py",
    "02_prepare_semantic_dataset.py",
    "03_build_semantic_seekdb.py",
    "04_single_semantic_query.py",
    "05_evaluate_semantic_retrieval.py",
    "06_paraphrase_query_test.py",
    "07_error_analysis.py",
    "08_keyword_vs_semantic.py",
    "09_final_summary.py",
]

env = os.environ.copy()
env["PYTHONIOENCODING"] = "utf-8"
env["PYTHONPATH"] = str(PROJECT_ROOT) + os.pathsep + env.get("PYTHONPATH", "")

lines = []
for script in SCRIPTS:
    header = f"\n{'=' * 78}\n>>> {script}\n{'=' * 78}\n"
    print(header, end="")
    lines.append(header)
    proc = subprocess.run(
        [sys.executable, str(HERE / script)],
        cwd=str(HERE),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    output = (proc.stdout or "") + (proc.stderr or "")
    print(output, end="")
    lines.append(output)
    if proc.returncode != 0:
        lines.append(f"\n[FAILED] {script} exit={proc.returncode}\n")
        (DOCS / "experiment3_output.txt").write_text("".join(lines), encoding="utf-8")
        sys.exit(proc.returncode)

lines.append("\n全部实验3脚本执行完成。\n")
(DOCS / "experiment3_output.txt").write_text("".join(lines), encoding="utf-8")
summary_md = HERE / "output" / "experiment3_final_summary.md"
if summary_md.exists():
    (DOCS / "experiment3_summary.md").write_text(summary_md.read_text(encoding="utf-8"), encoding="utf-8")
print(f"\n完整输出：{DOCS / 'experiment3_output.txt'}")
print(f"结果汇总：{DOCS / 'experiment3_summary.md'}")
