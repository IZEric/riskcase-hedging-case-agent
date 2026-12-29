# -*- coding: utf-8 -*-
"""P0 效果验证维度：毛利率波动率 vs 碳酸锂价格波动率 → 套保效果分类。

方法论（登记参数 2026-12-22）：
  - 企业端：年度毛利率标准差（2021—2025 真实序列，≥3 个真实年度才可算）
  - 商品端：LC 主力结算价日收益年化波动率（2023-07-21 → 2025-12-31，Wind 全序列）
  - 分类：毛利波动 > 8pp 或有负毛利年度 → VOLATILE（利润波动剧烈，效果存疑）
          毛利波动 ≤ 8pp 且无负毛利年度 → STABLE（利润平稳，效果支撑）
          真实年度 < 3 → INSUFFICIENT（样本不足，未验证）
  阈值 8pp 与"利润波动不超过商品波动一半"的经验口径对齐，可依库演进重估。
输出：companies.json 每家写入 effect_verification 块。
运行：python -I 02_脚本与检查/effect_verification_2026-12-22.py
"""
import json
import math
import statistics
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "riskcase-app"

# ── 商品端：LC 主力结算价年化波动率（Wind 全序列） ──
sk = Path.home() / ".agents" / "skills" / "wind-mcp-skill"
settle = {}
for f in ["_wind_lc_daily_p0.json", "_wind_lc_daily_p1.json", "_wind_lc_daily.json"]:
    fp = Path(__file__).resolve().parents[1] / "02_脚本与检查" / f
    j = json.loads(fp.read_text(encoding="utf-8"))
    for dt, v in zip(j.get("dates", []), j["series"].get("结算价(元)", [])):
        settle[dt] = float(v)
sers = sorted(settle.items())
prices = [v for _, v in sers]
rets = [math.log(prices[i] / prices[i - 1]) for i in range(1, len(prices))
        if prices[i - 1] > 0 and prices[i] > 0]
mean_r = sum(rets) / len(rets)
vol_daily = math.sqrt(sum((r - mean_r) ** 2 for r in rets) / len(rets))
li_vol_annual = vol_daily * math.sqrt(252)

# ── 企业端：真实毛利率年度序列波动 ──
fin = json.loads((APP / "data" / "financials.json").read_text(encoding="utf-8"))["financials"]
gm_series = {}
for r in fin:
    if r.get("source_type") == "REAL" and r.get("gross_margin") is not None:
        gm_series.setdefault(r["company_id"], {})[r["year"]] = r["gross_margin"]

def classify(vol_pp, neg_years, n_years):
    if n_years < 3:
        return "INSUFFICIENT_DATA", "真实年度不足 3 年，无法验证"
    if vol_pp > 8 or neg_years > 0:
        return "VOLATILE_UNVERIFIED", "毛利率年度波动超 8pp 或出现负毛利，套保有效性存疑"
    return "STABLE_EFFECTIVE", "毛利率年度波动可控，利润稳定性获支撑"

print(f"碳酸锂 LC 年化波动率（2023-07-21→2025-12-31 日收益口径）: {li_vol_annual:.1%}")
print()
print("=== 企业效果验证 ===")
out = {}
for cid, years in sorted(gm_series.items()):
    ys = sorted(years)
    gms = [years[y] for y in ys]
    if len(gms) < 3:
        cls, note = classify(0, 0, len(gms))
        out[cid] = {"classification": cls, "years": ys, "note": note}
        print(f"{cid}: 年度不足（{ys}）→ {cls}")
        continue
    mean_gm = sum(gms) / len(gms)
    vol_pp = math.sqrt(sum((g - mean_gm) ** 2 for g in gms) / len(gms)) * 100  # 百分点
    neg = sum(1 for g in gms if g < 0)
    cls, note = classify(vol_pp, neg, len(gms))
    out[cid] = {"classification": cls, "gm_vol_pp": round(vol_pp, 2),
                "negative_gm_years": neg, "years": ys, "note": note}
    print(f"{cid}: 毛利波动 {vol_pp:.1f}pp | 负毛利年 {neg} | {cls}")

# ── 写入 companies.json ──
c = Path(APP / "data" / "companies.json")
data = json.loads(c.read_text(encoding="utf-8"))
for comp in data["companies"]:
    cid = comp["company_id"]
    if cid in out:
        e = out[cid]
        comp["effect_verification"] = {
            "metric": "年度毛利率标准差（pp，2021—2025 真实序列）",
            "gm_volatility_pp": e.get("gm_vol_pp"),
            "negative_gm_years": e.get("negative_gm_years", 0),
            "years_covered": e.get("years", []),
            "classification": e["classification"],
            "classification_note": e["note"],
            "lithium_vol_benchmark": round(li_vol_annual, 4),
            "source": "Wind Alice（财务）× Wind Alice LC 结算价序列（商品）",
            "registered_param": "阈值 8pp / 负毛利年（2026-12-22 登记，可依库演进重估）",
        }
c.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print()
print("effect_verification 已写入 companies.json")
