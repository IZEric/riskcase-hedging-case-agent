"""案例库数据装载。

load_all() 是引擎读数的唯一入口：逐文件 json.load data/ 下五个表，
缺文件给空列表不报错。数据文件不进 Git（.gitignore data/），
其正确性由 src/tests/test_data_consistency.py 保证。

单位纪律：金额一律亿元（*_100m 字段）；C1/C2 覆盖率永远现算
（C1 = notional_end_100m / cost_total_100m，C2 = notional_purchased_100m /
cost_total_100m），不落库。每条数值记录必须带 source_ids（文件名#页码）
与 source_quote（原文逐字摘抄），见 test_data_consistency.py。
"""
import json
from pathlib import Path

TABLES = ("companies", "financials", "deriv_notes", "announcements",
          "match_results", "market_reference")


def load_all(data_dir: str = "data") -> dict:
    """逐文件装载案例库；缺文件给空列表，不报错。

    两种文件形态（Task 9 修复轮，控制器裁定 1）：行表（companies 等）带同名
    包裹键，取键下列表；单例表（market_reference）是平面对象，整体入 store。
    """
    base = Path(data_dir)
    store: dict = {}
    for table in TABLES:
        path = base / f"{table}.json"
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and table in payload:
                store[table] = payload[table]
            else:
                store[table] = payload
        else:
            store[table] = []
    return store
