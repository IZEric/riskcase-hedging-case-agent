# -*- coding: utf-8 -*-
"""转录第二轮：段落级商品/外汇区分 + 年度归属修正（C-G2 只收商品衍生品口径）。

规则：
- 公告内容按句切分，句内含 外汇/汇率/结售汇/利率/货币 → FX 标记；
  含 商品/碳酸锂/锂盐/原材料/铜/镍/大宗 → COMMODITY 标记
- 金额归属：句子的标记决定金额属于哪类；商品句才允许进 C-G2
- 年度归属：title 抓取优先 → content → 公告日期年份兜底
- 输出核对表（每家每年度：商品合约上限/保证金上限/外汇额度/制度/工具）
  ——人工核对后入库
"""
import importlib.util
import json
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cgT", HERE / "cg_transcribe_2026-12-26.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

RE_SENT = re.compile(r"[。；；\n]")
RE_FX = re.compile(r"外汇|汇率|结售汇|利率|货币|美元|换汇")
RE_COMM = re.compile(r"商品|碳酸锂|锂盐|锂矿|原材料|铜|镍|大宗|期货套期保值")
RE_CAP_ANY = re.compile(r"不超过(?:人民币)?\s*([0-9][0-9,.]*)\s*(亿元|万元)")
RE_CAP_MARGIN_KW = re.compile(r"保证金")
RE_YEAR_T = re.compile(r"(20[12][0-9])\s*年度")


def _caps_in(sent: str) -> list[float]:
    """句内全部额度（万元归一为亿元）。"""
    vals = []
    for num, unit in RE_CAP_ANY.findall(sent):
        v = float(num.replace(",", ""))
        vals.append(v if unit == "亿元" else v / 10000.0)
    return vals


def sentence_classify(sent: str) -> str:
    is_fx = bool(RE_FX.search(sent))
    is_comm = bool(RE_COMM.search(sent))
    if is_comm and not is_fx:
        return "COMM"
    if is_fx and not is_comm:
        return "FX"
    if is_comm and is_fx:
        return "MIXED"
    return "OTHER"


def extract_v2(items: list[dict]) -> list[dict]:
    out = []
    for it in items or []:
        title = it.get("title") or ""
        content = it.get("content") or ""
        if not re.search(r"套期保值|衍生品", title + content):
            continue
        # 年度归属：title 优先 → content → 公告日期年份
        m = RE_YEAR_T.search(title)
        if not m:
            m = RE_YEAR_T.search(content)
        year = int(m.group(1)) if m else int((it.get("date") or "0000")[:4] or 0)
        # 句级金额分类
        comm_caps, comm_margins, fx_caps, mixed_caps = [], [], [], []
        for sent in RE_SENT.split(content):
            cls = sentence_classify(sent)
            for v in _caps_in(sent):
                if cls == "COMM":
                    if RE_CAP_MARGIN_KW.search(sent) and "合约价值" not in sent and "合约金额" not in sent:
                        comm_margins.append(v)
                    else:
                        comm_caps.append(v)
                elif cls == "FX":
                    fx_caps.append(v)
                elif cls == "MIXED":
                    mixed_caps.append(v)
        balances = [(float(v.replace(",", "")), u) for v, u in T.RE_BALANCE.findall(content)]
        instruments = sorted({n for kw, n in
                              [("商品期货", "期货"), ("期权", "期权"), ("掉期", "掉期"),
                               ("远期", "远期")]
                              if kw in content})
        sysd = bool(re.search(
            r"(套期保值|套保|衍生品交易|证券投资及衍生品)[^《》]{0,12}管理制度|管理办法", content))
        out.append({
            "title": title[:60], "date": it.get("date"), "year": year,
            "comm_contract_cap_yi": max(comm_caps) if comm_caps else None,
            "comm_margin_cap_yi": max(comm_margins) if comm_margins else None,
            "fx_caps_yi": sorted(set(fx_caps)),
            "mixed_caps_yi": sorted(set(mixed_caps)),
            "margin_balance": balances[0] if balances else None,
            "instruments": instruments, "has_system": sysd,
            "is_special": "专项报告" in title,
            "is_authorize": bool(re.search(r"开展(商品期货)?套期保值|额度", title)),
        })
    return out


def main():
    lines = []
    store = {}
    for f in sorted(T.RAW_DIR.glob("*.json")):
        if f.name.startswith("_"):
            continue
        cid = f.stem
        raw = json.loads(f.read_text(encoding="utf-8"))
        rows = extract_v2(raw.get("items") or [])
        store[cid] = rows
        lines.append(f"===== {cid} ({len(rows)} 条) =====")
        by_year = defaultdict(list)
        for r in rows:
            by_year[r["year"]].append(r)
        for y in sorted(by_year):
            ry = by_year[y]
            cc = [r["comm_contract_cap_yi"] for r in ry if r["comm_contract_cap_yi"]]
            cm = [r["comm_margin_cap_yi"] for r in ry if r["comm_margin_cap_yi"]]
            fx = sorted({v for r in ry for v in r["fx_caps_yi"]})
            mx = sorted({v for r in ry for v in r["mixed_caps_yi"]})
            inst = sorted({i for r in ry for i in r["instruments"]})
            sysd = any(r["has_system"] for r in ry)
            spl = [r for r in ry if r["is_special"]]
            lines.append(
                f"  {y} | 商品合约={cc or '--'} | 商品保证金={cm or '--'} "
                f"| 外汇={fx or '--'} | 混合={mx or '--'} | 工具={inst or '--'} "
                f"| 制度={'有' if sysd else '--'} | 专项报告={len(spl)}")
        lines.append("")
    Path("C:/temp-demo/cg_review_v2.txt").write_text("\n".join(lines), encoding="utf-8")
    Path(T.RAW_DIR / "_extract_v2.json").write_text(
        json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written C:/temp-demo/cg_review_v2.txt |", len(store), "companies")


if __name__ == "__main__":
    main()
