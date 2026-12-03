# src/lib/cli.py
"""RiskCase CLI 壳（Task 11）：analyze / ask / REPL 三入口。

壳纪律（控制器 2026-12-01 裁定 1/4）：本模块只做参数分发、表单/数据装载
与结果打印，不含任何业务逻辑——敞口判断、相似度评分、采纳分流、检索、
LLM、核验全部在 analyze / similarity / qa / verify / retrieval。红线线值
仅直读 similarity.RED_LINES 常量做展示，不做任何判定计算。测试注入替身
即禁真调（test_cli.py monkeypatch analyze.run_analysis / qa.answer）。

版本登记（改动在此追加，不改历史行）：
- v1（2026-12-03，Task 11）：初版 main(argv) + analyze/ask/REPL。
  - analyze <form.yaml>：load_form（YAML → CompanyForm；顶层 user_provided /
    demo_assumptions 标记键放行剥离，未知字段报错不静默——fail-honest，
    字段名打错静默丢弃等于伪造数据）→ run_analysis → 六段打印：敞口判断
    （方向/红线/C1C2 现算/红线线值）→ 可参照清单（band/总分/红线/理由）
    → 不可参照清单（反面教材理由含 C1/C2 数值）→ 行业背景备查 → 分析建议
    → 缺口声明。清单理由串原样透传（analyze._reason 确定性拼接，不过 LLM）。
  - ask "<问题>"：qa.answer → 回答/来源/缺口打印。向量库惰性装载：
    vector_store/ 缺失或打开失败 → collection=None 退结构化单路并 stderr
    提示（fail-honest，不假装两路都在）。
  - 无参数进 REPL：`问> ` 提示，exit / quit 退出，逐问复用 ask 打印。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from pydantic import ValidationError

from src.lib import analyze, qa
from src.lib.analyze import CompanyForm
from src.lib.data_store import load_all
from src.lib.ingest import COLLECTION_NAME, VECTOR_STORE_DIR
from src.lib.similarity import RED_LINES

REPL_PROMPT = "问> "
EXIT_WORDS = ("exit", "quit")

_LINE = "=" * 64
_THIN = "-" * 64

# 表单 YAML 顶层允许的非表单标记键（demo 口径声明，不进 CompanyForm）
_FORM_MARKER_KEYS = {"user_provided", "demo_assumptions"}


# ---------------------------------------------------------------------------
# 表单装载（纯装载，不做任何字段加工/插补）
# ---------------------------------------------------------------------------

def load_form(path: str) -> CompanyForm:
    """演示表单 YAML → CompanyForm。

    顶层标记键（user_provided / demo_assumptions）放行剥离；未知键报错
    （fail-honest）；缺填/类型不符由 CompanyForm 校验兜底。
    """
    payload = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"表单文件须是 YAML 映射：{path}")
    unknown = sorted(set(payload) - set(CompanyForm.model_fields) - _FORM_MARKER_KEYS)
    if unknown:
        raise ValueError(f"表单含未知字段：{'、'.join(unknown)}"
                         f"（表单字段外的合法键仅 {'、'.join(sorted(_FORM_MARKER_KEYS))} 标记）")
    return CompanyForm(**{k: payload[k] for k in CompanyForm.model_fields if k in payload})


# ---------------------------------------------------------------------------
# 展示格式化（仅展示，不计算）
# ---------------------------------------------------------------------------

def _pct(v) -> str:
    """0.0417 → 4.17%；None → 未披露。"""
    return "未披露" if v is None else f"{round(float(v) * 100, 2):g}%"


def _num(v) -> str:
    return "未披露" if v is None else str(round(float(v), 4))


def _red_line_values() -> str:
    """红线四线值展示串（similarity.RED_LINES 常量直读，仅展示）。"""
    return (f"C1<{_pct(RED_LINES['c1_low'])} 或 C2<{_pct(RED_LINES['c2_low'])} 为低配；"
            f"C1>{_pct(RED_LINES['c1_high'])} 或 C2>{_pct(RED_LINES['c2_high'])} 为超配")


def _print_list(title: str, entries: list) -> None:
    print(f"\n{title}（{len(entries)} 家）")
    for i, e in enumerate(entries, 1):
        insufficient = "｜INSUFFICIENT_DATA" if e.get("insufficient") else ""
        print(f"  {i}. {e.get('company_name') or '?'}（{e.get('company_id') or '?'}）"
              f"｜band={e.get('band')}｜总分={_num(e.get('total_score'))}"
              f"｜红线={e.get('red_line_status')}{insufficient}")
        print(f"     理由：{e.get('reason') or '（无）'}")
    if not entries:
        print("  （无）")


# ---------------------------------------------------------------------------
# analyze / ask 打印
# ---------------------------------------------------------------------------

def _print_analysis(result: dict) -> None:
    exp = result.get("exposure") or {}
    print(_LINE)
    print(f"RiskCase 套保风险分析报告｜{exp.get('company_name') or '?'}"
          f"（{exp.get('company_id') or '?'}）")
    print(f"基准日 {exp.get('as_of') or '?'}｜商品 {exp.get('commodity') or '?'}"
          f"｜案例库匹配 {len(result.get('matches') or [])} 家"
          "｜分数与分流均为确定性代码产出，LLM 仅解释")
    print(_LINE)

    print("【一、敞口判断】")
    print(f"- 方向：{exp.get('direction') or '?'}（{exp.get('direction_code') or '?'}）")
    print(f"- 覆盖率现算：C1={_pct(exp.get('c1'))}、C2={_pct(exp.get('c2'))}")
    print(f"- 红线线值：{_red_line_values()}")
    print(f"- 目标自身红线状态：{exp.get('red_line_status') or '未判定'}")

    _print_list("【二、可参照清单】（正面参考 / 未定级，可参照其披露与操作）",
                result.get("referenceable") or [])
    _print_list("【三、不可参照清单】（反面教材警示：以下操作触红线，不可参照）",
                result.get("not_referenceable") or [])
    _print_list("【四、行业背景备查】（相似度或数据不足，不构成可参照案例）",
                result.get("background") or [])

    print(f"\n【五、分析建议】")
    print(_THIN)
    print((result.get("advice") or "").strip() or "暂无数据")

    gaps = result.get("data_gaps") or []
    print(f"\n【六、缺口声明】（{len(gaps)} 条）")
    for g in gaps:
        print(f"- {g}")
    if not gaps:
        print("- （无缺口）")


def _print_answer(result: dict) -> None:
    print(_THIN)
    print("【回答】")
    print((result.get("answer") or "").strip() or "暂无数据")
    sources = result.get("sources") or []
    print(f"\n【来源】（{len(sources)} 条已核验出处）")
    for s in sources:
        print(f"- {s}")
    gaps = result.get("data_gaps") or []
    print(f"\n【缺口声明】（{len(gaps)} 条）")
    for g in gaps:
        print(f"- {g}")
    if not gaps:
        print("- （无缺口）")


# ---------------------------------------------------------------------------
# 资源装载与子命令
# ---------------------------------------------------------------------------

def _load_collection():
    """向量库惰性装载（壳的 I/O 装配）。

    vector_store/ 不存在或打开失败 → None：问答退结构化单路，stderr 提示。
    """
    if not Path(VECTOR_STORE_DIR).exists():
        print(f"[提示] 向量库目录 {VECTOR_STORE_DIR} 不存在，问答仅走结构化检索"
              "（公告原文路不可用）", file=sys.stderr)
        return None
    try:
        import chromadb  # 延迟导入：REPL/ask 才需要向量路
        return chromadb.PersistentClient(path=VECTOR_STORE_DIR).get_collection(COLLECTION_NAME)
    except Exception as exc:
        print(f"[提示] 向量库打开失败（{exc}），问答仅走结构化检索", file=sys.stderr)
        return None


def _cmd_analyze(form_path: str) -> int:
    if not Path(form_path).exists():
        print(f"[错误] 表单文件不存在：{form_path}", file=sys.stderr)
        return 2
    try:
        form = load_form(form_path)
    except (ValueError, ValidationError) as exc:
        print(f"[错误] 表单装载失败：{exc}", file=sys.stderr)
        return 2
    _print_analysis(analyze.run_analysis(form, load_all("data")))
    return 0


def _cmd_ask(question: str) -> int:
    _print_answer(qa.answer(question, load_all("data"), collection=_load_collection()))
    return 0


def _repl() -> int:
    store = load_all("data")
    collection = _load_collection()
    print("RiskCase 套保风险案例问答（REPL）｜输入问题回车提问，exit / quit 退出")
    while True:
        try:
            question = input(REPL_PROMPT).strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见。")
            return 0
        if not question:
            continue
        if question.lower() in EXIT_WORDS:
            print("再见。")
            return 0
        _print_answer(qa.answer(question, store, collection=collection))


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if not args:  # 无参数进 REPL（裁定 1）
        return _repl()
    parser = argparse.ArgumentParser(
        prog="python -m src.lib.cli",
        description="RiskCase 套保风险案例 CLI：表单分析 / 案例问答 / 交互问答")
    sub = parser.add_subparsers(dest="command", required=True, metavar="{analyze,ask}")
    p_a = sub.add_parser("analyze", help="企业表单分析：敞口判断、可参照/不可参照清单、建议、缺口")
    p_a.add_argument("form", help="企业表单 YAML 路径（如 data/demo_form.yaml）")
    p_q = sub.add_parser("ask", help="案例问答：回答、来源、缺口声明")
    p_q.add_argument("question", help="问题文本")
    ns = parser.parse_args(args)
    if ns.command == "analyze":
        return _cmd_analyze(ns.form)
    return _cmd_ask(ns.question)


if __name__ == "__main__":
    sys.exit(main())
