# src/tests/test_similarity.py
import math

import pytest
from src.lib.similarity import (gate, norm_numeric, norm_ordinal,
                                coverage_of, dim_score, WEIGHTS, BETAS)

def test_norm_numeric_anchors():
    assert norm_numeric(0.5, 0.5, 0.3) == 1.0
    assert norm_numeric(0.5, 0.8, 0.3) == pytest.approx(math.exp(-1), abs=1e-4)  # 差一个 d ≈ 0.368

def test_norm_ordinal_3level():
    assert norm_ordinal(1, 1, 3) == 1.0
    assert norm_ordinal(1, 2, 3) == 0.5
    assert norm_ordinal(1, 3, 3) == 0.0

def test_gate_rules():
    t = {"commodity": "碳酸锂", "direction_code": "INPUT_COST"}
    assert gate(t, {"commodity": "碳酸锂", "direction_code": "INPUT_COST"}) == "PASS"
    assert gate(t, {"commodity": "铜", "direction_code": "INPUT_COST"}) == "G1_FAIL"
    assert gate(t, {"commodity": "碳酸锂", "direction_code": "OUTPUT_REVENUE"}) == "G2_FAIL"

def test_gate_missing_is_fail_closed():
    # fail-closed：任一侧缺失即拦截；两侧同缺不得因 None==None 放行（审查 Important，控制器裁定）
    t = {"commodity": "碳酸锂", "direction_code": "INPUT_COST"}
    assert gate({}, {}) == "G1_FAIL"  # 两侧全缺 → 首门 G1 拦截
    assert gate(t, {"direction_code": "INPUT_COST"}) == "G1_FAIL"  # 案例侧 commodity 缺失
    assert gate({"direction_code": "INPUT_COST"}, t) == "G1_FAIL"  # 目标侧 commodity 缺失
    assert gate({"commodity": "碳酸锂"}, {"commodity": "碳酸锂"}) == "G2_FAIL"  # direction_code 缺失

def test_missing_indicator_reweights():
    # C 维：C1 缺失，C2=0.5(β0.3)、C3=1.0(β0.15)、C4=1.0(β0.15)
    # → (0.3×0.5 + 0.15×1.0 + 0.15×1.0)/(0.3+0.15+0.15) = 0.45/0.6 = 0.75
    # （原 brief 断言 0.5 的算式漏了 C2 的贡献 0.3×0.5=0.15，按方案 §4.6 公式修正）
    s = dim_score({"C1": None, "C2": 0.5, "C3": 1.0, "C4": 1.0}, BETAS["C"])
    assert s == pytest.approx(0.75)

def test_zero_denominator_coverage_zero():
    assert coverage_of({"C1": None}, BETAS["C"]) == 0.0

def test_weights_pinned():
    assert WEIGHTS == {"A": 0.32, "B": 0.20, "C": 0.28, "D": 0.10, "E": 0.10}
