# -*- coding: utf-8 -*-
"""B3（采购模式）转录脚本——2026-12-26 已执行，入库结果与溯源留档。

B3 null 名单（当时）：裕能 301358 / 万润 688275 / 天赐 002709 / 中矿 002738。

检索（WIND get_company_announcements，三轮措辞迭代）：
1. "{name} 采购模式 长协 现货 锂矿 原材料采购"
2. "{name} 投资者关系活动记录 碳酸锂 采购 成本 锂矿"
3. "{name} 向特定对象发行 问询回复 采购模式 原材料 碳酸锂"（万润专项）

结论（已写入 companies.json indicators.B3_procurement_mode + transcription_notes）：
- 301358 裕能 → 混合。证据：投资者关系活动记录（2026-11-02）"获取碳酸锂的
  方式主要包括客供原料、长协采购、后点价采购、加工自产等"——多渠道组合。
- 002709 天赐 → 混合。证据：问询函回复（2025-04-15）"原材料的采购模式包括
  招标采购、议价、期货等"。
- 002738 中矿 → None（如实缺口）。原料以自有矿山（Bikita/Tanco）为主，
  外购采购模式未披露——三档枚举（长协/混合/散单）不适用，不硬填。
- 688275 万润 → None（如实缺口）。三轮检索未见采购模式定性披露，
  仅"碳酸锂采购支付款项金额较大"量描述，无模式信息。

B1（成本占比）复核：get_financial_data 两次自然语言查询均空返回、
公告检索无年报正文（成本构成表内嵌年报，非独立公告）→ B1 结构化通道
不可得，10 家维持 None + 缺口，待年报成本构成附注人工转录。
重跑方式：python -I -B 02_脚本与检查/b3_transcribe_2026-12-26.py --dry
（--dry 仅打印检索证据，不写库；实际入库值已固化于 companies.json）
"""
import json
import subprocess
import sys
from pathlib import Path

SKILL = Path.home() / ".agents" / "skills" / "wind-mcp-skill"
TARGETS = [("301358.SZ", "湖南裕能"), ("688275.SH", "万润新能"),
           ("002709.SZ", "天赐材料"), ("002738.SZ", "中矿资源")]
QUERIES = [
    "{name} 采购模式 长协 现货 锂矿 原材料采购",
    "{name} 投资者关系活动记录 碳酸锂 采购 成本 锂矿",
    "{name} 向特定对象发行 问询回复 采购模式 原材料 碳酸锂",
]


def call(query: str) -> dict:
    r = subprocess.run(["node", "scripts/cli.mjs", "call", "get_company_announcements",
                        json.dumps({"query": query, "top_k": 5}, ensure_ascii=False)],
                       cwd=str(SKILL), capture_output=True, timeout=180)
    out = r.stdout.decode("utf-8", "ignore")
    try:
        d = json.loads(out)
        return d.get("data", d)
    except json.JSONDecodeError:
        return {"error": out[:200]}


def main():
    dry = "--dry" in sys.argv
    for cid, name in TARGETS:
        print(f"===== {cid} {name}")
        for q in QUERIES:
            d = call(q.format(name=name))
            items = (d.get("items") or [])
            print(f"  [{q[:24]}...] → {len(items)} 条")
            for it in items[:2]:
                print("   ·", it.get("date"), "|", (it.get("title") or "")[:44])
        if dry:
            continue
    print("入库值已固化于 companies.json（见模块 docstring），重跑仅核对证据。")


if __name__ == "__main__":
    main()
