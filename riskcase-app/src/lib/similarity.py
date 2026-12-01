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
