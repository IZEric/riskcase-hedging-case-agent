# -*- coding: utf-8 -*-
"""套保策略画像层（v14 D，老师问题 4）：从库内数据确定性推断每家企业的
套保策略结构，回答"好同学/坏同学好在哪里、坏在哪里、向谁学什么"。

全部输入来自已库数据（c_governance 治理专表 / deriv_notes 金标准 /
effect_verification 效果验证），零 LLM；推断规则确定性、可审计。

策略类型标签（规则判定）：
- 制度化稳健型：制度齐备 + 连续披露 + 效果验证平稳——好同学
- 稳健覆盖型：覆盖率带内 + 无明显瑕疵——好同学
- 高配投机型：金标准覆盖率超超配线——坏同学（投机敞口）
- 零建仓型：真实披露零持仓/零保证金——最差（完全裸露）
- 纸面承诺型：授权承诺高 + 无实际持仓证据 + 财务结果剧烈波动——坏同学
- 低配裸露型：金标准覆盖率低于低配线——坏同学
- 待观察型：数据不足（新入库等）——不下结论

学习建议（负责人要求）：必须说清"学习怎样的结构"——输出该企业结构化
要素的具体值（授权比率 / 连续年数 / 工具组合 / 效果得分）+ 与用户企业
对应值的差异点 + 可操作做法清单（只从公告披露过的事实提炼，注明出处）。
"""
from __future__ import annotations

TARGET_CN_FIELDS = {
    "B1": "碳酸锂成本占比", "B2": "营业总收入", "B3": "采购模式",
    "CG1": "套保制度披露", "CG2": "套保授权承诺强度", "CG3": "连续披露年数得分",
    "CG4": "套保工具组合", "C1": "年末覆盖率（金标准）", "C2": "年内动用覆盖率（金标准）",
}


def _pct(v, digits: int = 1) -> str:
    return "—" if v is None else f"{round(float(v) * 100, digits):g}%"


def _pct_num(v) -> float | None:
    return None if v is None else round(float(v) * 100, 1)


def _real_deriv_rows(store: dict, case_id: str) -> list[dict]:
    """该企业的真实衍生品附注行（仿真行不参与策略推断）。"""
    return [r for r in (store.get("deriv_notes") or [])
            if r.get("company_id") == case_id
            and r.get("source_type") not in ("DEMO_ASSUMPTION",)]


def _operation_narrative(case_id: str, store: dict, cost_total: float | None) -> tuple[list[str], bool]:
    """从真实附注/保证金序列推断具体操作特征（老师要求：说清具体操作）。

    返回（操作叙述列表, 有实际动用证据）。
    """
    rows = sorted(_real_deriv_rows(store, case_id), key=lambda r: r.get("year") or 0)
    notes: list[str] = []
    has_activity = False
    for r in rows:
        year = r.get("year")
        bought, end_pos = r.get("notional_purchased_100m"), r.get("notional_end_100m")
        if bought is None and end_pos is None:
            continue
        has_activity = has_activity or bool(bought) or bool(end_pos)
        if bought and end_pos is not None and bought > 0 and end_pos / bought < 0.15:
            notes.append(f"{year} 年内买入名义金额 {bought:g} 亿元、期末持仓仅 {end_pos:g} 亿元"
                         "——年内多次买入并平仓的高频滚动操作，而非长期持有对冲")
        elif bought and end_pos is not None and end_pos >= bought * 0.5 and end_pos > 0.05:
            notes.append(f"{year} 年内买入 {bought:g} 亿元、期末仍持有 {end_pos:g} 亿元——持续持有型覆盖")
        elif end_pos == 0 and not bought:
            notes.append(f"{year} 年期末持仓为零、年内无购入记录——未实际动用衍生品")
        elif bought or end_pos:
            notes.append(f"{year} 年内买入 {bought or 0:g} 亿元、期末持仓 {end_pos or 0:g} 亿元")
    # 保证金实际投入序列（actual_margin_balance）
    mb = []
    for c in (store.get("companies") or []):
        if c.get("company_id") == case_id:
            mb = (c.get("actual_margin_balance") or {}).get("series") or []
            break
    if mb:
        first, last = mb[0], mb[-1]
        has_activity = True
        notes.append(f"实际保证金投入：{first.get('as_of', '')[:4]} 年 {first.get('margin_balance_yi')} 亿元"
                     + (f" → {last.get('as_of', '')[:4]} 年 {last.get('margin_balance_yi')} 亿元"
                        if len(mb) > 1 else ""))
    # 附注原文里的特殊表述（点价结算等——采购模式层面的套保结构）
    for r in rows:
        q = r.get("source_quote") or ""
        if "点价结算" in q:
            notes.append("原料采购采用点价结算（基差定价）模式——现货采购价格直接挂钩期货盘面，"
                         "期货端保证金投入较小（附注披露点价结算合约与期货/期权保证金）")
            break
    return notes, has_activity


def infer_strategy(case_id: str, company: dict, store: dict) -> dict:
    """单企业策略画像（确定性推断，v14c：具体操作 + 坏因差异化 + 术语人话化）。"""
    cg = (store.get("c_governance") or {}).get("companies") or {}
    rec = cg.get(case_id) or {}
    cg1 = (rec.get("cg1_system") or {}).get("level")
    cg2 = (rec.get("cg2_commitment") or {}).get("ratio")
    cg3_n = (rec.get("cg3_continuity") or {}).get("n_years") or 0
    cg4_items = (rec.get("cg4_instruments") or {}).get("instruments") or []
    cg5 = (rec.get("cg5_result") or {}).get("score")
    ev = (company.get("effect_verification") or {}).get("classification")
    gm_vol = (company.get("effect_verification") or {}).get("gm_volatility_pp")
    fin_rows = [r for r in (store.get("financials") or [])
                if r.get("company_id") == case_id and r.get("cost_total_100m")]
    cost_total = max(fin_rows, key=lambda r: r.get("year") or 0).get("cost_total_100m") if fin_rows else None
    ops, has_activity = _operation_narrative(case_id, store, cost_total)

    # 金标准覆盖率（deriv_notes 真实行）：名义金额 ÷ 同年营业成本 → 覆盖率口径
    c1_real = None
    zero_real = False
    margin_balance = (company.get("actual_margin_balance") or {}).get("series") or []
    for r in (store.get("deriv_notes") or []):
        if r.get("company_id") != case_id:
            continue
        if r.get("source_type") == "DEMO_ASSUMPTION":
            continue
        c1 = r.get("notional_end_100m")
        if c1 == 0 or r.get("zero_disclosed"):
            zero_real = True
        if c1 is not None:
            year_cost = next((f.get("cost_total_100m") for f in (store.get("financials") or [])
                              if f.get("company_id") == case_id and f.get("year") == r.get("year")
                              and f.get("cost_total_100m")), cost_total)
            if year_cost:
                c1_real = c1 / year_cost     # 覆盖率（与红线同口径）

    structure = {
        "system_disclosure": ({0.0: "未披露制度", 0.5: "有公告未提及制度", 1.0: "制度齐备"}.get(
            cg1, "未披露制度") if cg1 is not None else "未披露制度"),
        "authorized_ratio_pct": _pct_num(cg2),
        "consecutive_years": cg3_n,
        "instruments": cg4_items,
        "effect_score_pct": _pct_num(cg5),
        "effect_classification": ev,
        "real_position_evidence": (bool(margin_balance) or c1_real is not None or zero_real),
    }

    practices = []
    if "期权" in cg4_items:
        practices.append("在期货基础上引入期权管理价格非线性风险（公告披露工具组合含期权）")
    if "掉期" in cg4_items or "远期" in cg4_items:
        practices.append("配合掉期/远期工具覆盖现货节奏（公告披露工具组合）")
    if cg3_n >= 3:
        practices.append(f"连续 {cg3_n} 年逐年披露套保方案——制度化执行而非临时操作"
                         "（公告逐年统计）")
    if cg1 == 1.0:
        practices.append("设有正式套保管理制度并经审议（公告披露制度文件）")
    if margin_balance:
        latest_mb = margin_balance[-1]
        practices.append(f"定期披露实际保证金投入（期末余额 {latest_mb.get('margin_balance_yi')} 亿，"
                         f"截至 {latest_mb.get('as_of')}）——承诺落实到持仓的证据")
    if c1_real is not None and not zero_real:
        practices.append("实际持仓名义金额披露完整（附注可查证）")

    # 标签判定（顺序敏感：先判极端坏 → 再判好 → 兜底待观察）
    # v14b：结果信号以毛利波动结果代理（cg5）为主——历史分类标签（含负毛利年
    # 触发的 VOLATILE）仅在其缺失时兜底；两信号冲突时结果优先（如国轩毛利
    # 波动 0.9pp 板块最稳但因 2021 微负毛利被归 VOLATILE）
    ev_bad = (cg5 <= 0.2) if cg5 is not None else (ev == "VOLATILE_UNVERIFIED")
    label, why = None, None
    # v14c：坏因差异化素材——授权额度与成本的量级关系（人话表述）
    auth_yi = ((rec.get("cg2_commitment") or {}).get("contract_cap_yi")
               or (rec.get("cg2_commitment") or {}).get("margin_cap_yi"))
    auth_scale_txt = None
    if auth_yi is not None and cost_total:
        ratio_pct = auth_yi / cost_total * 100
        if ratio_pct < 2:
            auth_scale_txt = (f"套保授权额度仅 {auth_yi:g} 亿元，约为年营业成本的 {ratio_pct:.1f}%"
                              "——相对经营规模，这个额度杯水车薪，即便全额执行也难以覆盖价格波动")
        elif ratio_pct < 10:
            auth_scale_txt = (f"套保授权额度 {auth_yi:g} 亿元，约为年营业成本的 {ratio_pct:.1f}%——"
                              "额度规模偏小")
        else:
            auth_scale_txt = f"套保授权额度 {auth_yi:g} 亿元，约为年营业成本的 {ratio_pct:.0f}%"
    gm_vol_txt = (f"同期毛利率年度波动高达 {gm_vol:g} 个百分点"
                  "（碳酸锂价格年化波动约 34%——利润几乎未被保护）" if gm_vol else "")

    if zero_real:
        label = "零建仓型"
        why = ("真实披露零持仓——从未建仓，价格波动完全裸露。"
               + (f"更深一层：{auth_scale_txt}，说明其套保体系停留在制度与公告层面，"
                  "从未进入实际执行。" if auth_scale_txt else "")
               + (" 且毛利率年度波动 " + f"{gm_vol:g} 个百分点，波动完全由市场承担。" if gm_vol else ""))
    elif c1_real is not None and c1_real > 1.5:
        label = "高配投机型"
        why = (f"年末覆盖率 {_pct(c1_real)}，超过超配线——持仓规模超出实际经营需要，"
               "价格反向波动时套保仓位放大亏损。")
    elif c1_real is not None and c1_real < 0.01:
        label = "低配裸露型"
        why = (f"年末覆盖率仅 {_pct(c1_real)}，远低于低配线"
               + ("，" + (gm_vol_txt + "——" if gm_vol else "且毛利率波动剧烈——")
                  + "薄利、低覆盖叠加，价格风险直接穿透利润。" if gm_vol or ev_bad else "。")
               + (" 具体操作：" + "；".join(ops)) if ops else "")
    elif label is None and (cg2 is not None and cg5 is not None and cg5 <= 0.2
                            and ev_bad and not structure["real_position_evidence"]):
        label = "纸面承诺型"
        why = (f"授权公告连年发布" + (f"（{auth_scale_txt}）" if auth_scale_txt else "")
               + f"，但找不到实际建仓的证据，且{gm_vol_txt or '毛利率剧烈波动'}"
               "——公告在发、额度在批、仓位查无实据。坏在\"授权与执行脱节\"。"
               + (" 具体操作上：" + "；".join(ops) if ops else ""))
    elif label is None and cg1 == 1.0 and cg3_n >= 3 and not ev_bad:
        label = "制度化稳健型"
        why = (f"制度齐备、连续 {cg3_n} 年逐年披露套保方案"
               + (f"，且毛利率年度波动仅 {gm_vol:g} 个百分点（碳酸锂同期年化波动约 34%），"
                  "利润波动被明显熨平——覆盖结构制度化执行。" if gm_vol else "——制度化执行。"))
        why += (" 具体操作：" + "；".join(ops)) if ops else ""
    elif label is None and not ev_bad and ev is not None:
        label = "稳健覆盖型"
        why = ("毛利率波动平稳，覆盖结构与其经营匹配，未发现明显缺陷。"
               + (" 具体操作：" + "；".join(ops)) if ops else "。")
    else:
        label = "待观察型"
        why = "披露数据不足，暂不给策略定性（新入库企业待转录补齐后再评）。"

    return {"company_id": case_id,
            "company_name": company.get("company_name"),
            "strategy_label": label,
            "why": why,
            "operations": ops,
            "structure": structure,
            "practices": practices,
            "good_or_bad": ("好同学" if label in ("制度化稳健型", "稳健覆盖型")
                             else "坏同学" if label in ("高配投机型", "零建仓型",
                                                        "纸面承诺型", "低配裸露型")
                             else "待观察")}


def _target_structure(exp: dict, store: dict, form_summary: dict | None) -> dict:
    """用户企业（目标）的结构要素（表单自报 + 注入值）。"""
    ind = (exp.get("target") or {}).get("indicators") or {}
    return {
        "authorized_ratio_pct": _pct_num(ind.get("CG2")),
        "consecutive_years": (ind.get("C4_years_disclosed") or 0),
        "instruments_count": round((ind.get("CG4") or 0) * 4) if ind.get("CG4") is not None else None,
        "coverage_pct": _pct_num(exp.get("c1")),
        "started": exp.get("hedging_started", "已开展"),
    }


def build_learning_advice(exp: dict, result: dict, store: dict) -> dict:
    """策略学习建议（老师问题 4 的最终出口）：向谁学、学怎样的结构、差在哪。"""
    scenario = (exp.get("scenario") or {}).get("business_scenario") or "normal"
    target = _target_structure(exp, store, exp.get("form_summary"))
    profiles = {}
    for c in (store.get("companies") or []):
        cid = c.get("company_id")
        if cid:
            profiles[cid] = infer_strategy(cid, c, store)

    good_pool = [e for e in (result.get("referenceable") or [])
                 if profiles.get(e.get("company_id"), {}).get("good_or_bad") == "好同学"]
    good_pool.sort(key=lambda e: e.get("total_score") or 0, reverse=True)
    benchmark = good_pool[0] if good_pool else None

    bad_pool = [e for e in (result.get("not_referenceable") or [])
                if profiles.get(e.get("company_id"), {}).get("good_or_bad") == "坏同学"]

    lines: list[dict] = []
    if benchmark:
        bp = profiles[benchmark["company_id"]]
        st = bp["structure"]
        diffs = []
        # 标杆的实际操作叙述（若有真实附注/保证金证据）进建议
        if bp.get("operations"):
            diffs.append("它的实际操作：" + "；".join(bp["operations"]))
        if target.get("authorized_ratio_pct") is not None and st.get("authorized_ratio_pct") is not None:
            diffs.append(f"套保额度占年成本比例：您 {target['authorized_ratio_pct']:g}% vs 它 {st['authorized_ratio_pct']:g}%"
                         + ("（您偏低——可评估提升授权规模）" if target["authorized_ratio_pct"] < st["authorized_ratio_pct"]
                            else "（您不低——关键在执行落实）"))
        if st.get("consecutive_years"):
            diffs.append(f"制度化程度：它连续 {st['consecutive_years']} 年逐年披露套保方案，"
                         f"您披露年数 {target.get('consecutive_years') or 0} 年——"
                         + ("逐年滚动披露是制度化执行的标志" if (target.get("consecutive_years") or 0) < st["consecutive_years"] else ""))
        if st.get("instruments"):
            diffs.append(f"工具组合：它披露 {'、'.join(st['instruments'])}（{len(st['instruments'])} 种），"
                         f"您披露 {target.get('instruments_count') or 0} 种——"
                         + ("可研究多工具组合的风险分层作用" if (target.get("instruments_count") or 0) < len(st["instruments"]) else ""))
        lines.append({
            "role": "标杆结构（向它学什么）",
            "company": benchmark.get("company_name"),
            "label": bp["strategy_label"],
            "structure": st,
            "diffs": diffs,
            "practices": bp["practices"],
            "wording": (
                f"向{benchmark.get('company_name')}学习（{bp['strategy_label']}）："
                f"它的覆盖结构是——授权承诺强度 {st.get('authorized_ratio_pct'):g}%"
                f"（以年营业成本为基数的授权额度比例）、连续 {st.get('consecutive_years')} 年"
                f"逐年披露套保方案、工具组合 {'、'.join(st.get('instruments') or []) or '未披露'}、"
                f"毛利率波动结果代理 {st.get('effect_score_pct'):g} 分。"
                + (f"与您（{exp.get('company_name')}）的差异：" + "；".join(diffs) if diffs else "")
                + ("。可操作做法：" + "；".join(bp["practices"]) if bp["practices"] else "")),
        })
    for e in bad_pool[:2]:
        bp = profiles.get(e.get("company_id")) or {}
        lines.append({
            "role": "反面结构（避免什么）",
            "company": e.get("company_name"),
            "label": bp.get("strategy_label"),
            "why": bp.get("why"),
            "wording": f"避免{e.get('company_name')}的结构（{bp.get('strategy_label')}）：{bp.get('why')}",
        })
    return {"scenario": scenario,
            "target_structure": target,
            "advice": lines}
