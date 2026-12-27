# -*- coding: utf-8 -*-
"""企业概况批量补齐（v23）：WIND 公司简介 → companies.json overview。

来源：WIND stock_get_company_profile（公司身份与业务定位.基础业务说明.公司简介）——
负责人要求：企业概况以 WIND 描述为准，不出现基准期/主原料/敞口等分析词汇。
"""
import json
import subprocess
import sys
from pathlib import Path

SKILL = Path.home() / ".agents" / "skills" / "wind-mcp-skill"
APP = Path(__file__).resolve().parents[1] / "riskcase-app"
SRC_TAG = "WIND-Alice-2026-12-27-profile"


def call_profile(wind_code):
    arg = json.dumps({"windCode": wind_code}, ensure_ascii=False)
    r = subprocess.run(["node", "scripts/cli.mjs", "call",
                        "stock_get_company_profile", arg],
                       cwd=str(SKILL), capture_output=True, timeout=120)
    out = r.stdout.decode("utf-8", "ignore")
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"error": out[:200]}


def extract_intro(j):
    d = j.get("company_profile") or j.get("data") or j
    base = (d.get("公司身份与业务定位") or {}).get("基础业务说明") or {}
    intro = base.get("公司简介") or base.get("主要产品及业务") or ""
    return str(intro).strip()


def main():
    comp_path = APP / "data" / "companies.json"
    comps = json.loads(comp_path.read_text(encoding="utf-8"))
    report = []
    for c in comps["companies"]:
        cid = c["company_id"]
        if c.get("overview"):
            report.append({"company_id": cid, "status": "SKIP（已有）"})
            continue
        j = call_profile(cid)
        intro = extract_intro(j) if "error" not in j else ""
        if not intro:
            report.append({"company_id": cid, "status": "FAIL", "detail": str(j)[:100]})
            continue
        c["overview"] = intro
        c["overview_source"] = SRC_TAG
        report.append({"company_id": cid, "status": "OK", "chars": len(intro)})
    comp_path.write_text(json.dumps(comps, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = sum(1 for r in report if r["status"] == "OK")
    print(json.dumps({"ok": ok, "fail": [r for r in report if r["status"] == "FAIL"]},
                     ensure_ascii=False)[:400])


if __name__ == "__main__":
    main()
