# -*- coding: utf-8 -*-
"""E1/E2 分位计算：LC 主力连续价格分位与 20 日已实现波动率分位。
规则（《相似度框架使用流程》2.6 节）：
  - 参照窗口 = 2023-07-21（LC 上市）至基准日，无前视
  - 单日分位 = 窗口内 ≤ 该值的观测占比（经验分布 ECDF）
  - 案例期分位 = 期内每个交易日分位的中位数（期内至少 20 个观测）
  - E1/E2 s = 1 - |分位_t - 分位_c|
输入：RiskCase_B类市场数据_v1.xlsx 的 02_历史序列（LC.GFE 主力连续）
输出：02_脚本与检查/检查输出/e1_e2_calc.txt
"""
import math
from pathlib import Path

import pandas as pd

ROOT = Path(r"d:/同步安装包/AI Agent 工程/Week13-风险案例智能体RiskCase Agent")
XLSX = ROOT / "RiskCase/02_数据成品/RiskCase_B类市场数据_v1.xlsx"
OUT = ROOT / "02_脚本与检查/检查输出/e1_e2_calc.txt"
START = pd.Timestamp("2023-07-21")

lines = []
def log(s=""):
    print(s)
    lines.append(str(s))

raw = pd.read_excel(XLSX, sheet_name="02_历史序列", header=None)
header_row = None
for i in range(min(6, len(raw))):
    if raw.iloc[i].astype(str).str.contains("instrument_code", na=False).any():
        header_row = i
        break
if header_row is None:
    raise SystemExit("前 6 行内未找到 instrument_code 表头行，请人工核对")
book = pd.read_excel(XLSX, sheet_name="02_历史序列", header=header_row)
log(f"02_历史序列 表头位于第 {header_row + 1} 行；列名：{list(book.columns)}")

def find_col(*keys):
    for c in book.columns:
        name = str(c).strip()
        if all(k in name for k in keys):
            return c
    return None

c_instr = find_col("instrument") or find_col("合约")
c_ind = find_col("indicator") or find_col("指标")
c_date = find_col("observed") or find_col("日期")
c_val = find_col("value") or find_col("值")
log(f"识别列：instrument={c_instr} | indicator={c_ind} | date={c_date} | value={c_val}")
if not all([c_instr, c_ind, c_date, c_val]):
    raise SystemExit("列名识别失败，请人工核对 02_历史序列 的表头")

df = book[[c_instr, c_ind, c_date, c_val]].copy()
df.columns = ["instr", "ind", "date", "value"]
df = df[df["instr"].astype(str).str.contains("LC.GFE", na=False)]
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df["value"] = pd.to_numeric(df["value"], errors="coerce")
df = df.dropna(subset=["date", "value"])
log(f"LC.GFE 行数：{len(df)}；指标种类：{sorted(set(df['ind'].astype(str)))}")

# 价格口径：优先结算价，缺则收盘价
price_field = None
for pref in ("settle", "close", "结算", "收盘"):
    hit = df[df["ind"].astype(str).str.contains(pref, case=False, na=False)]
    if len(hit) >= 200:
        price_field = str(hit["ind"].iloc[0])
        px = hit.sort_values("date").drop_duplicates(subset="date", keep="last")
        break
if px is None:
    raise SystemExit("未找到结算价/收盘价序列")
log(f"采用价格口径：{price_field}（优先结算价）")

px = px[(px["date"] >= START)].reset_index(drop=True)
n = len(px)
as_of = px["date"].max()
log(f"参照窗口：{START.date()} 至 {as_of.date()}，共 {n} 个交易日（无前视：不含基准日之后数据）")

def ecdf_value(series, x):
    """单日分位：窗口内 <= x 的观测占比"""
    return float((series <= x).mean())

last_date = px["date"].iloc[-1]
last_px = float(px["value"].iloc[-1])
p_t = ecdf_value(px["value"], last_px)
log("")
log("== E1 价格分位（目标侧：基准日） ==")
log(f"基准日 {last_date.date()} 结算价 = {last_px:,.0f} 元/吨")
log(f"分位 = 窗口内 <= {last_px:,.0f} 的占比 = {int(round(p_t * n))}/{n} = {p_t:.3f}")
log(f"窗口价格范围：min {px['value'].min():,.0f}（{px.loc[px['value'].idxmin(),'date'].date()}）"
    f" ~ max {px['value'].max():,.0f}（{px.loc[px['value'].idxmax(),'date'].date()}）")

# 20 日已实现波动率
log("")
log("== E2 波动分位（目标侧：基准日） ==")
r = px["value"].astype(float).apply(lambda v: math.nan)  # placeholder
rets = [math.nan] + [math.log(px["value"].iloc[i] / px["value"].iloc[i - 1])
                     for i in range(1, n)]
px["ret"] = rets
vol = px["ret"].rolling(20).std() * math.sqrt(252)
vol_ok = vol.dropna()
log(f"20 日年化波动率序列：{len(vol_ok)} 个点（首个点需要 21 个交易日）")
v_t_raw = float(vol_ok.iloc[-1])
v_t = ecdf_value(vol_ok, v_t_raw)
log(f"基准日 20 日年化波动率 = {v_t_raw:.2%}")
log(f"分位 = {int(round(v_t * len(vol_ok)))}/{len(vol_ok)} = {v_t:.3f}")

# 案例期：期内每日分位的中位数
log("")
log("== 案例期分位（案例侧：期内每日分位的中位数，最少 20 个观测） ==")
px["pct"] = [ecdf_value(px["value"], v) for v in px["value"]]
px["vol"] = vol
px["vol_pct"] = [ecdf_value(vol_ok, v) if not (isinstance(v, float) and math.isnan(v)) else math.nan
                 for v in px["vol"]]

periods = {
    "2023-08-01..2023-12-31（上市初段）": ("2023-08-01", "2023-12-31"),
    "2024 全年": ("2024-01-01", "2024-12-31"),
    "2025 全年": ("2025-01-01", "2025-12-31"),
    "2024-07-01..2025-06-30（深谷候选段）": ("2024-07-01", "2025-06-30"),
}
for name, (a, b) in periods.items():
    seg = px[(px["date"] >= pd.Timestamp(a)) & (px["date"] <= pd.Timestamp(b))]
    if len(seg) < 20:
        log(f"{name}: 观测 {len(seg)} 个 < 20 → 缺失")
        continue
    med_p = seg["pct"].median()
    med_v = seg["vol_pct"].median()
    log(f"{name}: {len(seg)} 日；价格分位中位 = {med_p:.3f}；波动分位中位 = {med_v:.3f}")

log("")
log("== E1/E2 s 演算（s = 1 - |分位_t - 分位_c|，用上面真实分位代入） ==")
for name, (a, b) in periods.items():
    seg = px[(px["date"] >= pd.Timestamp(a)) & (px["date"] <= pd.Timestamp(b))]
    if len(seg) < 20:
        continue
    med_p = float(seg["pct"].median())
    med_v = float(seg["vol_pct"].median())
    log(f"{name}: E1 s = 1 - |{p_t:.3f} - {med_p:.3f}| = {1 - abs(p_t - med_p):.3f}；"
        f"E2 s = 1 - |{v_t:.3f} - {med_v:.3f}| = {1 - abs(v_t - med_v):.3f}")

OUT.write_text("\n".join(lines), encoding="utf-8")
print(f"\n已输出：{OUT}")
