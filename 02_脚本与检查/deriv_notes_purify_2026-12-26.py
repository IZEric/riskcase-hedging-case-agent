# -*- coding: utf-8 -*-
"""案例库纯净化 Step 4：deriv_notes 仿真名义金额清除。

- 丰元/龙蟠/新宙邦/多氟多 4 家 2025 DEMO 行：仿真名义金额删除（置 None），
  source_type 改 REAL_GAP 并登记缺口——这些数值是历史占位编造值
- 富临 300432 DEMO 行 0/0：保留但升级为 REAL——真实依据为公告"截至2024年
  12月31日，所使用的保证金余额为0"（未建仓 → 期末名义金额为 0，事实推断链），
  source_quote 挂公告原句
- 裕能/万润 REAL 行不动（真实转录值）
"""
import json
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "riskcase-app"

FULONG_QUOTE = ("关于2025年度证券与衍生品投资情况的专项报告：根据生产经营计划择机开展"
                "最高保证金额度不超过人民币6,000万元的商品期货套期保值业务……"
                "截至2024年12月31日，所使用的保证金余额为0，且在公司董事会审议的额度范围内")


def main():
    p = APP / "data" / "deriv_notes.json"
    dn = json.loads(p.read_text(encoding="utf-8"))
    rows = dn.get("deriv_notes", dn)
    n_demo = 0
    for r in rows:
        if r.get("source_type") in ("DEMO", "DEMO_ASSUMPTION"):
            cid = r.get("company_id")
            if cid == "300432.SZ":
                r["source_type"] = "REAL"
                r["source_quote"] = FULONG_QUOTE
                r["source_ids"] = ["WIND-公告-2026-12-26转录：富临精工专项报告"]
                print(f"{cid}: DEMO 0/0 升级 REAL（公告未建仓事实链）")
            else:
                r["notional_end_100m"] = None
                r["notional_purchased_100m"] = None
                r["source_type"] = "REAL_GAP"
                r["note"] = "仿真名义金额已删除（2026-12-26 案例库纯净化）；期末持仓名义金额未披露，如实缺口"
                print(f"{cid}: DEMO 名义金额已删除 → 缺口")
            n_demo += 1
    dn["deriv_notes"] = rows if isinstance(dn, dict) else rows
    p.write_text(json.dumps(dn, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"处理 DEMO 行 {n_demo} 条")


if __name__ == "__main__":
    main()
