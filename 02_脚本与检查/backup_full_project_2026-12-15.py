# -*- coding: utf-8 -*-
"""完整项目备份包：全目录（含 .git 历史 / RiskCase 原始资料 / 上传件 /
向量库 / 案例库数据），剔除可再生垃圾与密钥。

排除：node_modules / .next / __pycache__ / .pytest_cache / .venv /
99_归档（归档区自身，避免套娃）/ .env（密钥红线）/ chroma.sqlite3
（chromadb 时代残留，已弃用）/ *.pyc / tsconfig.tsbuildinfo
输出：99_归档/RiskCase_完整项目备份_2026-12-15.zip（zip 内顶层目录 =
真实项目目录名，解压后原地可用）
运行：python -I 02_脚本与检查/backup_full_project_2026-12-15.py
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "99_归档"
OUT_ZIP = OUT_DIR / "RiskCase_完整项目备份_2026-12-15.zip"
TOP = "Week13-风险案例智能体RiskCase Agent"

SKIP_DIRS = {"node_modules", ".next", "__pycache__", ".pytest_cache",
             ".venv", "99_归档", ".idea"}
SKIP_FILES_EXACT = {".env", "tsconfig.tsbuildinfo"}
SKIP_FILE_PARTS = ("chroma.sqlite3",)
SKIP_SUFFIXES = (".pyc",)


def main():
    out_zip = OUT_ZIP
    count, total = 0, 0
    env_seen = False
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in sorted(ROOT.rglob("*")):
            rel = path.relative_to(ROOT)
            parts = rel.parts
            if any(p in SKIP_DIRS for p in parts):
                continue
            if path.is_dir():
                continue
            name = path.name
            if name in SKIP_FILES_EXACT or name.endswith(SKIP_SUFFIXES):
                continue
            if any(part in SKIP_FILE_PARTS for part in parts):
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            if name == ".env":
                env_seen = True
                continue
            zf.writestr(f"{TOP}/{rel.as_posix()}", data)
            count += 1
            total += len(data)
    print(f"written: {out_zip.resolve()}")
    print(f"zip 大小: {out_zip.stat().st_size / 1e6:.1f} MB；"
          f"解压后 {total / 1e6:.1f} MB；文件数 {count}")
    # 泄漏/垃圾断言
    with zipfile.ZipFile(out_zip) as zf:
        names = zf.namelist()
    assert not any(n.endswith("/.env") or n == f"{TOP}/.env" for n in names), ".env 泄漏"
    assert not any("node_modules" in n for n in names), "node_modules 混入"
    assert not any("__pycache__" in n or n.endswith(".pyc") for n in names), "pycache 混入"
    assert any("/.git/" in f"/{n}" or n.startswith(f"{TOP}/.git/") for n in names), "缺 .git 历史"
    assert any("欣旺达_2025年年度报告.pdf" in n for n in names), "缺演示 PDF"
    assert any("LC-GFEX.jpeg" in n for n in names), "缺碳酸锂外观图"
    print("断言：无 .env / 无 node_modules / 含 .git 历史 / 含演示 PDF / 含碳酸锂图 OK")


if __name__ == "__main__":
    main()
