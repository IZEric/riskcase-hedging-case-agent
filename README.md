# RiskCase 套保风险案例智能问答引擎

> 金融学院 FIND 项目 ｜ 套保风险案例的存储、匹配与问询系统

RiskCase 回答一个问题：**这家企业的套保操作，能参照谁、不能参照谁、为什么。**

企业用户输入自家经营资料（主营、成本构成、采购模式、套保情况），系统自动判断风险敞口，从案例库中找出风险最相似的企业，用可复算的相似度评分区分"**可参照的操作**"与"**不可参照的操作（反面教材）**"，给出基本建议；同时支持对案例库全部公告、财报数据的自然语言问答，每条回答都带原文出处与数据缺口声明。

案例库按通用商品套保设计（当前数据为碳酸锂产业链），换一个品种的数据即可服务另一条产业链。

## 核心能力

- **分析流**（企业自评）：填一张结构化资料表 → 敞口方向与套保覆盖判断 → 五维十五指标相似度实时评分 → 采纳矩阵分流输出可参照 / 不可参照（反面教材，附红线触线明细）/ 行业背景三份清单 → 基本建议（虚拟数据自动向用户声明）
- **问答流**（自由提问）：八步管线支撑的自然语言问答，回答带逐字核验过的原文出处与数据缺口声明
- **相似度框架**：商品同链、方向同侧两道一票否决门槛 + 五维十五指标加权评分（价格暴露 / 业务结构 / 套保行为 / 财务韧性 / 情景状态），数据不足按覆盖率降级，缺什么报什么、禁止编造
- **红线状态**：套保覆盖率过低判"几乎无套保"、过高判"超配投机嫌疑"——高相似且触红线的案例判定为**反面教材**置于首位，"同款风险的踩坑实录"比正面案例更有迁移价值

## 技术栈

| 层 | 技术 |
| --- | --- |
| 业务语言 | Python |
| 大模型 | DeepSeek（可配置换任何 OpenAI 兼容服务） |
| 语义检索 | Ollama bge-m3 + numpy 向量检索（本地） |
| 文档解析 | pdfplumber |
| 前端 | Next.js + Tailwind CSS + shadcn/ui |
| 数据存储 | JSON 文件 + 本地向量库 |
| 测试 | pytest |

## 快速开始

环境要求：Python ≥ 3.10、Node.js ≥ 18、DeepSeek API key、Ollama（问答向量路）。

### 方式一：Web 应用（推荐）

```bash
cd riskcase-app
pip install -r requirements.txt && npm install

# 终端 1：引擎 API（localhost:8000）
python -m uvicorn src.lib.api:app --port 8000
# 终端 2：前端（localhost:3000）
npm run dev
```

浏览器打开 **http://localhost:3000**，用内置账号登录（首次启动后端自动创建账号文件）：

| 账号 | 密码 | 角色 | 能做什么 |
| --- | --- | --- | --- |
| `admin` | `rc-admin-2026` | 管理员 | 风险分析 / 案例问答 / 设置（API 密钥与模型）/ 案例库扩充（上传公告入库）、问答数据缺口可见 |
| `demo` | `rc-demo-2026` | 普通用户 | 风险分析 / 案例问答 |

登录后先到**设置页**填入 DeepSeek API key（写本地 `.env` 即时生效；也可提前把 key 写进 `.env`，模板见 [.env.example](riskcase-app/.env.example)）。

> `data/` 案例库数据与 `vector_store/` 不随仓库分发，clone 后需向团队获取（见下文"数据与密钥说明"）；缺数据时应用可启动，但分析/问答会报缺数据。

### 方式二：命令行 CLI

```bash
cd riskcase-app
pip install -r requirements.txt
copy .env.example .env      # 填入 DeepSeek API key（macOS/Linux 用 cp）
python check_env.py         # 环境自检，逐项 ✓/✗ 与修复命令

# 运行
python -m src.lib.cli analyze data/demo_form.yaml   # 企业风险分析报告
python -m src.lib.cli ask "万润和裕能的风险像不像？"  # 自由问答
python -m src.lib.cli                               # 交互式问答
```

完整的安装步骤、常见坑速查表（解释器抢占 / 依赖缺失 / Ollama 连接）、数据文件说明见 **[riskcase-app/README.md](riskcase-app/README.md)**。

## 仓库结构

| 目录 | 内容 |
| --- | --- |
| `riskcase-app/` | **应用本体**：Python 引擎（`src/lib/`）、测试（`src/tests/`）、上手指南与自检脚本 |
| `00_项目文档/` | 需求与设计文档、项目简报、遗留与后续清单 |
| `01_报告与任务单/` | 数据盘点、取数任务单、候选池核验报告 |
| `02_脚本与检查/` | 数据检查与图表脚本（只读原始数据） |
| `03_外部报回/` | 上游基座端契约材料与下游衍生品端报回数据 |
| `RiskCase/`（不入库） | 原始公告 PDF、财务与行情数据（团队内部数据） |

## 文档索引

| 文档 | 内容 |
| --- | --- |
| [`00_项目文档/RiskCase_项目简报_2026-12-03.md`](00_项目文档/RiskCase_项目简报_2026-12-03.md) | 项目简报（用途 / 能力 / 技术栈 / 特色） |
| [`riskcase-app/docs/superpowers/specs/`](riskcase-app/docs/superpowers/specs/) | 引擎设计文档（双流管线 / 相似度接入 / 数据盘点） |
| [`riskcase-app/docs/superpowers/plans/`](riskcase-app/docs/superpowers/plans/) | 实施计划（11 任务分解） |
| [`00_项目文档/RiskCase_遗留与后续_2026-12-03.md`](00_项目文档/RiskCase_遗留与后续_2026-12-03.md) | 终审遗留项与 Plan B 清单 |

## 数据与密钥说明

以下内容**不随仓库分发**（gitignore），clone 后需另行获取或重建——详见 [riskcase-app/README.md](riskcase-app/README.md) 的数据文件说明：

- `RiskCase/` 原始公告 PDF 与财务行情数据（团队内部数据）
- `riskcase-app/data/*.json` 案例库六表（演示表单 `demo_form.yaml` 除外，已入库）
- `riskcase-app/vector_store/` 向量库（可由公告语料 + Ollama 重建）
- `.env` 密钥文件（模板见 [.env.example](riskcase-app/.env.example)，真实密钥永不入仓库）

当前案例库 8 家企业采用"真实转录 + 仿真档案"双轨：湖南裕能、万润新能为真实公告与年报转录（每条数值附原文引文与页码），其余为演示仿真档案并在回答中自动声明。
