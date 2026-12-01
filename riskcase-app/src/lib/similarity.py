# src/lib/similarity.py
"""相似度硬门槛与归一化公式（纯函数模块，不依赖 llm/store）。

参数来源：《RiskCase_输入输出与相似度量化方案_2026-11-20》§4.4—4.7
（五维十五指标、归一化公式、缺失值处理与覆盖率、维度权重与分档）。
这些参数属于相似度框架登记参数：**任何改动须登记版本**（generation_id
换一次，历史匹配结果可追溯复现）——数值一个都不能改，改动是负责人的决定权。

版本登记（改动在此追加，不改历史行）：
- v1（2026-12-01，Task 3）：初版常量与六函数。
  G2 方向门槛 v1 按"主要腿"判等 direction_code（负责人 2026-12-01 批准登记）；
  G1 商品同链 v1 按字符串判等（产业链扩展为二期）。
  D_SCALE 的"运行期取案例库极差、极差 0 回退"接线在 Task 5，本模块只给常量与回退值。
- v2（2026-12-01，Task 4）：追加红线常量 RED_LINES 与红线判定、采纳矩阵
  （red_line_status / adoption_action，方案 §4.4 红线四线值）。
  红线为定性结论、fail-closed：DEMO_ASSUMPTION 年度记录直接整体 unknown
  （仿真数据不得驱动红线结论，控制器 2026-12-01 裁定）。
"""

import math

# ---------------------------------------------------------------------------
# 常量（方案 §4.4 指标 β、§4.7 AHP 维度权重；改动须登记版本）
# ---------------------------------------------------------------------------

# 维度权重（方案 §4.7 AHP，CR ≈ 0.01 < 0.1）
WEIGHTS = {"A": 0.32, "B": 0.20, "C": 0.28, "D": 0.10, "E": 0.10}

# 维度内指标 β（方案 §4.4 各指标表；D1/D2/D3 各 1/3）
BETAS = {
    "A": {"A3": 0.6, "A4": 0.4},
    "B": {"B1": 0.5, "B2": 0.2, "B3": 0.3},
    "C": {"C1": 0.4, "C2": 0.3, "C3": 0.15, "C4": 0.15},
    "D": {"D1": 1 / 3, "D2": 1 / 3, "D3": 1 / 3},
    "E": {"E1": 0.4, "E2": 0.3, "E3": 0.3},
}

# 尺度参数过渡值 d（方案 §4.5 注：C1 0.30、C2 0.50，随校准改为分布 IQR、下限 0.05）
D_SCALE = {"C1": 0.30, "C2": 0.50}

# 其余数值型指标（B1/B2/C3/C4/D1—D3/E3）运行期取案例库极差（max − min）；
# 极差取不到或极差为 0 时用此回退值（完整契约，Task 5 接线时使用）。
D_SCALE_FALLBACK = {
    "B1": 0.10,
    "B2": 1.0,
    "C3": 0.30,
    "C4": 0.10,
    "D1": 0.15,
    "D2": 0.05,
    "D3": 0.05,
    "E3": 0.05,
}


# ---------------------------------------------------------------------------
# 硬门槛（方案 §4.4：G1 商品同链、G2 方向同侧，不过直接出局，不进打分）
# ---------------------------------------------------------------------------

def gate(target: dict, case: dict) -> str:
    """硬门槛判定，返回 "PASS" / "G1_FAIL" / "G2_FAIL"。

    G1 商品同链：v1 按 commodity 字符串判等（产业链扩展是二期）。
    G2 方向同侧：v1 按"主要腿"direction_code 判等（已登记版本变更）。
    先判 G1 再判 G2；任一侧缺失视为不同，判 FAIL（缺失不放行，
    fail-closed：G1/G2 一票否决，未知不得默认为允许——含两侧同缺）。
    """
    g1_t = target.get("commodity")
    g1_c = case.get("commodity")
    if g1_t is None or g1_c is None or g1_t != g1_c:
        return "G1_FAIL"
    g2_t = target.get("direction_code")
    g2_c = case.get("direction_code")
    if g2_t is None or g2_c is None or g2_t != g2_c:
        return "G2_FAIL"
    return "PASS"


# ---------------------------------------------------------------------------
# 归一化公式（方案 §4.5，全部映射到 0—1）
# ---------------------------------------------------------------------------

def norm_numeric(x_t, x_c, d) -> float:
    """数值型（§4.5 公式①）：s = exp(−|x_t − x_c| / d)。

    任一参数为 None → None（缺失语义，不是 0，不插补）。
    d 非正数视为尺度不可用，同样按缺失处理（正常运行期 d 由
    D_SCALE/D_SCALE_FALLBACK 或库极差给出，恒为正）。
    """
    if x_t is None or x_c is None or d is None:
        return None
    if d <= 0:
        return None
    return math.exp(-abs(x_t - x_c) / d)


def norm_ordinal(level_t, level_c, k) -> float:
    """有序等级型（§4.5，A4/B3，k 级）：s = 1 − |级差| / (k − 1)。

    3 级锚点：同级 1.0，差一级 0.5，差两级 0。
    任一等级为 None → None；k ≤ 1 无级差定义，按缺失处理。
    """
    if level_t is None or level_c is None:
        return None
    if not k or k <= 1:
        return None
    return 1 - abs(level_t - level_c) / (k - 1)


def norm_percentile(p_t, p_c) -> float:
    """分位型（§4.5，E1/E2）：s = 1 − |分位_t − 分位_c|。

    任一参数为 None → None。
    """
    if p_t is None or p_c is None:
        return None
    return 1 - abs(p_t - p_c)


# ---------------------------------------------------------------------------
# 缺失值处理与覆盖率（方案 §4.6：缺失跳过重算 β，不插补、不填 0）
# ---------------------------------------------------------------------------

def coverage_of(scores: dict[str, float | None], betas: dict[str, float]) -> float:
    """案例级数据覆盖率 = 已算指标 β 之和 ÷ 全部指标 β 之和。

    分母为 0 → 0.0（不抛异常）。scores 中取不到键或值为 None 均算缺失。
    """
    total = sum(b for b in betas.values())
    covered = sum(beta for code, beta in betas.items() if scores.get(code) is not None)
    if total == 0:
        return 0.0
    return covered / total


def dim_score(scores: dict[str, float | None], betas: dict[str, float]) -> float | None:
    """维度分：缺失跳过，S_维 = Σ(β_i × s_i) / Σ(β_i)，只对有值的 i 求和。

    全部指标缺失 → None（该维度无分，不是 0 分）。
    """
    weighted = 0.0
    beta_sum = 0.0
    for code, beta in betas.items():
        s = scores.get(code)
        if s is None:
            continue
        weighted += beta * s
        beta_sum += beta
    if beta_sum == 0:
        return None
    return weighted / beta_sum


# ---------------------------------------------------------------------------
# 红线状态与采纳矩阵（方案 §4.4 红线四线值；改动须登记版本）
# ---------------------------------------------------------------------------

# 红线四线：C1 < 1% 或 C2 < 2% 为低配；C1 > 150% 或 C2 > 300% 为超配。
# 严格不等式：恰好等于红线值归 clear 侧（比较前 round(v, 4)）。
RED_LINES = {"c1_low": 0.01, "c2_low": 0.02, "c1_high": 1.50, "c2_high": 3.00}


def red_line_status(yearly: list[dict]) -> str:
    """红线判定，返回 "hit" / "clear" / "unknown"。

    条目结构：{year, c1, c2, zero_disclosed, source_type}，逐年判定，跨年汇总。

    判定顺序（控制器 2026-12-01 裁定）：
    0. 无任何年度数据 → unknown（fail-closed，"全部可算"不成立于零年度）。
    1. 仿真拒绝（最优先，先于一切 hit 判定）：任一条目
       source_type == "DEMO_ASSUMPTION" → 直接整体 unknown，与条目顺序
       无关（真实年 hit 也不放行）。红线是定性结论，fail-closed，仿真
       数据不得驱动红线结论（与 coverage 允许仿真参与不同）。
    2. 真实零与缺失严格分离：zero_disclosed=True → 该年披露零持仓，
       c1/c2 的 None 按 0 计（0 < 1% 触低配线 → hit 路径）；
       缺失（None 且未声明零持仓）不按 0 计，对齐 §4.6 不插补纪律。
       仅一项可算的年度：可算项先判线——触线 → 该年 hit（缺失项不能
       掩盖已检出的触线，方案 §4.4：unknown 仅当"仅一项可算且未触线，
       另一项无法排除触线"）；未触线 → 该年 unknown 贡献。
    3. 任一年四线任触 → 整体 hit（跨年：任一年触线即整体 hit）。
    4. 有 unknown 贡献且未触线 → unknown；全部年度可算且四线未触 → clear。

    边界：比较前 round(v, 4)，严格不等式（恰好 1%/2%/150%/300% 归 clear 侧）。
    """
    if not yearly:
        return "unknown"
    # 仿真拒绝先于一切判定（控制器 2026-12-01 裁定）：任何条目是仿真就
    # 整体 unknown，与条目顺序无关（真实年触线也不放行）。
    if any(rec.get("source_type") == "DEMO_ASSUMPTION" for rec in yearly):
        return "unknown"
    unknown_contrib = False
    for rec in yearly:
        c1 = rec.get("c1")
        c2 = rec.get("c2")
        if rec.get("zero_disclosed"):
            # 真实零：附注明确零持仓，None 按 0 计（0 触低配线 → hit），不是缺失
            if c1 is None:
                c1 = 0.0
            if c2 is None:
                c2 = 0.0
        missing = False
        touched = False
        for v, lo_key, hi_key in ((c1, "c1_low", "c1_high"),
                                  (c2, "c2_low", "c2_high")):
            if v is None:
                missing = True
                continue
            r = round(v, 4)
            if r < RED_LINES[lo_key] or r > RED_LINES[hi_key]:
                touched = True
        if touched:
            return "hit"
        if missing:
            unknown_contrib = True
    if unknown_contrib:
        return "unknown"
    return "clear"


def adoption_action(band: str, red_line: str) -> str:
    """采纳矩阵：相似度分档 × 红线状态 → 采纳建议。

    高/中相似 × hit    → 反面教材，进 case_records 首位
    高/中相似 × clear  → 正面参考，进 case_records
    高/中相似 × unknown → 进 case_records，transfer_boundary 注明质量未定级
    低相似             → 行业背景参考（不看红线）
    （S < 0.35 出局在门槛/分档层处理，不进本矩阵——Task 5 接线。）
    """
    if band == "低相似":
        return "行业背景参考"
    if red_line == "hit":
        return "反面教材，进 case_records 首位"
    if red_line == "clear":
        return "正面参考，进 case_records"
    return "进 case_records，transfer_boundary 注明质量未定级"
