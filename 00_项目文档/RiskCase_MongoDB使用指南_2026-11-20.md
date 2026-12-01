# RiskCase MongoDB 使用指南（零基础版）

> 2026-11-20｜读者：没有编程基础的项目成员｜目标：装好数据库，把湖南裕能的数据灌进去，并为后续 RiskCase Agent 接入做好准备
> 基座端 D0 契约已指定 MongoDB 为持久存储（见 `03_外部报回\基座端报回资料\contracts.md`），我们不需要另选数据库，照这份文档装、照着灌数即可。

## 0. 先看这一节再动手

### 0.1 MongoDB 是什么

把它当成一个"更严一点的 Excel"：

| Excel | MongoDB | 说明 |
| --- | --- | --- |
| 工作簿（.xlsx） | 数据库（database） | 我们用 `riskcase` 这一个库 |
| 工作表（sheet） | 集合（collection） | 如 `market_history`，对应现在成品表的每张 sheet |
| 一行 | 文档（document） | 一条 JSON 记录，如一行期权报价 |
| 列名 | 字段（field） | 如 `instrument_code`、`observed_at` |
| 单元格 | 字段值 | 数字、文字、日期都能存 |

和 Excel 的三点不同，决定了它适合做案例库：

1. **一行里可以嵌套**。一份套保公告的登记信息，可以一行里带"品种列表""额度历史"多个小块，不用像 Excel 那样硬拆成平铺的列。
2. **几十万行不卡**。行情长表（现在 12,567 行）加上四家公司后还会涨，MongoDB 查询是毫秒级的。
3. **Agent 能直接读**。后续 RiskCase Agent 是 Python 程序，连 MongoDB 只要几行代码；读 Excel 反而要更多工序。

### 0.2 你需要做到哪一步

| 阶段 | 做什么 | 花多久 |
| --- | --- | --- |
| 本次必做 | 装好 + 配副本集 + 灌入九张成品表 + 会用 Compass 查数 | 半天 |
| 数据补齐后 | 把另外三家公司的财报、公告登记也灌进去 | 每家半小时 |
| Agent 开发时 | 把连接串交给写代码的人，本节第 6 章照抄 | — |

### 0.3 三个原则（和现有数据纪律一致）

1. **原始文件永远不动**。入库是复制，`01_原始资料` 里一个字节都不改。
2. **缺失存 null，不存 0**。空单元格进库后是空值，与"真实为零"严格区分（下游清单第 3 条整理规则）。
3. **权限不明就标 UNKNOWN**。来源的 `model_permission` 等字段不明时不默认允许，与契约"未知不得默认为允许"一致。

## 1. 安装（Windows 11）

### 1.1 装 Server 和 Compass（一个安装包搞定）

1. 打开浏览器，访问 `https://www.mongodb.com/try/download/community`。
2. 三个下拉框分别选：**Version 选 8.0（或页面默认的最新版）**、**Platform 选 Windows x64**、**Package 选 MSI**，点 Download。
3. 双击下载到的 `mongodb-windows-x86_64-8.0.x-signed.msi`。
4. 安装向导里保持默认即可，注意两处：
   - **Install MongoD as a Service**：勾选（默认已勾）。意思是装完自动作为后台服务运行，开机自启，不用每次手动开。
   - **Install MongoDB Compass**：勾选（默认已勾）。Compass 是图形界面，你以后 90% 的操作都在它里面做。
5. 点 Install，等进度条走完。可能弹出要求管理员权限，点是。

装完的东西在 `C:\Program Files\MongoDB\Server\8.0\` 下，`bin` 里是数据库本体，数据默认存在同目录的 `data` 文件夹。

### 1.2 确认服务在跑

1. 按 `Win + R`，输入 `services.msc`，回车。
2. 在列表里找名字叫 **MongoDB Server**（或 MongoDB）的一行，状态应是"正在运行"。
3. 如果没在跑：右键 → 启动。如果启动报错，重启电脑再试一次，仍不行找队友协助。

### 1.3 用 Compass 连上

1. 从开始菜单打开 **MongoDB Compass**。首次启动可能弹出营销问卷，点 Welcome 界面右下角的 Skip（跳过）。
2. 连接框里应该已经预填了 `mongodb://localhost:27017`，直接点 **Connect**。
3. 左侧出现 `admin`、`config`、`local` 三个自带库，就说明装好了。

> `localhost:27017` 的意思：数据库就在这台电脑上（localhost），走 27017 端口（数据库的"门牌号"，默认不用改）。

### 1.4 配副本集（必做，不要跳过）

**为什么要做**：D0 契约写明"涉及多集合一致写入时使用事务，开发环境也须使用支持事务的副本集"。事务功能只有在"副本集"模式下才开得起来。副本集（replica set）本是多台机器互为备份的部署方式；本机开发只需要把它配成"一台机器的副本集"，两分钟搞定。不配的话，后续 Agent 一跑事务就报错。

1. 打开文件管理器，进入 `C:\Program Files\MongoDB\Server\8.0\`，找到 `mongod.cfg`。
2. 右键 → 打开方式 → 记事本。在文件**最后另起一行**，加上这两行：

   ```
   replication:
     replSetName: "rs0"
   ```

   注意：`replSetName:` 后面有一个空格，第二行开头也有两个空格，照抄。
3. 保存并关闭记事本（如果提示权限不够，先把文件复制到桌面改，再复制回去覆盖）。
4. 回到 `services.msc`，右键 MongoDB Server → 重新启动。
5. 打开 Compass（如果已开着，点左上角断开再重连），连接串改为：

   ```
   mongodb://localhost:27017/?replicaSet=rs0
   ```

6. 连上后，点左下角 `_> TERMINAL`（内嵌命令行），输入下面这行，回车：

   ```
   rs.initiate()
   ```

7. 返回一大段 JSON 且里面有 `"ok": 1`，就成功了。以后连接串都带着 `?replicaSet=rs0`。

### 1.5 可选：命令行工具

Compass 的图形界面 + 内嵌终端已够日常用。只有做备份恢复（5.4 节）才需要额外的工具包，到那里再装。

## 2. RiskCase 的库与集合设计

### 2.1 一个库，两层集合

数据库名固定 `riskcase`。集合分两层：

**第一层：案例库集合（我们自己建、自己用）**，名字与成品工作簿的九张表一一对应，以后四家公司都往里灌：

| 集合名 | 对应现在哪张表 / 哪类文件 | 一行是什么 |
| --- | --- | --- |
| `market_valuation_snapshot` | 成品表 `01_估值快照` | 同一估值时点、一个合约、一种报价 |
| `market_history` | 成品表 `02_历史序列` | 一个合约、一个日期、一个指标 |
| `market_rules_costs` | 成品表 `03_规则与成本` | 一条规则在一段日期内的有效版本 |
| `extreme_windows` | 成品表 `04_极端窗口` | 一个预选的历史或假设窗口 |
| `sources_permissions` | 成品表 `05_来源与权限` | 一个原始来源及其五项权限 |
| `data_gaps` | 成品表 `06_缺口` | 一个未取得/无权限/不适用的数据项 |
| `qa_records` | 成品表 `07_质检记录` | 一条质检结论 |
| `implied_forwards` | 成品表 `08_隐含远期` | 一个月份的隐含远期 F |
| `ref_snapshot_20261106` | 成品表 `09_参考快照` | 11-06 参考快照一行（不进交付，仅对照） |
| `case_companies` | 案例库四家样本 v2 的 D01 | 一家案例企业的档案与硬门槛核验结果 |
| `financial_indicators` | D02—D04（整理后的长表） | 一家公司、一个报告期、一个指标 |
| `deriv_notes` | D06 衍生品附注 | 一家公司、一个年度、一种口径的五项金额 |
| `announcements` | D07—D10 公告登记表 | 一份公告的登记信息（标题、日期、hash、额度、品种、场所） |

**第二层：契约预留集合（基座端定义，我们先知道名字，不抢着建）**，来自 contracts.md D1：`tasks`（任务）、`delivery_intents`（投递意图）、`checkpoints`（检查点）、`sources` 与 `evidence`（来源与证据）、`model_runs`（模型运行）、`report_versions`（报告版本）、`audit_events`（审计事件）。基座端有一份 `mongo-collections-draft.md`，本地还没拿到；**他们冻结后以基座的字段为准**，我们只保证自己的集合不与这些重名。

### 2.2 全库字段约定（现在定死，省掉以后的麻烦）

| 约定 | 内容 | 例子 |
| --- | --- | --- |
| 主体标识 | `company_id` 一律用 Wind 代码带后缀 | `301358.SZ` |
| 合约标识 | `instrument_code` 沿用成品表 | `LC2701.GFE`、`LC.GFE`（主力连续） |
| 来源标识 | `source_id` 沿用 `05_来源与权限` 里已登记的 | 入库前先查那张表，别新造编号 |
| 日期 | 纯日期存 `"YYYY-MM-DD"` 字符串（ISO 格式，按字典序排序就等于按日期排序）；带时分秒的时间戳才用真正的日期类型并存 UTC | `"2026-11-09"` |
| 单位 | 金额统一元、价格统一元/吨，在字段 `unit` 里写明 | `unit: "元/吨"` |
| 缺失 | 一律 `null`，禁止写 `0`、`"无"`、`"-"` | — |
| 口径 | 名义本金 / 保证金 / 公允价值分开存 `caliber` 字段，绝不混列 | `caliber: "名义本金"` |
| 权限 | 五项权限沿用下游清单的列名，未知写 `"UNKNOWN"` | `model_permission: "ALLOWED"` |

### 2.3 为什么不按公司分集合

四家公司的利润表不分成四个集合，都进 `financial_indicators`，靠 `company_id` 区分。原因与选样文档 §5 Step 0 的目录逻辑相同：横向比四家时，一个查询就能拉齐，不用在四个地方各查一遍。

## 3. 数据入库

三条路，按推荐顺序排。不管走哪条，先在 Compass 里点 `riskcase` 库 → 右侧 **Create Database**，库名填 `riskcase`（如果有集合名输入框，随便填一个，集合可以后建）。

### 3.1 方式一：Compass 手工导入（先拿小表练手）

适合：几十行的小表、单条记录。第一次入库建议拿 `04_极端窗口`（只有 5 行）练。

**JSON 导入**（推荐，类型不会错）：

1. 在 Compass 左侧点开 `riskcase` 库，点右上角 **ADD DATA → Import JSON or CSV**。
2. 选择目标集合名（如 `extreme_windows`），文件选导出的 JSON，点 Import。

**CSV 导入**（能用，但有两个坑）：

1. Excel 里打开成品表对应 sheet → 文件 → 另存为 → 文件类型选 **CSV UTF-8（逗号分隔）**（不要选普通 CSV，否则中文乱码）。
2. Compass → ADD DATA → Import JSON or CSV → 选这个 CSV → 选集合 → Import。
3. 导入完抽查几行：数字是不是数字类型、空单元格是不是空。**CSV 导入时 Comma 会把所有列当文本猜类型，猜错率高**，正式灌数请走方式二。

### 3.2 方式二：Python 脚本批量导入（正式用这条）

九张成品表、四家公司的定期报告，最终都要走这条路。一次写好，以后每月补数就是重跑一遍。

**第一步：确认 Python。** 按 `Win + R` 输入 `cmd` 回车，在黑窗口里输入：

```
python --version
```

显示 `Python 3.x.x` 就行（项目 `02_脚本与检查` 已有脚本跑过，应该已装好）。然后装三个库：

```
pip install pymongo pandas openpyxl
```

**第二步：新建脚本文件。** 在 `02_脚本与检查\脚本\` 下新建 `import_b_class.py`，内容照抄（`#` 开头的行是注释，不用抄也行，抄了更好理解）：

```python
# -*- coding: utf-8 -*-
"""把 RiskCase_B类市场数据_v1.xlsx 的九张表导入 MongoDB riskcase 库。
用法：在 cmd 里进入本文件所在目录，运行 python import_b_class.py
依赖：pip install pymongo pandas openpyxl
"""
import math
from pathlib import Path

import pandas as pd
from pymongo import MongoClient

# ---- 需要按机器改的三个量 ----
XLSX = Path(r"d:\同步安装包\AI Agent 工程\Week13-风险案例智能体RiskCase Agent"
            r"\RiskCase\02_数据成品\RiskCase_B类市场数据_v1.xlsx")
URI = "mongodb://localhost:27017/?replicaSet=rs0"   # 1.4 节配好副本集后用这个
DB_NAME = "riskcase"

# 工作表名 → 集合名。工作表名以工作簿实际为准，对不上就改这里
SHEET_TO_COLLECTION = {
    "01_估值快照": "market_valuation_snapshot",
    "02_历史序列": "market_history",
    "03_规则与成本": "market_rules_costs",
    "04_极端窗口": "extreme_windows",
    "05_来源与权限": "sources_permissions",
    "06_缺口": "data_gaps",
    "07_质检记录": "qa_records",
    "08_隐含远期": "implied_forwards",
    "09_参考快照": "ref_snapshot_20261106",
}


def clean_value(v):
    """Excel 单元格 → 能入库的值。空与无穷一律转 null，不写 0。"""
    if pd.isna(v):
        return None
    if hasattr(v, "item"):            # pandas/numpy 包装类型 → Python 原生类型
        return clean_value(v.item())
    if isinstance(v, pd.Timestamp):   # 日期 → YYYY-MM-DD 字符串（见 2.2 约定）
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float) and math.isinf(v):
        return None
    return v


def import_frame(df, collection):
    records = []
    for _, row in df.iterrows():
        doc = {str(k).strip(): clean_value(v) for k, v in row.items()}
        records.append(doc)
    result = collection.insert_many(records)
    return len(result.inserted_ids)


def main():
    client = MongoClient(URI)
    db = client[DB_NAME]
    book = pd.read_excel(XLSX, sheet_name=None)   # None = 一次读入全部工作表
    total = 0
    for sheet, df in book.items():
        name = SHEET_TO_COLLECTION.get(str(sheet).strip())
        if name is None:
            print(f"跳过未登记的工作表：{sheet}（若需要，请在 SHEET_TO_COLLECTION 里补一行）")
            continue
        db[name].drop()          # 全量重建式导入：先清空再灌，保证可重跑
        n = import_frame(df, db[name])
        total += n
        print(f"{sheet} -> {name}：{n} 行")
    print(f"共导入 {total} 行，完成。")


if __name__ == "__main__":
    main()
```

**第三步：运行。** cmd 里执行：

```
cd /d "d:\同步安装包\AI Agent 工程\Week13-风险案例智能体RiskCase Agent\02_脚本与检查\脚本"
python import_b_class.py
```

每张表打印一行"工作表 → 集合：N 行"。回 Compass 里刷新（左上角刷新按钮），九个集合应该都出现了，点开 `market_history` 应有 12,567 条。

**第四步：灌公司财务数据。** 四家公司的 Wind 导出表（利润表、财务摘要、衍生品附注等）结构各不相同，不必逐表写映射，先原样入库存档。把下面这个通用脚本存为 `import_folder.py`，一个文件夹里所有 xlsx 的每张 sheet 各进一个集合，集合名 = 文件名去空格：

```python
# -*- coding: utf-8 -*-
"""把一个文件夹下所有 xlsx 的每张 sheet 原样灌入 MongoDB（存档用）。
用法：python import_folder.py "要导入的文件夹路径"
"""
import re
import sys
from pathlib import Path

import pandas as pd
from pymongo import MongoClient

URI = "mongodb://localhost:27017/?replicaSet=rs0"
DB_NAME = "riskcase"

# 文件名（去掉末尾取数日后）→ 集合名前缀，手工登记在这里
# 注意：年报与季报是两个文件，集合名必须分开（annual / q3），否则后导的会把先导的清掉
NAME_MAP = {
    "301358_利润表_2021-2025": "fin_income_301358_annual",
    "301358_利润表_2026-09-30": "fin_income_301358_q3",
    "301358_资产负债表_2021-2025": "fin_balance_301358_annual",
    "301358_资产负债表_2026-09-30": "fin_balance_301358_q3",
    "301358_现金流量表_2021-2025": "fin_cashflow_301358_annual",
    "301358_现金流量表_2026-09-30": "fin_cashflow_301358_q3",
    "301358_财务摘要_2021-2025": "fin_summary_301358_annual",
    "301358_财务摘要_2026-09-30": "fin_summary_301358_q3",
    "301358_主营构成（按指标）_2021-2025": "fin_mix_indicator_301358",
    "301358_主营构成（按项目）_2021-2025": "fin_mix_item_301358",
    "301358_主要供应商与客户_2021-2025": "fin_top5_301358",
}


def main(folder):
    client = MongoClient(URI)
    db = client[DB_NAME]
    for path in sorted(Path(folder).glob("*.xlsx")):
        # 只去掉末尾的取数日（如 _2026-11-08），保留报告期段（_2021-2025 / _2026-09-30）
        stem = re.sub(r"_\d{4}-\d{2}-\d{2}$", "", path.stem)
        prefix = NAME_MAP.get(stem, "raw_" + stem)
        book = pd.read_excel(path, sheet_name=None)
        for i, (sheet, df) in enumerate(book.items()):
            coll = db[f"{prefix}_s{i+1}"]
            coll.drop()
            records = [{str(k).strip(): None if pd.isna(v) else
                        (v.strftime("%Y-%m-%d") if isinstance(v, pd.Timestamp) else v)
                        for k, v in row.items()} for _, row in df.iterrows()]
            if records:
                coll.insert_many(records)
            print(f"{path.name} [{sheet}] -> {coll.name}：{len(records)} 行")


if __name__ == "__main__":
    main(sys.argv[1])
```

运行（注意路径两头有英文双引号，因为中间有空格）：

```
python import_folder.py "d:\同步安装包\AI Agent 工程\Week13-风险案例智能体RiskCase Agent\RiskCase\01_原始资料\定期报告"
```

> 这是**原样存档**，宽表结构没动。等 Agent 开发时，再由代码把宽表洗成 `financial_indicators` 长表——那一步交给写代码的人，你现在不用管。

PDF 公告不进数据库。`announcements` 集合存的是**登记信息**（标题、日期、文件路径、hash、额度、品种、场所、工具），正文文件留在 `01_原始资料\公司公告`，库里只存路径。登记表在 Excel 里维护好，按 3.1 的 CSV 方式或改两行脚本灌入即可。

### 3.3 方式三：mongoimport 命令行（了解即可）

`mongoimport` 属于单独的 Database Tools 包，装它要去 `https://www.mongodb.com/try/download/database-tools`（选 Windows zip，解压即用）。有了方式一和方式二，这条路用不上，知道存在就行。

### 3.4 入库后自检五条

| 检查 | 在 Compass 里怎么做 | 应看到 |
| --- | --- | --- |
| 行数对得上 | 点集合看 DOCUMENTS 计数 | `market_history` 12,567；`market_valuation_snapshot` 5,352 |
| 没有假零 | 筛选 `{ "value": 0 }` 抽几条 | 0 的行确有业务含义（如真实零成交），缺失都应是空值 |
| 日期是字符串 | 看任意一条 `observed_at` | `"2026-11-09"` 形式，两边带双引号 |
| 来源可回溯 | 随机取一条，记下 `source_id`，去 `sources_permissions` 搜 | 能搜到同一 `source_id`，且 hash 与清洗报告 05 表一致 |
| 中文没乱码 | 看缺口表的 `missing_reason` | 正常显示汉字 |

## 4. 查询与日常维护

### 4.1 Compass 点选查询

点开集合 → 上方筛选栏输入条件 → **Apply**。常用速查：

| 想看什么 | 筛选栏里输入 |
| --- | --- |
| 裕能的全部财务指标 | `{ "company_id": "301358.SZ" }` |
| LC 主力 2026 年 10 月以后的收盘 | `{ "instrument_code": "LC.GFE", "indicator": "close", "observed_at": { "$gte": "2026-10-01" } }` |
| LC2701 与 LC2707 的全部报价 | `{ "instrument_code": { "$in": ["LC2701.GFE", "LC2707.GFE"] } }` |
| 合约代码以 LC27 开头的 | `{ "instrument_code": { "$regex": "^LC27" } }` |
| 模型权限未知的来源 | `{ "model_permission": "UNKNOWN" }` |

排序：筛选栏下方 Sort 填 `{ "observed_at": -1 }` 是按日期从新到旧。字段名以实际灌入为准，字段名敲错会返回空结果——先点一条文档看清楚字段怎么拼的。

### 4.2 建索引（数据过万就做）

索引是查询的目录。点集合 → **INDEXES** 标签 → **CREATE INDEX**，JSON 里填：

```json
{ "instrument_code": 1, "observed_at": 1 }
```

给 `market_history`、`market_valuation_snapshot` 都建这一个；`financial_indicators`（将来）建 `{ "company_id": 1, "report_period": 1 }`。也可以在 Agent 的脚本里建，见 6.2。

### 4.3 备份与恢复

现在阶段每周手动备一次就够：

1. 装 Database Tools（3.3 节的网址，zip 版解压到 `D:\tools\mongodb-tools`）。
2. cmd 里执行（一行）：

   ```
   "D:\tools\mongodb-tools\bin\mongodump.exe" --uri "mongodb://localhost:27017/?replicaSet=rs0" --db riskcase --out "D:\backup\riskcase_2026-11-20"
   ```

3. 恢复（覆盖到库之前先想三遍，问一句要不要恢复）：

   ```
   "D:\tools\mongodb-tools\bin\mongorestore.exe" --uri "mongodb://localhost:27017/?replicaSet=rs0" --drop "D:\backup\riskcase_2026-11-20"
   ```

## 5. 接入后续做成的 RiskCase Agent

### 5.1 Agent 会怎么用这个库

一次完整分析的数据流是：**读案例库 → 算相似度 → 组装输出包 → 写回留痕**。对应到集合：

| 步骤 | 读 | 写 |
| --- | --- | --- |
| 1. 接任务 | `tasks`（基座写入） | — |
| 2. 权限过滤 | `sources_permissions`（`model_permission` 不是 ALLOWED 的来源，其数据不进模型） | — |
| 3. 拉目标企业材料 | `announcements`、`financial_indicators`、`deriv_notes`（目标侧） | — |
| 4. 拉案例库 | 四家公司的同上三集合 + `case_companies` | — |
| 5. 拉行情 | `market_history`、`market_valuation_snapshot`、`implied_forwards` | — |
| 6. 算相似度并写明细 | — | `case_match_results`（每条：目标、案例、总分、分维度分、覆盖率的分数出处） |
| 7. 组装 CaseAnalysisBundle | 上面全部 | `report_versions` |
| 8. 留痕 | — | `audit_events`（谁、何时、用了哪些 source_id、产出哪个 bundle_id） |

`case_match_results` 是我们新引入的集合，schema 见配套文档《RiskCase 输入输出与相似度量化方案》4.8 节。

### 5.2 你现在要为 Agent 准备的三件事

1. **副本集已配**（1.4 节）——事务用得上，这是契约硬要求。
2. **`source_id` 纪律**——每行数据都能靠 `source_id` 回溯到原件与权限，这是 Agent 组包时填 `reference_ids` 的唯一依据。入库时发现某行没有 `source_id`，宁可不入库。
3. **连接串别写死在代码里**——存环境变量。cmd 里执行一次（永久生效，新开 cmd 后可用）：

   ```
   setx MONGODB_URI "mongodb://localhost:27017/?replicaSet=rs0"
   ```

### 5.3 交给写 Agent 的人的连接模板

这段是给后续开发者的起跑线，你不需要看懂，放进任务卡即可：

```python
import os
from pymongo import MongoClient

client = MongoClient(os.environ["MONGODB_URI"])   # setx 设好的环境变量
db = client["riskcase"]

# 建索引（首次运行一次即可）
db.market_history.create_index([("instrument_code", 1), ("observed_at", 1)])
db.market_valuation_snapshot.create_index([("instrument_code", 1), ("observed_at", 1)])
db.sources_permissions.create_index([("source_id", 1)], unique=True)

# 事务示例：相似度明细与审计事件要么都写进去，要么都不写（副本集才支持）
with client.start_session() as s:
    with s.start_transaction():
        db.case_match_results.insert_many(matches, session=s)
        db.audit_events.insert_one(event, session=s)
```

将来基座统一部署时，`MONGODB_URI` 换成基座给的地址（可能有账号密码），代码一行不用改——这就是环境变量的意义。

### 5.4 与基座契约的边界

- `contracts.md` D1 里的 `tasks`、`delivery_intents` 等集合由**基座端建和管**，我们的 Agent 只读任务、按约定写回，不自己造这些集合。
- 输出包的必填字段（`bundle_id`、`generation_id`、`input_hash` 等）在组装时从库里现取，不靠人工记忆，schema 见 `agent-bundles.v1.schema.json`。
- 基座的 `mongo-collections-draft.md` 冻结后，若与本文件第 2 章冲突，以基座为准并回来改这份文档。

## 6. 常见坑（按踩中概率排序）

| # | 症状 | 原因与解法 |
| --- | --- | --- |
| 1 | 跑事务报 `Transaction numbers are only allowed on a replica set member` | 没配副本集。回到 1.4 节补 `mongod.cfg` 两行 + `rs.initiate()` |
| 2 | CSV 导入后中文乱码 | Excel 存成了普通 CSV（GBK 编码）。重存为"CSV UTF-8" |
| 3 | 筛选有值却查不出来 | 字段名拼写不一致（如 `sourceId` 与 `source_id`）。点开一条文档核对字段名 |
| 4 | 数字变成了字符串类型 | CSV 导入的类型推断。正式数据走 Python 脚本入库 |
| 5 | 缺失处出现 `"nan"` 字符串 | Excel 空格被 pandas 读成 NaN 后又被转了字符串。用 3.2 脚本的 `clean_value`，它统一转 null |
| 6 | 同一批数据翻倍 | 重复导入。3.2 脚本已用 `drop()` 全量重建；手工导入前先清集合 |
| 7 | 日期没法排序比较 | 存了中文日期（`2026年11月9日`）。统一 `"YYYY-MM-DD"` 字符串 |
| 8 | 单位对不上（万元 vs 元） | 入库时未换算。按 2.2 约定统一元，`unit` 字段写明；裕能"主要供应商与客户"那张表说明页写万元、实际是元，抄数前先看数量级 |
| 9 | 0 和缺失分不清 | 入库时图省事填了 0。违反下游清单第 3 条，缺失必须 null，真实零在 `qa_records` 里说明 |
| 10 | 别的电脑连不上你的库 | 默认只监听本机（127.0.0.1），这是安全默认，**不要**为了图方便改成 0.0.0.0。要共享就整库备份发给对方，或找基座端统一部署 |

## 附：本次安装入库的检查清单

- [ ] Compass 能连 `mongodb://localhost:27017/?replicaSet=rs0`
- [ ] `rs.status()` 返回 `"ok": 1`（在 `_> TERMINAL` 里执行）
- [ ] 九张成品表入完，行数与清洗报告 §1 一致
- [ ] 裕能定期报告 10 个 xlsx 已原样存档入库
- [ ] `sources_permissions` 里每条都能按 `source_id` 查到
- [ ] `market_history` 索引 `{ "instrument_code": 1, "observed_at": 1 }` 已建
- [ ] `MONGODB_URI` 环境变量已 `setx`
- [ ] 备份做过一次，且知道从哪恢复
