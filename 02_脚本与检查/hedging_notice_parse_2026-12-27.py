# -*- coding: utf-8 -*-
"""本地档案库套保公告六要素解析入库（v16——公告原文正源通道）。

源：RiskCase/01_原始资料/公司公告/*.pdf（已批量提取至 data_raw/local_archive/）
产：companies.json 每家 hedging_notices[]（按年度的结构化公告要素，REAL 来源）

要素（公告标准结构）：投资目的 / 交易品种 / 交易工具 / 交易场所 / 交易金额
（保证金上限 + 最高合约价值上限，可循环滚动）/ 授权期限 / 资金来源 /
审议程序 / 制度名称 / 风控措施 / 会计处理。

同时修正画像 CG 数据的基准年口径：CG2/CG4 以基准年（2025）公告为准，
替代此前"最近有值年度"（误取 2026）。
"""
import json
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "riskcase-app"
ARCH = APP / "data_raw" / "local_archive"
TXT_SRC = APP / "data" / "company_notice_txt"

RE_MARGIN = re.compile(r"保证金及权利金上限[^不]{0,160}不超过人民币?\s*([0-9][0-9,.]*)\s*亿元")
RE_MARGIN2 = re.compile(r"保证金最高额度不超过[^人]{0,80}人民币\s*([0-9][0-9,.]*)\s*亿元")
RE_CONTRACT = re.compile(r"最高合约价值不超过人民币?\s*([0-9][0-9,.]*)\s*亿元")
RE_YEAR = re.compile(r"(\d{4})\s*年度")
RE_SYSTEM = re.compile(r"《([^》]*?(?:套期保值|套保)[^》]*?制度)》")
RE_ROLLING = re.compile(r"循环滚动使用")


def _seg(text: str, heading: str, max_len: int = 220) -> str:
    """抓"（X）标题"之后的段落（至下一个（Y）标题或段末）。"""
    i = text.find(heading)
    if i < 0:
        return None
    seg = text[i + len(heading):]
    # 截断到下一个（数字/汉字）小节标题
    m = re.search(r"\n（[一二三四五六七八九十]+）", seg)
    if m:
        seg = seg[:m.start()]
    return re.sub(r"\s+", " ", seg).strip()[:max_len]


def parse_notice(text: str, file_name: str, title: str | None = None) -> dict | None:
    m = RE_YEAR.search(text)
    if m:
        year = int(m.group(1))
    else:
        # 无年度表述（万润式"开展业务"公告）：按发布月推断——10 月后发布授权次年
        dm = re.search(r"(\d{4}-\d{2}-\d{2})", file_name or title or "")
        if not dm:
            return None
        year = int(dm.group(1)[:4]) + (1 if int(dm.group(1)[5:7]) >= 10 else 0)
    margin = RE_MARGIN.search(text) or RE_MARGIN2.search(text)
    contract = RE_CONTRACT.search(text)
    sysd = RE_SYSTEM.search(text)
    tools_seg = _seg(text, "交易工具")
    purpose_seg = _seg(text, "投资目的") or _seg(text, "交易目的")
    return {
        "year": year,
        "notice_date": (file_name or title or "").split("_")[-1].replace(".pdf", ""),
        "file": title or file_name,
        "purpose": purpose_seg,
        "varieties": _seg(text, "交易品种"),
        "instruments_raw": tools_seg,
        "venue": _seg(text, "交易场所"),
        "margin_cap_yi": float(margin.group(1).replace(",", "")) if margin else None,
        "contract_cap_yi": float(contract.group(1).replace(",", "")) if contract else None,
        "rolling": bool(RE_ROLLING.search(text)),
        "authorization_period": _seg(text, "授权期限"),
        "funding_source": _seg(text, "资金来源"),
        "review_process": (_seg(text, "已履行及拟履行的审议程序")
                            or _seg(text, "审议程序") or _seg(text, "董事会审议情况"))[:220]
        if (_seg(text, "审议程序") or _seg(text, "董事会审议情况")) else None,
        "system_name": f"《{sysd.group(1)}》" if sysd else None,
        "source_type": "REAL",
    }


def extract_instruments(raw: str | None) -> list[str]:
    if not raw:
        return []
    out = []
    for kw, name in (("期货", "期货"), ("期权", "期权"), ("远期", "远期"), ("掉期", "掉期")):
        if kw in raw and name not in out:
            out.append(name)
    return out


def _load_txt_docs(txt_dir: Path) -> dict:
    """WIND 转录 txt 文档池：{code: [{file, title, date, text}]}。"""
    out: dict = {}
    if not txt_dir.exists():
        return out
    for tx in sorted(txt_dir.glob("*.txt")):
        code = tx.name.split("_")[0]
        full = tx.read_text(encoding="utf-8")
        body = full.split("【URL】", 1)[-1].split("\n", 1)[-1]
        title_m = re.search(r"【公告标题】([^\n]+)", full)
        date_m = re.search(r"【发布日期】([^\n]+)", full)
        out.setdefault(code, []).append({
            "file": tx.name,
            "title": title_m.group(1).strip() if title_m else tx.name,
            "date": date_m.group(1).strip() if date_m else "",
            "text": body})
    return out


def main():
    comp_path = APP / "data" / "companies.json"
    comps = json.loads(comp_path.read_text(encoding="utf-8"))
    txt_docs = _load_txt_docs(APP / "data" / "company_notice_txt")

    # 文档池：本地 PDF 提取（local_archive）+ WIND 转录 txt，按公司前缀合并
    pool: dict[str, list[dict]] = {}
    for f in sorted(ARCH.glob("*.json")):
        if f.name.startswith("_"):
            continue
        code = f.stem.split(".")[0]
        pool.setdefault(code, []).extend(json.loads(f.read_text(encoding="utf-8")))
    for code, docs in txt_docs.items():
        pool.setdefault(code, []).extend(docs)

    report = []
    for code in sorted(pool):
        cid_full = next((c.get("company_id") for c in comps.get("companies", [])
                         if str(c.get("company_id") or "").split(".")[0] == code), code)
        notices = []
        for doc in pool[code]:
            text = doc.get("text") or doc.get("content") or ""
            if not re.search(r"套期保值", text) or not re.search(r"保证金", text):
                continue
            if re.search(r"可行性分析报告|核查意见|专项报告|审计机构|问询函", text[:300]):
                continue
            title_m = re.search(r"关于[^\n]{4,60}?公告", text[:400])
            name = title_m.group(0) if title_m else doc.get("title") or doc.get("file", "")
            n = parse_notice(text, doc.get("file", ""), title=name)
            if n and (n["margin_cap_yi"] or n["contract_cap_yi"]):
                n["instruments"] = extract_instruments(n.get("instruments_raw"))
                notices.append(n)
        # 去重（同年度同金额同工具视为同一公告的多源版本，保留信息最全的一条）
        uniq: dict = {}
        for n in notices:
            k = (n["year"], n["contract_cap_yi"], n["margin_cap_yi"])
            if k not in uniq or len(json.dumps(n, ensure_ascii=False)) > len(json.dumps(uniq[k], ensure_ascii=False)):
                uniq[k] = n
        notices = sorted(uniq.values(), key=lambda x: x["year"])
        target = next((c for c in comps.get("companies", [])
                       if str(c.get("company_id") or "").split(".")[0] == code), None)
        if target is not None:
            target["hedging_notices"] = notices
        report.append((code, len(notices),
                       [f"{n['year']}年:{n['contract_cap_yi']}亿/{n['margin_cap_yi']}亿/{'+'.join(n.get('instruments') or [])}" for n in notices]))
    comp_path.write_text(json.dumps(comps, ensure_ascii=False, indent=2), encoding="utf-8")
    for code, n, detail in report:
        print(code, f"{n} 份公告入库")
        for d in detail:
            print("   ", d)


if __name__ == "__main__":
    main()
