项目名称：RiskCase Agent

目标：为企业用户提供风险敞口分析

行业和标的物：包括碳酸锂在内的所有所有行业和标的

目标企业：由用户提供；若用户的企业是上市公司，则辅以调用数据库查验数据准确性。

数据来源：WIND MCP，WIND Skills，TuShare（暂未接入），iFinD（暂未接入）

数据边界：如果有数据缺位查找不到，不可自行编造，可用仿真数据替代，仿真数据必须整体标注assumption。在报告末需要附上一份数据缺口说明，向用户声明哪些部分用了仿真数据。

流程一（扩充”案例库“板块）：

	利用MCP和Skills从WIND数据库中查找期现货数据以及目标企业的基本面信息、以及该企业在套期保值、衍生品方向的进展；缺少的数据使用生成的仿真数据替代。若存在仿真数据，则在“案例库”的企业详情页最上方，写一句“本企业档案部分内容为仿真数据，若需应用到实际分析中，请慎重考虑。“

流程二（扩充“产品中心”板块）：

	通过MCP-Server-Fetch和WIND MCP，抓取郑州商品交易所、大连商品交易所、上海期货交易所、中国金融期货交易所、广州期货交易所、上海黄金交易所、上海国际能源交易所的期货数据，包括期货合约种类、期货交易日历、期货日线行情、每日成交持仓排行以及结算参数，并把统计的数据放到“产品中心”板块。

流程三（用户或管理员登录系统，并使用“风险分析”功能）：

第一步：用户端在Web应用端登录系统，在“风险分析”板块可以上传企业资料，并填写企业的基本信息。

第二步：归纳用户企业的风险本质与风险传导路径（risk_paths），分析目前目标企业的风险管理需求（risk_management_requirement），并进一步生成企业画像（company_profile）。

	risk_paths：若存在多个风险传导路径，则由主到次依次往下排列。

	risk_management_requirement：若存在多个风险管理需求，则区分好优先级

	company_profile：需要包含企业的主体身份、业务与模式（主营、销售模式、商品依赖、套保现状）、财务画像（营业总收入、毛利率、净利润、资产负债率、经营现金流净额、期末存货、存货周转天数）、画像结论。

第三步：计算目标企业的风险敞口（价格敏感性、、）。（注：企业画像→风险传导路径→风险管理需求→风险敞口的量化，逻辑必须贯通）

第四步：检索“案例库”板块中是否存在其他企业的基本面状况、套期保值进展、风险管理11需求以及风险敞口与目标企业类似，有则利用加以说明，并写清迁移边界（transfer_boundary）；仿真数据不可作为敞口数据对比的来源，管理经验、流程、制度层面的参照叙述可以使用仿真数据，但须随文标注。

第五步：产出一份CaseAnalysisBundle风险案例包，包含完整的风险分析报告（包含企业风险本质、传导路径、风险管理需求、企业画像、风险敞口、相似度判断以及迁移边界）、仿真数据说明和提交给下游的标准json文件。用户和管理员可以在Web端查看分析报告，管理员可以下载json文件。

	标准化的json文件实际结构：

{
  "kind": "CaseAnalysisBundle",
  "schema_version": "1.0",
  "bundle_id": "SYN_COMPLETE_CASE_001",
  "task_id": "SYN_TASK_001",
  "company_id": "…",  "company_name": "湖南裕能…",
  "as_of": "2025-12-31",  "generation_id": "…",
  "input_version": 1,  "input_hash": "sha256:…",
  "producer_node": "riskcase",
  "outcome": "SUCCESS",  "identity_status": "CONFIRMED",
  "profile": { 企业画像：15 个字段，每字段 {value, unit, provenance, field_status} },
  "risk_paths": [ 风险路径：四环节，每环节 {support_type, period,
                 reference_ids, unknown_conditions, allowed_wording} ],
  "fact_cards": [ 事实卡：文本不含裸数字，数值用占位符 ],
  "case_records": [ 案例记录：每条含 adoption_class（可参照/不可参照/行业背景）
                    + indicators 指标块 + transferability 三栏 ],
  "data_gaps": [ 缺口声明（SUCCESS 包也不允许为空）],
  "scenario_type": "…（测试轨标注字段）"
}

声明：此流程规划书只读，若要修改请负责人手动修改。
