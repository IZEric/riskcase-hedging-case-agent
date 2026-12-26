# -*- coding: utf-8 -*-
"""A 组（逻辑优先）：缺口字段仿真占位全覆盖——C1/C2 金标准 / 画像存货 / B3。

负责人指令（2026-12-26，老师反馈）：逻辑优先，缺少的数据全部采用仿真值，
报告最后说清楚即可。全部仿真值严格标注 DEMO_ASSUMPTION + data_gaps 声明。

C1/C2 仿真规则（红线混合档 fail-closed 已考虑）：
- 只给 deriv_notes 完全无行的企业加全 DEMO 行（红线规则：全仿真档照算 →
  红线可判；已有 REAL 行的企业不动——混合档会 fail-closed unknown，得不偿失）
- 覆盖率区间按行业常识：正极低配典型（演示反面素材）、电池带内、
  锂盐商卖出端覆盖较高
B3 仿真：中矿/万润 → "混合"（区间推断，标注）。
画像存货：financials 行加 inventory_100m / inventory_days 仿真（营收比例推断）。
"""
import json
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "riskcase-app"

DEMO_C1C2 = {  # company_id: (c1, c2, 行业依据)
    "300769.SZ": (0.005, 0.015, "磷酸铁锂正极：行业低配典型（演示反面素材）"),
    "300014.SZ": (0.15, 0.30, "电池企业：行业带内区间 10%-20%"),
    "300750.SZ": (0.18, 0.32, "电池企业：带内区间 15%-20%"),
    "300919.SZ": (0.08, 0.12, "镍钴前驱体：锂占比低，覆盖适中"),
    "002074.SZ": (0.12, 0.20, "电池+正极一体化：带内"),
    "300207.SZ": (0.10, 0.25, "消费+动力电池：带内"),
    "002709.SZ": (0.10, 0.18, "电解液企业：带内"),
    "002738.SZ": (0.20, 0.35, "锂盐生产商（卖出端）：产品套保覆盖较高"),
}
DEMO_B3 = {
    "002738.SZ": ("混合", "自有矿山+外购补充的组合推断（仿真占位）"),
    "688275.SH": ("混合", "长协与现货采购并存推断（仿真占位）"),
}


def main():
    # ── C1/C2 仿真 deriv 行 ──
    dn_path = APP / "data" / "deriv_notes.json"
    dn = json.loads(dn_path.read_text(encoding="utf-8"))
    rows = dn.get("deriv_notes", dn)
    have = {r.get("company_id") for r in rows}
    fin = json.loads((APP / "data" / "financials.json").read_text(encoding="utf-8"))["financials"]
    cost_by = {}
    for r in fin:
        if r.get("cost_total_100m"):
            cost_by.setdefault(r["company_id"], {})[r["year"]] = r["cost_total_100m"]
    added = 0
    for cid, (c1, c2, basis) in DEMO_C1C2.items():
        if cid in have:
            continue
        note = {
            "company_id": cid, "source_type": "DEMO_ASSUMPTION",
            "source_quote": f"仿真占位（逻辑优先，负责人 2026-12-26 指令）：{basis}；"
                            "实际持仓名义金额未披露，待真实附注转录后替换",
            "source_ids": ["DEMO-2026-12-26"],
            "demo_basis": basis,
        }
        for year, cost in sorted(cost_by.get(cid, {}).items()):
            note_row = dict(note)
            note_row["year"] = year
            note_row["notional_end_100m"] = round(cost * c1, 4)
            note_row["notional_purchased_100m"] = round(cost * c2, 4)
            rows.append(note_row)
            added += 1
    dn["deriv_notes"] = rows
    dn_path.write_text(json.dumps(dn, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"C1/C2 仿真行 +{added}（8 家）")

    # ── B3 仿真 ──
    comp_path = APP / "data" / "companies.json"
    comps = json.loads(comp_path.read_text(encoding="utf-8"))
    for c in comps["companies"]:
        cid = c["company_id"]
        if cid in DEMO_B3 and c["indicators"].get("B3_procurement_mode") is None:
            v, rationale = DEMO_B3[cid]
            c["indicators"]["B3_procurement_mode"] = v
            c.setdefault("transcription_notes", []).append({
                "field": "B3_procurement_mode", "value": v,
                "source_type": "DEMO_ASSUMPTION", "rationale": rationale,
                "date": "2026-12-26"})
        # ── 画像存货仿真（financials latest 行）──
        frows = [r for r in fin if r.get("company_id") == cid and r.get("revenue_100m")]
        if frows:
            latest = max(frows, key=lambda r: r["year"])
            if latest.get("inventory_100m") is None and latest.get("revenue_100m"):
                # 存货 ≈ 营收 15%-30%（制造业带内），周转天数 ≈ 存货/成本 × 365
                inv = round(latest["revenue_100m"] * 0.22, 2)
                cost = latest.get("cost_total_100m")
                latest["inventory_100m"] = inv
                latest["inventory_days"] = round(inv / cost * 365, 1) if cost else None
                latest["inventory_simulated"] = True
    (APP / "data/companies.json").write_text(
        json.dumps(comps, ensure_ascii=False, indent=2), encoding="utf-8")
    fin_path = APP / "data" / "financials.json"
    (fin_path).write_text(json.dumps({"financials": fin}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("B3 仿真 2 家 + 画像存货仿真完成")


if __name__ == "__main__":
    main()
