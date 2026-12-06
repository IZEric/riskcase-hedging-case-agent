# -*- coding: utf-8 -*-
"""生成教师提交包 zip：git 主分支干净快照 + 可运行资产叠加。

包含：主分支全部入库文件、案例库数据表（不含 users.json——后端首启自动种入）、
numpy 向量库（vectors.npy + rows.json，不含 chroma 旧残留）、LLM 调用台账、
提交说明。绝不包含：.env（真实密钥）、uploads/、node_modules、.git。
输出：99_归档/RiskCase_提交包_2026-12-06.zip
运行：python -I 02_脚本与检查/build_submission_zip_2026-12-06.py
"""
import io
import subprocess
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "riskcase-app"
OUT_DIR = ROOT / "99_归档"
OUT_ZIP = OUT_DIR / "Risk Case套保风险案例智能问答应用.zip"
TOP = "Risk Case套保风险案例智能问答应用"  # zip 内顶层目录名

README_NOTE = """# RiskCase 套保风险案例问答引擎——提交包说明

## 这是什么

套保风险案例的存储、匹配与问询系统：企业填写资料或上传 PDF，系统判定敞口并
用可复算的五维相似度从案例库中区分"可参照 / 不可参照（反面教材）/ 行业背景"，
同时支持全库自然语言问答，每条结论带逐字核验的原文出处与数据缺口声明。

详细项目说明见包内 `README.md` 与 `riskcase-app/README.md`。

## 快速启动（Web）

环境要求：Python ≥ 3.10、Node.js ≥ 18、DeepSeek API key、Ollama bge-m3（问答向量路）。

```bash
cd "Risk Case套保风险案例智能问答应用/riskcase-app"
pip install -r requirements.txt && npm install

# 终端 1：引擎 API（localhost:8000）
python -m uvicorn src.lib.api:app --port 8000
# 终端 2：前端（localhost:3000）
npm run dev
```

浏览器打开 http://localhost:3000 ，内置账号登录：

| 账号 | 密码 | 角色 |
| --- | --- | --- |
| admin | rc-admin-2026 | 管理员（设置页配 key、案例库扩充、问答缺口可见） |
| demo | rc-demo-2026 | 普通用户 |

登录管理员后在「设置」页填入 DeepSeek API key（写本地 .env，即时生效）。

## 本包已含可运行数据（仓库里 gitignore 的部分）

- `riskcase-app/data/*.json`：案例库六表（湖南裕能、万润新能为真实转录，
  其余为仿真档案并自动声明）——`users.json` 不含，后端首启自动种入内置账号
- `riskcase-app/vector_store/`：numpy 向量库（vectors.npy + rows.json，约 2700 块公告语料）
- `riskcase-app/logs/llm_calls.jsonl`：LLM 调用台账（每次调用的 prompt/输出哈希，可审计证据）

**不包含**：`.env`（请自备 DeepSeek key）、公告 PDF 原始语料（向量库已建好，
重建才需要）、`uploads/`（运行时用户上传目录，自动创建）。

## 测试

```bash
cd riskcase-app
python -m pytest src/tests -q
```

本机基线：117 passed（数据齐备环境）。Ollama 未启动不影响测试。

## 命令行入口（可选）

```bash
python -m src.lib.cli analyze data/demo_form.yaml
python -m src.lib.cli ask "万润和裕能的风险像不像？"
```
"""

def main():
    # 1) git archive 主分支 → 内存 tar → 解到 zip 条目（跳过 .git 天然不存在）
    tar_bytes = subprocess.run(
        ["git", "archive", "--format=tar", "main"],
        cwd=ROOT, check=True, capture_output=True,
    ).stdout
    entries: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as tf:
        for m in tf.getmembers():
            if not m.isfile():
                continue
            name = m.name.split("/", 1)[1] if "/" in m.name else m.name
            entries[name] = tf.extractfile(m).read()

    # 2) 叠加可运行资产
    overlay = []
    for f in ["companies.json", "financials.json", "deriv_notes.json",
              "announcements.json", "market_reference.json"]:
        overlay.append((APP / "data" / f, f"riskcase-app/data/{f}"))
    overlay.append((APP / "vector_store" / "vectors.npy", "riskcase-app/vector_store/vectors.npy"))
    overlay.append((APP / "vector_store" / "rows.json", "riskcase-app/vector_store/rows.json"))
    overlay.append((APP / "logs" / "llm_calls.jsonl", "riskcase-app/logs/llm_calls.jsonl"))
    for src, rel in overlay:
        entries[rel] = src.read_bytes()

    entries[f"{TOP}/提交说明.md"] = README_NOTE.encode("utf-8")

    # 3) 写 zip（顶层目录前缀；python zipfile 对非 ASCII 名自动打 UTF-8 标志）
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name, data in sorted(entries.items()):
            zf.writestr(f"{TOP}/{name}", data)

    total = sum(len(v) for v in entries.values())
    print(f"written: {OUT_ZIP}")
    print(f"zip 大小: {OUT_ZIP.stat().st_size / 1e6:.1f} MB；解压后 {total / 1e6:.1f} MB；文件数 {len(entries)}")
    assert not any(n == ".env" or n.endswith("/.env") for n in entries), "泄漏检查失败：.env 出现在包内"
    assert not any("users.json" in n for n in entries), "泄漏检查失败：users.json 出现在包内"
    assert not any("chroma.sqlite3" in n for n in entries), "泄漏检查失败：chroma 残留在包内"
    assert not any(n.startswith("uploads/") for n in entries), "泄漏检查失败：uploads 出现在包内"
    assert any(n.endswith("demo_form.yaml") for n in entries), "缺 demo_form.yaml"
    assert any(n.endswith("vectors.npy") for n in entries), "缺向量库"
    print("泄漏检查：.env / users.json / chroma 残留 / uploads 均不在包内")

if __name__ == "__main__":
    main()
