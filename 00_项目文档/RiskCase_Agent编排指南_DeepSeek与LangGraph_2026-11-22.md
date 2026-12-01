# RiskCase Agent 编排指南：DeepSeek API + LangGraph

> 2026-11-22｜回答两个问题：接入 DeepSeek 用 LangGraph/LangChain 编排可行吗；RiskCase 的图怎么搭
> 配套文件：《RiskCase MongoDB 使用指南》（集合与入库）、《RiskCase 输入输出与相似度量化方案》（相似度公式与输出包）
> 契约依据：`03_外部报回\基座端报回资料\contracts.md`、`agent-bundles.v1.schema.json`、`bundle_contract.py`

## 0. 结论先行

**可行，而且是国内网络环境下的合理默认选择。** 四个技术前提全部满足，一条业务红线必须守住：

| # | 前提 | 结论 |
| --- | --- | --- |
| 1 | DeepSeek API 能否接进 LangChain | 能。官方包 `langchain-deepseek`，API 走 OpenAI 兼容协议，`ChatDeepSeek` 用法与 `ChatOpenAI` 几乎一致 |
| 2 | 能否结构化输出（抽公告、组装字段） | 能。`deepseek-chat` 支持工具调用与 JSON 模式，`with_structured_output` 直接可用 |
| 3 | LangGraph 能否满足契约 D1 的检查点要求 | 能。`langgraph-checkpoint-mongodb` 提供官方 MongoDBSaver，检查点落在 MongoDB，与"MongoDB 是持久来源"对齐 |
| 4 | 国内网络 | 直连 `api.deepseek.com`，不需要代理；中文公告的处理质量也是国产模型的长项 |
| 红线 | **LLM 只做抽取与起草，数值计算、相似度评分、outcome 判定、包组装全部是确定性代码** | 这是契约"机械可查"的要求，不是风格偏好，见第 2 章 |

一句话版：**DeepSeek 是这个 Agent 的"读文件和写字"的手，LangGraph 是"按流程走"的骨架，MongoDB 是记忆，算分的那双手必须是普通 Python。**

## 1. 选型理由

### 1.1 为什么 DeepSeek

| 维度 | 情况 |
| --- | --- |
| 协议 | OpenAI 兼容（`https://api.deepseek.com`），迁移成本低；以后想换 GLM、通义、Kimi，都兼容同一协议，换的只是模型绑定那一行 |
| 集成 | `langchain-deepseek` 官方包，LangChain 文档有一等支持 |
| 语言 | 中文公告、财报、制度文件的阅读理解是强项，本项目的原始材料 95% 是中文 |
| 成本 | 百万 token 人民币毛钱到几块钱的量级（以官网价格页为准）；一次完整案例分析的全部 LLM 调用预计不到 1 元（第 10 章估算） |
| 要注意 | ①工具调用只有 `deepseek-chat` 支持，`deepseek-reasoner`（思考模型）不支持，别把它放进结构化输出链；②服务无本地可复算性保证，LLM 输出一律当候选值；③长上下文别硬塞，公告先本地抽文本再分块 |

### 1.2 为什么 LangGraph，而不是纯 LangChain

| 对比项 | 纯 LangChain（LCEL 链） | LangGraph |
| --- | --- | --- |
| 线性流程 | 胜任 | 胜任 |
| 四态 outcome 分支（2.4 节降级路径） | 要靠嵌套 if 手写，很快变面条 | 条件边原生支持 |
| 检查点与断点续跑 | 无 | MongoDBSaver 官方组件，崩溃后同 `thread_id` 重入即续跑——这是选它的**决定性理由**，直接对齐契约 D1"检查点存 MongoDB" |
| 重试与循环节点（措辞不过打回重写） | 别扭 | 一条回边的事 |
| 学习成本 | 低 | 中：需要理解 State / node / conditional edge 三个概念 |

明确一点：**两者不是二选一**。LangChain 在本项目里仍然在用（`ChatDeepSeek` 模型绑定、结构化输出、prompt 模板都是 LangChain 组件），LangGraph 只负责编排层。低代码平台（Dify、Coze 一类）不适合：接不进 MongoDB 事务，过不了 `check_chain` 的 35 项契约测试，黑盒编排无法审计。

坦白说：RiskCase 的图不算复杂（11 个节点），手写状态机也能做。选 LangGraph 的账是这样算的——检查点续跑和图可视化是白送的，学习成本一周以内，值得。

### 1.3 依赖清单

Python 3.10+。装法（在现有环境里）：

```
pip install langgraph langchain-deepseek langgraph-checkpoint-mongodb pymongo jsonschema tenacity pydantic pdfplumber
```

| 包 | 干什么 |
| --- | --- |
| `langgraph` | 图编排。**版本锁死**（如 `langgraph==0.4.x`），这个库 API 迭代快，升级前先跑通测试再动 |
| `langchain-deepseek` | `ChatDeepSeek` 模型绑定 |
| `langgraph-checkpoint-mongodb` | MongoDBSaver 检查点 |
| `pymongo` | 业务库读写（前一份指南已装） |
| `jsonschema` | 输出包按 `agent-bundles.v1.schema.json` 校验 |
| `tenacity` | LLM 调用重试 |
| `pdfplumber` | 公告 PDF → 文本（本地确定性处理，不经 LLM） |

## 2. LLM 职责边界（最重要的一章）

### 2.1 交给 LLM 的五件事

| # | 任务 | 模型 | 输出形态 | 去向 |
| --- | --- | --- | --- | --- |
| L1 | 公告/制度/财报文本 → 结构化抽取候选（品种、场所、工具、额度、**逐字引文**、页码） | `deepseek-chat` | Pydantic 对象 | 引文核验（5.3），过了才入 `announcements` 等集合 |
| L2 | RiskPath 四环节 `allowed_wording` 起草 | `deepseek-chat` | 受限措辞字符串 | 措辞校验（5.6），过了才进包 |
| L3 | `CONDITIONAL_INFERENCE` 环节的条件推断起草（`inference_conditions` / `unknown_conditions`） | `deepseek-chat`，复杂时可换 `deepseek-reasoner` | 条件清单 | 同上 |
| L4 | `CaseRecord.summary` 摘要起草（只基于已核验事实卡） | `deepseek-chat` | 摘要文本 | 去数值化（5.7），过了才进包 |
| L5 | 身份歧义时生成"待确认问题清单"（给基座或人工） | `deepseek-chat` | 问题列表 | 审计事件，不进包 |

### 2.2 绝不交给 LLM 的八件事（全部普通 Python）

| # | 任务 | 为什么 | 落点 |
| --- | --- | --- | --- |
| D1 | G1/G2 硬门槛判定 | 一票否决，错一个全错 | 相似度方案 §4.3 |
| D2 | 五维相似度评分与总分 | "每个分数附数据出处、可复算"是纪律 | 相似度方案 §4.4—4.7 |
| D3 | 覆盖率计算 | 决定 INSUFFICIENT_DATA 分支 | 相似度方案 §4.6 |
| D4 | envelope 全部字段（`bundle_id`、`input_hash`、`generation_id`） | 契约要求内容不变则 ID 不变，LLM 生成做不到确定性 | 第 11 章 |
| D5 | outcome 判定 | 四态有明确规则表 | 输入输出方案 §2.4 |
| D6 | **措辞合规校验**（n07 节点） | **用 LLM 审 LLM 会共谋**：它倾向认可自己的输出 | 5.6 规则引擎 |
| D7 | 去数值化替换 | 机械替换，regex 就够 | 5.7 |
| D8 | 包组装、schema 校验、`check_chain`、持久化事务 | 契约测试本身就是确定性代码 | 5.8、第 6 章 |

### 2.3 三条红线（每条都能在契约里找到原文依据）

1. **传输闸门先于一切 LLM 调用。** 发给 DeepSeek = 对外传输。`model_permission` 不是 `ALLOWED` 的来源，其内容一个字都不出网；`UNKNOWN` 按不允许处理（契约：未知不得默认为允许）。实现在 n02 节点，位置在任何 LLM 节点之前。
2. **LLM 产出全部是候选值（`source_type = AI_DRAFT`）。** 每条抽取必须带逐字引文和页码，引文必须在原文中命中（5.3 的确定性匹配）才能置 `verification_status = CHECKED`，否则 `FAILED` 进缺口。用户确认不等于独立证实，这条契约原文照搬。
3. **报告措辞只见去数值化文本。** 契约原文："写作模型只接收……去除原始数值和未清洗原文的事实卡与标记后的条件性风险路径；数值由确定性渲染器按类型回填"。RiskCase 层面同样执行：凡进 `fact_cards` 和 `allowed_wording` 的文本，先过 n08 去数值化，数字换 `typed_placeholders`。

## 3. 总体架构

```
基座
 │  ①任务下发（MongoDB tasks + Redis Stream 唤醒；开发期可手动触发）
 ▼
服务入口 worker ── 读 tasks、算 input_hash、建 generation_id（确定性）
 │
 ▼
LangGraph 图（thread_id = task_id:generation_id，检查点落 MongoDB）
 │
 │   n01 身份确认 ──歧义──→ exit_gap（IDENTITY_AMBIGUOUS 包）
 │      │ ok
 │   n02 权限闸门（确定性；过滤 model_permission ≠ ALLOWED）
 │      │
 │   n03 目标侧抽取（LLM L1）←─ 公告/财报文本（pdfplumber 本地抽）
 │      │
 │   n04 引文核验（确定性；AI_DRAFT → CHECKED / FAILED）
 │      │ 数据不足 ──→ exit_gap（INSUFFICIENT_DATA 或 SOURCE_PERMISSION_UNKNOWN 包）
 │      │ ok
 │   n05 相似度计算（纯代码：G1/G2 门槛 + 五维评分 + coverage）
 │      │
 │   n06 RiskPath / summary 起草（LLM L2—L4，输入只含已核验事实）
 │      │ ↑回边：措辞不过打回重写（最多 2 次）
 │   n07 措辞校验（确定性规则引擎）
 │      │
 │   n08 去数值化（确定性 regex）
 │      │
 │   n09 组装 CaseAnalysisBundle（确定性）
 │      │
 │   n10 schema 校验 + check_chain（确定性；不过打回 n09）
 │      │
 │   n11 持久化（事务写 report_versions + audit_events + llm_calls）
 ▼
基座（下游 Derivative 只消费 outcome = SUCCESS 的包）
```

与存量设施的关系：MongoDB 是唯一业务记录（契约 D1 原文）；Redis Stream 只做唤醒，不在图内；`tasks`、`delivery_intents` 等契约集合由基座建管，我们只读任务、写回结果。

## 4. 图的状态与节点

### 4.1 State 定义

```python
from typing import TypedDict

class RiskCaseState(TypedDict, total=False):
    # —— 确定性区域（代码读写，LLM 永不直接修改）——
    envelope: dict            # D0 信封：bundle_id、input_hash、generation_id…
    identity: dict            # 主体确认结果
    allowed_sources: list     # n02 闸门后允许出网的来源（含 model_permission 状态）
    case_matches: list        # n05 相似度结果（同 case_match_results 集合文档）
    outcome: str              # 四态之一，规则表判定
    gap_code: str
    gap_detail: str
    data_gaps: list
    # —— 候选值区域（LLM 产出，必须经核验节点才升级）——
    target_extracts: list     # L1 抽取候选：字段 + quote + page_hint + status
    risk_paths: list          # L2/L3 起草 + n07 校验状态
    fact_cards: list          # L4 起草 + n08 去数值化结果
    case_records: list
    # —— 过程记录 ——
    llm_calls: list           # 每次调用的模型、prompt 哈希、输出哈希
    errors: list
```

设计要点：State 里没有"裸文本原文"。进入图的文本都来自 `allowed_sources` 且已过闸门；LLM 见到的原文分片随调用即弃，不进 State、不落库（落库的是引文与核验状态）。

### 4.2 节点清单

| 节点 | 职责 | LLM 还是代码 | 失败行为 |
| --- | --- | --- | --- |
| n01 身份确认 | 按 `company_id` 查档案与证券代码，唯一则 CONFIRMED | 代码为主；歧义时调 L5 生成待确认清单 | 歧义 → exit_gap |
| n02 权限闸门 | 逐来源核对五项权限，产出 `allowed_sources` | 代码 | 有 `UNKNOWN` 的必需来源 → exit_gap（SOURCE_PERMISSION_UNKNOWN） |
| n03 目标侧抽取 | 公告/财报文本 → L1 候选（带引文） | LLM | 重试 3 次仍失败 → 该来源标 FAILED 计入缺口 |
| n04 引文核验 | 逐字（归一化后）匹配原文 | 代码 | 命中 → CHECKED；不命中 → FAILED 进 `data_gaps` |
| n05 相似度 | 硬门槛 + 五维评分 + coverage，写 `case_match_results` | 代码（复用方案文档公式） | coverage < 0.6 → INSUFFICIENT_DATA 路径 |
| n06 起草 | RiskPath 四环节与 summary 措辞（输入只含 CHECKED 事实） | LLM | 重试 3 次失败 → 对应环节降级 UNKNOWN 并计缺口 |
| n07 措辞校验 | 断言词表、条件句式、占位符检查 | 代码 | 不过 → 回 n06（≤2 次），仍不过 → 该措辞降级或计缺口 |
| n08 去数值化 | 数字 → `typed_placeholders` | 代码 | 剩余裸数字 → 回 n07 处理 |
| n09 组装 | 按拼装 CaseAnalysisBundle | 代码 | — |
| n10 校验 | jsonschema + `check_chain` | 代码 | FAIL → 回 n09（修字段，不重跑图） |
| n11 持久化 | 事务写 `report_versions` + `audit_events` + `llm_calls` | 代码 | 事务失败 → 整体回滚，抛给平台记 SYSTEM_ERROR |
| exit_gap | 非成功包组装（gap_code + gap_detail + 非空 data_gaps） | 代码 | 同样过 n10/n11 |

### 4.3 图装配

```python
from langgraph.graph import StateGraph, START, END

g = StateGraph(RiskCaseState)
for name, fn in [("n01_identity", n01_identity), ("n02_gate", n02_permission_gate),
                 ("n03_extract", n03_extract_target), ("n04_verify", n04_verify_quotes),
                 ("n05_similarity", n05_similarity), ("n06_draft", n06_draft_riskpaths),
                 ("n07_wording", n07_wording_check), ("n08_denumber", n08_denumber),
                 ("n09_assemble", n09_assemble), ("n10_validate", n10_validate),
                 ("n11_persist", n11_persist), ("exit_gap", exit_gap)]:
    g.add_node(name, fn)

g.add_edge(START, "n01_identity")
g.add_conditional_edges("n01_identity", route_identity,
                        {"AMBIGUOUS": "exit_gap", "OK": "n02_gate"})
g.add_edge("n02_gate", "n03_extract")
g.add_edge("n03_extract", "n04_verify")
g.add_conditional_edges("n04_verify", route_data_sufficiency,
                        {"PERM_UNKNOWN": "exit_gap", "INSUFFICIENT": "exit_gap", "OK": "n05_similarity"})
g.add_edge("n05_similarity", "n06_draft")
g.add_edge("n06_draft", "n07_wording")
g.add_conditional_edges("n07_wording", route_wording,
                        {"RETRY": "n06_draft", "OK": "n08_denumber"})
g.add_edge("n08_denumber", "n09_assemble")
g.add_edge("n09_assemble", "n10_validate")
g.add_conditional_edges("n10_validate", route_validation,
                        {"FAIL": "n09_assemble", "OK": "n11_persist"})
g.add_edge("exit_gap", "n10_validate")
g.add_edge("n11_persist", END)
```

`route_*` 都是普通函数：读 State，返回字符串。不藏任何逻辑。

## 5. 关键节点实现

### 5.1 模型绑定

```python
import os
from langchain_deepseek import ChatDeepSeek

llm = ChatDeepSeek(
    model="deepseek-chat",                       # L1—L5 全用它
    api_key=os.environ["DEEPSEEK_API_KEY"],
    temperature=0,                               # 抽取与起草都不许发挥
    max_retries=2,                               # SDK 层先重试
)

# 仅 L3 复杂条件推断可选，注意它不支持工具调用，只能出纯文本再自行解析
llm_reason = ChatDeepSeek(model="deepseek-reasoner",
                          api_key=os.environ["DEEPSEEK_API_KEY"], temperature=0)
```

API key 放环境变量（`setx DEEPSEEK_API_KEY "sk-..."`），不进代码、不进库、不进任何文档。

### 5.2 抽取节点（L1）

PDF 先本地抽文本，分块再喂模型（单块 8—12K 字符）：

```python
import pdfplumber

def pdf_to_chunks(path, size=10000):
    with pdfplumber.open(path) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    return [text[i:i + size] for i in range(0, len(text), size)]
```

扫描版 PDF（`extract_text` 返回空）不走 OCR 硬猜，直接记 `data_gaps`：`"公告为扫描件，文本抽取不适用，需人工录入"`。

结构化抽取用 Pydantic 定死字段，`quote` 是逐字引文，供 n04 核验：

```python
from pydantic import BaseModel, Field

class HedgeExtract(BaseModel):
    commodity_mentioned: bool = Field(description="是否明确提到碳酸锂或锂盐")
    venue: str = Field(default="UNKNOWN", description="交易场所；未提到填 UNKNOWN")
    instruments: list[str] = Field(default_factory=list)
    notional_cap: str = Field(default="UNKNOWN", description="额度，保留原文数字与表述")
    caliber: str = Field(default="UNKNOWN", description="额度口径：名义本金/保证金/合约价值")
    quote: str = Field(description="支持上述判断的原文片段，逐字摘抄，≤200 字")
    page_hint: str = Field(default="", description="页码或章节名，取不到留空")

extractor = llm.with_structured_output(HedgeExtract)
```

系统提示三句话就够："只依据原文抽取；引文必须逐字；原文没写的字段填 UNKNOWN，禁止推测。"——最后半句是整个抽取节点的灵魂。

### 5.3 引文核验（n04，确定性）

```python
import re

def _norm(s: str) -> str:
    return re.sub(r"[\s，。；：、“”‘’()（）]", "", s)

def verify(quote: str, chunk: str) -> bool:
    q, c = _norm(quote), _norm(chunk)
    return bool(q) and q in c
```

归一化只去空白和全半角标点差异，不做模糊匹配——引文核验松一寸，幻觉进库就进一尺。核验通过的候选置 `verification_status = CHECKED` 并记 `verification_method = "引文逐字命中"`；不命中置 FAILED，原候选保留（契约：新版本不覆盖旧版）。

### 5.4 相似度节点（n05）

纯代码，公式一行不改地照搬《相似度量化方案》§4.3—4.7：先 G1/G2 硬门槛，再五维评分，写 `case_match_results`（每指标带 `source_ids`），返回 `coverage` 与分档。这个节点不 import 任何 langchain/langgraph 的模型对象——它根本不该知道 LLM 的存在。唯一与图的交互是读写 State。

### 5.5 起草节点（L2—L4）的 prompt 骨架

```
你是套期保值案例分析助手。根据【已核验事实】起草风险路径措辞。

规则：
1. support_type = CONDITIONAL_INFERENCE 的环节，措辞必须形如"若……则可能……"，
   并逐条列出 inference_conditions 与 unknown_conditions；
2. 禁用词：将导致、必然、已造成、实际亏损、公司损失（这些是断言，只有 DIRECT_SOURCE 支撑的环节可用平叙）；
3. 文本中不得出现具体数字，数字一律写成 <占位符> 形式，占位符清单见输入；
4. 每个环节输出 allowed_wording，不超过 60 字。

【已核验事实】{fact_cards_json}
【环节与支撑类型】{steps_json}
【占位符清单】{placeholders_json}
```

输入只有 CHECKED 事实卡与环节元数据——红线 3 的执行点就在这里。给 n06 的上下文里没有原文、没有未核验候选。

### 5.6 措辞校验（n07，规则引擎，不是 LLM）

```python
BANNED = ["将导致", "必然", "已造成", "实际亏损", "公司损失"]
NUM_PATTERN = re.compile(r"\d[\d,，.]*\s*(?:亿|万|元|吨|％|%|手)")

def check(step: dict) -> list[str]:
    problems = []
    text = step.get("allowed_wording", "")
    if step["support_type"] == "CONDITIONAL_INFERENCE":
        if not ("若" in text and "则" in text):
            problems.append("条件推断措辞缺少'若…则…'句式")
        if not (step.get("inference_conditions") and step.get("unknown_conditions")):
            problems.append("条件推断缺少前提或未知条件")
    for w in BANNED:
        if w in text and step["support_type"] != "DIRECT_SOURCE":
            problems.append(f"非直接来源环节出现断言词：{w}")
    if NUM_PATTERN.search(text):
        problems.append("措辞含裸数字，须走占位符")
    return problems
```

三处对应契约：CONDITIONAL_INFERENCE 必带前提与未知条件（schema 层也查）；第四环节不得断言实际损益；写作文本去数值化。

### 5.7 去数值化（n08）

```python
def denumber(text: str, placeholder_iter) -> str:
    return NUM_PATTERN.sub(lambda m: next(placeholder_iter), text)
```

占位符命名带类型与期间，如 `HEDGE_NOTIONAL_2025`、`COST_TOTAL_2025`，清单随 fact_card 的 `typed_placeholders` 字段落库，供下游确定性渲染器回填。

### 5.8 组装与校验（n09/n10）

```python
import json, jsonschema

SCHEMA = json.load(open(r"03_外部报回\基座端报回资料\agent-bundles.v1.schema.json",
                        encoding="utf-8"))

def n10_validate(state):
    bundle = state["pending_bundle"]
    jsonschema.validate(bundle, SCHEMA)                     # 结构层
    from bundle_contract import check_chain                  # 语义层（基座提供）
    check_chain([bundle])                                    # 35 项跨包检查
    return {"validation": "OK"}
```

`bundle_contract.py` 在 `03_外部报回\基座端报回资料\` 下，直接 sys.path 引入；35 项契约测试全绿才准进 n11。

## 6. 检查点与断点续跑

```python
from langgraph.checkpoint.mongodb import MongoDBSaver

with MongoDBSaver.from_conn_string(os.environ["MONGODB_URI"]) as checkpointer:
    app = g.compile(checkpointer=checkpointer)
    final = app.invoke(initial_state, config={
        "configurable": {"thread_id": f"{task_id}:{generation_id}"}   # 代次隔离
    })
```

- `thread_id = task_id:generation_id`：同代次崩溃后重入即从最近检查点续跑，不同代次互不污染（契约：不匹配的结果只记过期审计事件）。
- 检查点数据是 State 快照，含候选值区域——没关系，候选值的核验状态在 State 里带着，续跑后 n04 不会重复放行未核验内容。
- 检查点集合（`checkpoints*`）由 LangGraph 自管，与 2.1 节的业务集合互不干扰；清理策略：报告 REPORT_READY 且超 90 天的 thread 可归档删除。

## 7. 失败、重试与状态映射

| 失败类型 | 例子 | 处理 | 对基座的状态 |
| --- | --- | --- | --- |
| LLM 瞬时失败 | 超时、限流 | SDK 层 `max_retries=2` + tenacity 外层再 3 次（指数退避） | 无感 |
| LLM 持续失败 | 服务不可用 | 中止图，检查点已存；恢复后同 `thread_id` 续跑 | `SYSTEM_ERROR` |
| 抽取核验不过 | 引文对不上原文 | 候选置 FAILED，缺口表记原因，不重试第三次（防"换着说法骗核验"） | 不影响 |
| 数据性不足 | 相似度 coverage < 0.6、四环节锚不齐 | exit_gap 出 `INSUFFICIENT_DATA` 包 | 正常产出 |
| 权限未知 | 必需来源 `model_permission = UNKNOWN` | exit_gap 出 `SOURCE_PERMISSION_UNKNOWN` 包 | 正常产出 |
| 措辞两轮不过 | n07 连续打回 | 该环节措辞降级为 UNKNOWN 并计缺口，包照出 | 正常产出 |
| 校验不过 | schema / check_chain FAIL | 回 n09 修字段（确定性修复，不重跑 LLM） | `VALIDATION_FAILED`（连续 3 次则 SYSTEM_ERROR） |

## 8. 模型路由与调用纪律

| 场景 | 模型 | 理由 |
| --- | --- | --- |
| L1 抽取、L2 措辞、L4 摘要、L5 清单 | `deepseek-chat` | 快、支持工具调用、够用 |
| L3 复杂条件推断（传导机制存疑时） | `deepseek-reasoner` 可选 | 思考更深；不支持工具调用，输出纯文本后自行解析，且**不进核验豁免**——它的输出同样过 n04/n07 |

三条纪律：

1. **temperature 一律 0**。RiskCase 里没有创造性任务。
2. **每次调用落 `llm_calls` 集合**：`task_id`、节点名、model、prompt 的 SHA-256、输出的 SHA-256、耗时、token 用量、`generation_id`。不存全文 prompt（省空间且防敏感内容二次落库），哈希足以对账。这是契约"所有状态转换留审计事件"在 LLM 层的落实。
3. **LLM 输出永远不直接写业务集合**。路径只有一条：候选 → 核验节点 → 业务集合。抄近道的代码一律过不了 code review。

## 9. 安全与数据权限

1. **闸门代码先于一切**（n02 在图的最前面，任何 LLM 节点之前）：

   ```python
   def n02_permission_gate(state):
       allowed, blocked = [], []
       for src in state["pending_sources"]:
           if src["model_permission"] == "ALLOWED":
               allowed.append(src)
           else:                       # UNKNOWN、DENIED 一律挡住
               blocked.append(src["source_id"])
       return {"allowed_sources": allowed,
               "data_gaps": state["data_gaps"] + [
                   f"来源未获模型传输许可，已拦截：{sid}" for sid in blocked]}
   ```

2. **DeepSeek 是境内服务，但仍是第三方传输。** 权限字段的判断标准不因"境内"放松；`sources_permissions` 里五项权限的口径照走。
3. **`.gitignore` 加 `.env`**；密钥只在环境变量；`llm_calls` 不存 prompt 原文（第 8 章纪律 2）。
4. **本机 MongoDB 不开远程**（前一份指南坑 #10 的纪律，这里再强调一次：图跑了之后，库里就是可发布的研究结论了）。

## 10. 成本与延迟量级

以裕能一次全量自分析为样本（15 份公告 + 6 张财报表 + 相似度）：

| 项 | 量级 |
| --- | --- |
| L1 抽取 | 约 20 次调用（每份公告 1—2 块），输入约 60K token、输出约 30K |
| L2—L4 起草 | 约 6 次调用，合计 20K token 以内 |
| 单次分析 LLM 成本 | 按官网现价折算，**人民币 1 元以内**（以价格页为准） |
| 墙钟时间 | LLM 环节约 2—4 分钟（串行）；相似度与校验秒级；全程 5 分钟上下 |
| 大头在哪 | PDF 本地抽文本与引文核验是 CPU 活，LLM 不是瓶颈 |

结论：成本与延迟都不构成约束，**别为省钱砍核验节点**。

## 11. 与基座的对接

### 11.1 worker 骨架（对接期才写，开发期用手动触发）

```python
# 开发期：python run_once.py 301358.SZ 2026-11-22
# 对接期：把 run_graph() 挂进基座的 worker（领任务带租约心跳，见契约 D1）
def run_graph(task_id, company_id, as_of):
    envelope = build_envelope(task_id, company_id, as_of)   # 确定性：hash、代次
    state = initial_state(envelope)
    with MongoDBSaver.from_conn_string(os.environ["MONGODB_URI"]) as cp:
        app = g.compile(checkpointer=cp)
        return app.invoke(state, config={
            "configurable": {"thread_id": f"{task_id}:{envelope['generation_id']}"}})
```

### 11.2 bundle_id 幂等规则

契约要求"内容不变则复用同一 bundle_id"。实现定为：

```python
bundle_id = f"case-{company_id}-{as_of}-{sha256(canonical_json(bundle_body))[:16]}"
```

`canonical_json`：键排序、无空白、日期统一格式。同输入重跑得到同一 ID；任何输入变化 → `input_hash` 变 → 代次变 → 新 ID，旧报告 `SUPERSEDED`。

### 11.3 状态对接速查

| 图内结果 | 基座 `run_status` | 报告状态 |
| --- | --- | --- |
| exit_gap + IDENTITY_AMBIGUOUS | `IDENTITY_AMBIGUOUS` | `NOT_GENERATED` |
| exit_gap + INSUFFICIENT_DATA | `NEED_MORE_DATA` | `NOT_GENERATED` |
| n11 完成 SUCCESS | `REPORT_READY`（由基座终判） | `DRAFT` 起步 |
| LLM 持续失败 / 事务回滚 | `SYSTEM_ERROR` | `NOT_GENERATED` |
| 校验连续 3 次 FAIL | `VALIDATION_FAILED` | `REPORT_BLOCKED` |

## 12. 分阶段实施

| 阶段 | 内容 | 验收 |
| --- | --- | --- |
| M1（1 周） | n01—n04 + n09—n11 先跑通：裕能自分析，公告抽取与引文核验，产出第一份结构正确的 SUCCESS 包（risk_paths 可先手填） | jsonschema + check_chain 全绿；抽 10 条引文人工对原文，命中 10/10 |
| M2（1 周） | n05 接入：四家案例库就绪后跑通相似度节点；`case_match_results` 落库；case_records 进包 | 方案文档 §5 的 8 条自测全过 |
| M3（1—2 周） | n06—n08 全自动起草与校验；worker 对接基座任务流 | 措辞校验规则单测全过；断电续跑演练一次 |

每阶段的代码进 `02_脚本与检查` 同级的 `05_流水线`（目录已预留），README 里登记版本。

## 13. 自测清单

- [ ] n02 闸门单测：构造 `model_permission = UNKNOWN` 的来源，确认内容零出网、缺口表有记录
- [ ] n04 单测：引文改一个字 → FAILED；原文命中 → CHECKED
- [ ] n07 单测：`CONDITIONAL_INFERENCE` 无"若…则…" → 打回；含"将导致" → 打回；含裸数字 → 打回
- [ ] 全图重跑一致性：同输入两次运行，bundle_id 与相似度分数完全一致
- [ ] 断点续跑：n06 中途 kill 进程，重启后同 `thread_id` 续跑，终包正确
- [ ] `llm_calls` 每条有 prompt/输出哈希，且无 prompt 原文
- [ ] DeepSeek API key 不在任何被跟踪文件里
- [ ] `check_chain` 35 项在 SUCCESS 与四种非成功样例包上全部按预期通过（正反样例 zip 已有）

## 附：与现有文档的衔接

- 集合设计、连接串、事务模板：《RiskCase MongoDB 使用指南》§2、§5—6
- 相似度公式、coverage、分档、`case_match_results` schema：《RiskCase 输入输出与相似度量化方案》§4
- 输出包字段与非成功契约：`contracts.md` + `agent-bundles.v1.schema.json`；契约校验代码：`bundle_contract.py`、`test_bundle_contract.py`（同目录）
- 正反样例包：`03_外部报回\基座端报回资料\examples.zip`（M1 阶段的对照基准）
