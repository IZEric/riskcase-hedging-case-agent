"""套保策略画像层测试（v14 D，老师问题 4）：标签判定 / 结构要素 / 学习建议。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.lib.hedge_strategy import (  # noqa: E402
    build_learning_advice, infer_strategy,
)

DATA = Path(__file__).resolve().parents[2] / "data"


def _store(case_id, cg1=1.0, cg2=0.30, cg3_n=5, cg4=("期货", "期权"), cg5=0.8,
           deriv_c1=None, zero=False, margin=False):
    store = {"c_governance": {"companies": {case_id: {
        "cg1_system": {"level": cg1},
        "cg2_commitment": {"ratio": cg2},
        "cg3_continuity": {"n_years": cg3_n, "score": min(cg3_n / 3, 1.0)},
        "cg4_instruments": {"instruments": list(cg4)},
        "cg5_result": {"score": cg5},
    }}}, "deriv_notes": [], "companies": [],
           "financials": [{"company_id": case_id, "year": 2025, "cost_total_100m": 1.0}]}
    if deriv_c1 is not None or zero:
        store["deriv_notes"].append({"company_id": case_id, "year": 2025,
                                     "notional_end_100m": deriv_c1,
                                     "notional_purchased_100m": None,
                                     "zero_disclosed": zero, "source_type": "REAL"})
    company = {"company_id": case_id, "company_name": case_id,
               "effect_verification": {"classification":
                   "STABLE_EFFECTIVE" if cg5 >= 0.6 else "VOLATILE_UNVERIFIED"}}
    if margin:
        company["actual_margin_balance"] = {"series": [
            {"as_of": "2024-12-31", "margin_balance_yi": 4.2}]}
    return store, company


def test_institutional_steady():
    """制度化稳健型：制度+连续+效果稳——好同学。"""
    store, company = _store("A.SZ", cg1=1.0, cg3_n=5, cg5=0.8)
    p = infer_strategy("A.SZ", company, store)
    assert p["strategy_label"] == "制度化稳健型"
    assert p["good_or_bad"] == "好同学"
    assert "熨平" in p["why"] or "制度化执行" in p["why"]
    assert any("连续 5 年" in x for x in p["practices"])


def test_paper_commitment():
    """纸面承诺型：授权高+无持仓证据+结果差——坏同学。"""
    store, company = _store("B.SZ", cg2=0.45, cg5=0.0, cg3_n=4)
    p = infer_strategy("B.SZ", company, store)
    assert p["strategy_label"] == "纸面承诺型"
    assert p["good_or_bad"] == "坏同学"
    assert "授权与执行脱节" in p["why"]


def test_zero_position():
    """零建仓型：真实披露零持仓——最差。"""
    store, company = _store("C.SZ", deriv_c1=0, zero=True)
    p = infer_strategy("C.SZ", company, store)
    assert p["strategy_label"] == "零建仓型"
    assert "从未建仓" in p["why"] or "零持仓" in p["why"]


def test_over_hedge():
    """高配投机型：金标准覆盖率超超配线。"""
    store, company = _store("D.SZ", deriv_c1=2.0, cg5=0.7)
    p = infer_strategy("D.SZ", company, store)
    assert p["strategy_label"] == "高配投机型"
    assert "套保仓位放大亏损" in p["why"]


def test_low_under_exposed():
    """低配裸露型：覆盖率低于线 + 结果差。"""
    store, company = _store("E.SZ", deriv_c1=0.004, cg5=0.1)
    p = infer_strategy("E.SZ", company, store)
    assert p["strategy_label"] == "低配裸露型"


def test_insufficient_data():
    """待观察型：无治理数据不硬判。"""
    store = {"c_governance": {"companies": {}}, "deriv_notes": [], "companies": []}
    company = {"company_id": "F.SZ", "company_name": "F"}
    p = infer_strategy("F.SZ", company, store)
    assert p["strategy_label"] == "待观察型"


def test_learning_advice_says_structure():
    """学习建议必须说清"学习怎样的结构"——含具体结构值与差异（负责人要求）。"""
    store, _ = _store("300074.SZ", cg1=1.0, cg2=0.45, cg3_n=6,
                      cg4=("期货", "期权", "掉期"), cg5=0.85)
    company_g = {"company_id": "300074.SZ", "company_name": "标杆企业",
                 "effect_verification": {"classification": "STABLE_EFFECTIVE"}}
    store["companies"].append(company_g)
    store["c_governance"]["companies"]["300074.SZ"] = store["c_governance"]["companies"].pop("300074.SZ")
    exp = {"company_id": "999.SZ", "company_name": "用户企业",
           "direction_code": "INPUT_COST", "hedging_started": "已开展",
           "c1": 0.05,
           "target": {"indicators": {"CG2": 0.10, "C4_years_disclosed": 1, "CG4": 0.5}},
           "scenario": {"business_scenario": "optimistic"}}
    result = {"referenceable": [{"company_id": "300074.SZ", "company_name": "标杆企业",
                                 "total_score": 0.9}],
              "not_referenceable": []}
    adv = build_learning_advice(exp, result, store)
    assert adv["advice"][0]["role"] == "标杆结构（向它学什么）"
    w = adv["advice"][0]["wording"]
    assert "授权承诺强度" in w and "45%" in w          # 结构具体值
    assert "连续 6 年" in w
    assert "您的差异" in w or "差异" in w
    assert adv["advice"][0]["diffs"]                   # 差异点清单在案
