目标：生成一份仿真数据，供系统使用

行业和标的物：黄金；上金所Au99.99现货，上期所SHFE期货Au

目标企业：老铺黄金

数据来源：WIND MCP，WIND Skills查找

数据边界：如果有数据缺位查找不到，不可自行编造，用仿真数据替代，此部分数据不能过大偏于正常值。最后附上一份说明，写清哪些部分用了仿真数据。

完整要求：

第一步：利用MCP和Skills从WIND数据库中查找期现货数据以及目标企业的基本面信息、以及该企业在套期保值、衍生品方向的进展；缺少的数据使用生成的仿真数据替代。

第二步：归纳风险本质、总结风险路径，分析目前目标企业的风险管理需求，并进一步生成企业画像。

第三步：确认目标企业的采购模式和销售模式，计算目标企业的风险敞口。

第四步（可选）：检索是否有其他企业的基本面状况、套期保值进展、风险管理需求以及风险敞口与目标企业类似，有则加以说明；这部分严禁使用仿真数据。

第四步：产出CaseAnalysisBundle，包含仿真数据说明、风险分析报告（包含企业风险本质、传导路径、风险管理需求、企业画像以及风险敞口）和提交给下游的标准json文件。

产出完整json文件（包含标准化的字段和数值）实例：

{
  "kind": "CaseAnalysisBundle",
  "schema_version": "1.0",
  "bundle_id": "CASE-AU-DEMO-001",
  "task_id": "SYN_AU_TASK_001",
  "company_id": "SYN_GOLD_DEMO_001",
  "generation_id": "SYN_AU_GEN_001",
  "input_version": 1,
  "input_hash": "sha256:…",
  "producer_node": "riskcase",
  "as_of": "2025-12-31",
  "reference_ids": ["SRC-AU-SGE-2025", "SRC-AU-SHFE-2025", "SRC-AU-AR2025"],
  "outcome": "SUCCESS",
  "identity_status": "CONFIRMED",
  "profile": {
    "revenue_100m": {"value": 28.6, "unit": "亿元", "field_status": "PUBLIC_CORROBORATED", "provenance": {"source_type": "PUBLIC_SOURCE", "reference_id": "SRC-AU-AR2025"}},
    "cost_total_100m": {"value": 25.1, …},
    "commodity_cost_ratio": {"value": null, "field_status": "UNKNOWN", …},
    "procurement_mode": {"value": null, "field_status": "UNKNOWN", …},
    "commodity_dependence": {"value": "主原料", …},
    "debt_ratio": {"value": 0.41, …},
    "gross_margin": {"value": 0.121, …},
    "ocf_to_revenue": {"value": 0.068, …},
    "notional_end_100m": {"value": 2.4, …},
    "notional_purchased_100m": {"value": 9.6, …},
    "futures_ratio": {"value": 0.72, …},
    "hedge_years_disclosed": {"value": 2, …},
    "hedge_years_required": {"value": 3, …},
    "direction": {"value": "INPUT_COST", …},
    "commodity": {"value": "黄金", …}
  },
  "risk_paths": [{"risk_path_id": "RP-AU-INPUT-001", …}],
  "fact_cards": [{"fact_card_id": "FC-AU-01", …}],
  "case_records": [3 条（2 REFERENCEABLE + 1 NOT_REFERENCEABLE）],
  "scenario_candidates": [{"scenario_id": "SCN-CAND-AU-01", …}],
  "data_gaps": [2 条真实缺口]
}
