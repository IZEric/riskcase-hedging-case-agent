# -*- coding: utf-8 -*-
"""框架 v2 数据层：13 家企业套保治理公告批量转录（C-G1/G2/G4 数据来源）。

流程：
1. 逐家调用 WIND get_company_announcements（CLI），原文存 data_raw/cg_announcements/{cid}.json
   ——原文全量落盘，金额提取可回溯审计
2. 规则提取（正则，不确定的置 None 人工核对）：年度、最高合约价值上限、
   保证金上限、制度披露、工具结构
3. 汇总摘要输出 → 人工核对后才能入库 c_governance.json（本脚本只产草稿）

口径纪律：
- C-G2 分子优先取"任一交易日最高合约价值不超过 XX 亿元"（名义金额的承诺代理）
- 公告仅披露保证金上限时 → 记 margin_cap 口径并显式标注，禁止换算
- 提取值全部带公告 title/url 溯源；提取不到 → None（不猜）
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI_DIR = Path(r"C:/Users/Steamsugar/.claude/skills/wind-mcp-skill")
RAW_DIR = ROOT / "data_raw" / "cg_announcements"
RAW_DIR.mkdir(parents=True, exist_ok=True)

TARGETS = [
    ("300769.SZ", "德方纳米"),
    ("301358.SZ", "湖南裕能"),
    ("688275.SH", "万润新能"),
    ("002805.SZ", "丰元化学"),
    ("603906.SH", "龙蟠科技"),
    ("300432.SZ", "富临精工"),
    ("300037.SZ", "新宙邦"),
    ("002407.SZ", "多氟多"),
    ("300014.SZ", "亿纬锂能"),
    ("300750.SZ", "宁德时代"),
    ("300919.SZ", "中伟股份"),
    ("002074.SZ", "国轩高科"),
    ("300207.SZ", "欣旺达"),
    ("002709.SZ", "天赐材料"),
    ("002738.SZ", "中矿资源"),
]

RE_CAP_CONTRACT = re.compile(
    r"(?:合约价值|合约金额)[^。]{0,60}?不超过人民币?([0-9][0-9,.]*)\s*亿元")
RE_CAP_CONTRACT2 = re.compile(
    r"不超过人民币?([0-9][0-9,.]*)\s*亿元[^。]{0,30}?(?:合约价值|合约金额)")
RE_CAP_MARGIN = re.compile(
    r"(?:保证金及权利金|保证金)[^。]{0,50}?不超过(?:人民币)?([0-9][0-9,.]*)\s*亿元")
RE_ANY_CAP = re.compile(r"不超过(?:人民币)?([0-9][0-9,.]*)\s*亿元")
RE_YEAR = re.compile(r"(20[12][0-9])\s*年度")
RE_BALANCE = re.compile(r"(?:保证金余额|累计使用保证金)[^0-9]{0,20}([0-9][0-9,.]*)\s*(万元|亿元)")


def call_cli(cid: str, name: str) -> dict:
    """调 WIND CLI，返回原始 items；失败返回 {'error': ...}。"""
    query = f"{name} 套期保值 衍生品投资额度 公告"
    cmd = ["node", "scripts/cli.mjs", "call", "get_company_announcements",
           json.dumps({"query": query, "top_k": 10}, ensure_ascii=False)]
    proc = subprocess.run(cmd, cwd=CLI_DIR, capture_output=True, text=True,
                          encoding="utf-8", timeout=180, shell=False)
    if proc.returncode != 0:
        return {"error": (proc.stdout or proc.stderr)[:300]}
    try:
        d = json.loads(proc.stdout)
    except Exception as exc:
        return {"error": f"json parse: {exc}: {proc.stdout[:200]}"}
    return d.get("data", d)


def extract(items: list[dict]) -> list[dict]:
    """规则提取每条公告的关键字段（草稿，须人工核对）。"""
    out = []
    for it in items or []:
        c = it.get("content") or ""
        title = it.get("title") or ""
        # 只处理套保/衍生品相关公告，滤掉噪音（如"外汇套保"或纯提及）
        if not re.search(r"套期保值|衍生品投资", title + c):
            continue
        contract_caps = [float(x.replace(",", "")) for x in RE_CAP_CONTRACT.findall(c)]
        contract_caps += [float(x.replace(",", "")) for x in RE_CAP_CONTRACT2.findall(c)]
        margin_caps = [float(x.replace(",", "")) for x in RE_CAP_MARGIN.findall(c)]
        any_caps = [float(x.replace(",", "")) for x in RE_ANY_CAP.findall(c)]
        balances = [(float(v.replace(",", "")), u) for v, u in RE_BALANCE.findall(c)]
        years = sorted(set(RE_YEAR.findall(c)))
        instruments = []
        for kw, name_ in [("商品期货", "期货"), ("期权", "期权"), ("掉期", "掉期"),
                          ("远期", "远期")]:
            if kw in c:
                instruments.append(name_)
        out.append({
            "title": title, "date": it.get("date"), "url": it.get("url"),
            "years_mentioned": years,
            "contract_cap_yi": max(contract_caps) if contract_caps else None,
            "margin_cap_yi": max(margin_caps) if margin_caps else None,
            "any_caps_yi": sorted(set(any_caps)),
            "margin_balance": balances[0] if balances else None,
            "instruments": instruments,
            "has_system": "管理制度" in c or "管理办法" in c,
            "is_special_report": "专项报告" in title,
            "is_authorize_announcement": "开展套期保值" in title or "额度" in title,
        })
    return out


def main():
    only = sys.argv[1:] if len(sys.argv) > 1 else None
    summary = {}
    for cid, name in TARGETS:
        if only and cid not in only:
            continue
        raw = call_cli(cid, name)
        (RAW_DIR / f"{cid}.json").write_text(
            json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
        if "error" in raw:
            print(f"{cid} {name}: ERROR {raw['error'][:120]}")
            summary[cid] = {"error": raw["error"][:200]}
            continue
        items = raw.get("items") or []
        rows = extract(items)
        summary[cid] = {"n_announcements": len(items), "n_extracted": len(rows)}
        print(f"{cid} {name}: {len(items)} 条公告，提取 {len(rows)} 条套保相关")
    (RAW_DIR / "_extract_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n原始全文: {RAW_DIR}\\ ｜ 摘要: _extract_summary.json")
    print("下一步：人工核对提取值后再入库 c_governance.json")


if __name__ == "__main__":
    main()
