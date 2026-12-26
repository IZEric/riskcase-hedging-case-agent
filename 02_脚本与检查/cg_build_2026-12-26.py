# -*- coding: utf-8 -*-
"""框架 v2 数据入库：合成 C-G1~G4（转录）+ C-G5（已算）→ data/c_governance.json。

规则（设计文档 §2 + 会话核对记录 2026-12-26）：
- C-G2 取值：按年度倒序找第一个商品合约价值上限；找不到则倒序找第一个
  商品保证金上限（cap_kind="margin"，禁止换算成合约口径）；都没有 → None
- C-G2 分母：financials 最新年度 cost_total_100m（DEMO 成本时标注混合来源）
- C-G1：公告内提及套保/衍生品相关管理制度 → 1.0；仅公告无制度名 → 0.5
- C-G3：2021-2026 窗口内有套保公告的年度数（承接 v1 C4 语义 min(n,3)/3）
- C-G4：披露工具种类 n/4（期货/期权/掉期/远期）
- 全部字段带 sources（公告 title/date）溯源；提取不到 → None 不猜
"""
import importlib.util
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent / "riskcase-app"
spec = importlib.util.spec_from_file_location("cgE", HERE / "cg_extract_v2_2026-12-26.py")
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
sysd_mod = importlib.util.spec_from_file_location("cg5", APP / "src/lib/c_governance.py")
G5 = importlib.util.module_from_spec(sysd_mod)
sysd_mod.loader.exec_module(G5)

RAW = E.T.RAW_DIR
OUT = APP / "data" / "c_governance.json"
WINDOW = range(2021, 2027)


def latest_value(rows: list[dict], key: str) -> dict | None:
    """按年度倒序找第一个有值项。"""
    by_year = defaultdict(list)
    for r in rows:
        by_year[r["year"]].append(r)
    for y in sorted(by_year, reverse=True):
        vals = [r[key] for r in by_year[y] if r.get(key)]
        if vals:
            src = next(r for r in by_year[y] if r.get(key))
            return {"value_yi": max(vals), "year": y,
                    "source": {"title": src["title"], "date": src["date"]}}
    return None


def main():
    fin = json.loads((APP / "data" / "financials.json").read_text(encoding="utf-8"))
    fin_rows = fin.get("financials", fin)
    # 最新年度成本（优先 REAL；DEMO 标注）
    cost_by = {}
    for r in fin_rows:
        if r.get("cost_total_100m") is not None:
            cur = cost_by.get(r["company_id"])
            if cur is None or (r["year"], r["source_type"] == "REAL") > (cur["year"], cur["real"]):
                cost_by[r["company_id"]] = {"year": r["year"], "cost": r["cost_total_100m"],
                                            "real": r["source_type"] == "REAL"}

    # C-G5 已算表（若存在则复用，否则现算）
    prev = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    cg5_results = prev.get("results") or G5.compute_cg5_block(fin_rows)

    table = {}
    for f in sorted(RAW.glob("*.json")):
        if f.name.startswith("_"):
            continue
        cid = f.stem
        raw = json.loads(f.read_text(encoding="utf-8"))
        rows = E.extract_v2(raw.get("items") or [])
        if not rows:
            table[cid] = {"gaps": ["公告检索无套保相关披露，C-G1~G4 全缺口"]}
            continue

        # C-G1 制度存在
        has_sys = any(r["has_system"] for r in rows)
        cg1 = {"level": 1.0 if has_sys else 0.5,
               "note": ("公告内提及套保/衍生品管理制度" if has_sys
                         else "有套保公告、未检索到制度名（分级 0.5）"),
               "sources": [{"title": r["title"], "date": r["date"]}
                            for r in rows if r["has_system"]][:2]}

        # C-G2 承诺强度（合约优先 → 保证金兜底 → None）
        contract = latest_value(rows, "comm_contract_cap_yi")
        margin = latest_value(rows, "comm_margin_cap_yi")
        cost_info = cost_by.get(cid)
        cg2 = {"contract_cap_yi": None, "margin_cap_yi": None, "cap_year": None,
               "cap_kind": None, "cost_total_100m": None, "ratio": None,
               "cost_is_demo": None, "gaps": []}
        pick = contract or margin
        if contract:
            cg2["contract_cap_yi"] = contract["value_yi"]
            cg2["cap_year"] = contract["year"]
            cg2["cap_kind"] = "contract"
            cg2["source"] = contract["source"]
        elif margin:
            cg2["margin_cap_yi"] = margin["value_yi"]
            cg2["cap_year"] = margin["year"]
            cg2["cap_kind"] = "margin"
            cg2["note"] = "仅披露保证金口径，未换算合约口径"
            cg2["source"] = margin["source"]
        else:
            cg2["gaps"].append("商品衍生品授权额度未检索到（仅外汇或其他口径）")
        if pick and cost_info:
            cg2["cost_total_100m"] = cost_info["cost"]
            cg2["cost_is_demo"] = not cost_info["real"]
            cg2["ratio"] = round(pick["value_yi"] / cost_info["cost"], 4)
        elif pick:
            cg2["gaps"].append("营业成本缺失，承诺比率不可算")

        # C-G3 连续性（窗口内披露年度数；承接 v1 C4 = min(n,3)/3）
        years_disclosed = sorted({r["year"] for r in rows if r["year"] in WINDOW})
        n_years = len(years_disclosed)
        cg3 = {"years_disclosed": years_disclosed, "n_years": n_years,
               "score": round(min(n_years, 3) / 3, 4),
               "note": "承接 v1 C4 语义：已披露年数/应披露 3 年（窗口 2021-2026）"}

        # C-G4 工具结构
        instruments = sorted({i for r in rows for i in r["instruments"]})
        cg4 = {"instruments": instruments, "n": len(instruments),
               "score": round(len(instruments) / 4, 4)}

        gaps = list(cg2["gaps"])
        if cost_info and not cost_info["real"]:
            gaps.append("营业成本为仿真值（DEMO_ASSUMPTION），C-G2 比率为混合来源")

        table[cid] = {"cg1_system": cg1, "cg2_commitment": cg2,
                      "cg3_continuity": cg3, "cg4_instruments": cg4,
                      "gaps": gaps}

    # 挂 C-G5
    for cid, g5r in cg5_results.items():
        if cid in table:
            table[cid]["cg5_result"] = g5r

    snap = {
        "kind": "CGovernanceTable",
        "spec": "框架 v2 §2（RiskCase_相似度框架v2_C维套保治理披露组设计_2026-12-26.md）",
        "transcription": "WIND get_company_announcements，2026-12-26 批量转录，"
                         "原文落盘 02_脚本与检查/../data_raw/cg_announcements/",
        "params": {"cg1_levels": [0, 0.5, 1.0], "cg3_window": "2021-2026",
                   "cg4_max": 4},
        "companies": table,
    }
    OUT.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written", OUT)
    for cid, t in table.items():
        cg2 = t.get("cg2_commitment", {})
        cap = cg2.get("contract_cap_yi") or cg2.get("margin_cap_yi")
        kind = cg2.get("cap_kind") or "--"
        ratio = cg2.get("ratio")
        g5 = (t.get("cg5_result") or {}).get("score")
        g5s = f"{g5:.2f}" if g5 is not None else "GAP"
        print(f"{cid} | G1={t['cg1_system']['level']} G2={cap if cap is not None else 'None'}"
              f"({kind},{cg2.get('cap_year')}) ratio={ratio} G3={t['cg3_continuity']['score']} "
              f"G4={t['cg4_instruments']['score']} G5={g5s}")


if __name__ == "__main__":
    main()
