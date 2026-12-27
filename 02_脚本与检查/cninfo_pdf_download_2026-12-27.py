# -*- coding: utf-8 -*-
"""巨潮资讯网公告 PDF 批量下载（v16c——12 家缺 PDF 公司的原始公告正本入库）。

通道（公开接口，无需登录）：
1. topSearch/query → orgId
2. hisAnnouncement/query → 公告列表（标题含 套期保值/衍生品，近 4 年）
3. static.cninfo.com.cn/{adjunctUrl} → PDF 下载

入库：RiskCase/01_原始资料/公司公告/{code}_{标题}_{日期}.pdf
（与本地已有 66 份 PDF 同目录同命名风格；WIND 转录 txt 保留作检索索引）
"""
import json
import re
import time
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "RiskCase" / "01_原始资料" / "公司公告"
HDRS = {"User-Agent": "Mozilla/5.0",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "http://www.cninfo.com.cn/new/index"}

TARGETS = [
    "300769.SZ", "002805.SZ", "603906.SH", "300432.SZ", "300037.SZ",
    "002407.SZ", "300014.SZ", "300750.SZ", "300919.SZ", "002074.SZ",
    "300207.SZ", "002738.SZ",
]


def post(url: str, data: dict, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(),
                                 headers=HDRS)
    return urllib.request.urlopen(req, timeout=timeout).read()


def get_orgid(code: str) -> str | None:
    body = post("http://www.cninfo.com.cn/new/information/topSearch/query",
                {"keyWord": code.split(".")[0], "maxNum": 5}).decode("utf-8", "ignore")
    for item in json.loads(body) or []:
        if item.get("code") == code.split(".")[0]:
            return item.get("orgId")
    return None


def list_announcements(code: str, org_id: str) -> list[dict]:
    body = post("http://www.cninfo.com.cn/new/hisAnnouncement/query", {
        "pageNum": 1, "pageSize": 30, "column": "szse" if code.endswith("SZ") else "sse",
        "tabName": "fulltext", "stock": f"{code.split('.')[0]},{org_id}",
        "searchkey": "套期保值", "seDate": "2022-01-01~2026-12-31",
        "isHLtitle": "true",
    }).decode("utf-8", "ignore")
    d = json.loads(body)
    return d.get("announcements") or []


def download(adjunct_url: str, dest: Path) -> int:
    req = urllib.request.Request(f"http://static.cninfo.com.cn/{adjunct_url}",
                                 headers={"User-Agent": "Mozilla/5.0"})
    data = urllib.request.urlopen(req, timeout=30).read()
    dest.write_bytes(data)
    return len(data)


def main(only: str | None = None):
    targets = [t for t in TARGETS if not only or t == only]
    for code in targets:
        org = get_orgid(code)
        if not org:
            print(code, "orgId 未找到")
            continue
        try:
            anns = list_announcements(code, org)
        except Exception as exc:
            print(code, "列表失败", str(exc)[:60])
            continue
        n = 0
        for a in anns:
            title = re.sub(r"</?em>", "", a.get("announcementTitle", ""))
            if re.search(r"摘要|英文|取消", title):
                continue
            adjunct = a.get("adjunctUrl", "")
            if not adjunct.lower().endswith(".pdf"):
                continue
            ts = a.get("announcementTime")
            date = time.strftime("%Y-%m-%d", time.localtime(ts / 1000)) if ts else ""
            safe = re.sub(r'[\\/:*?"<>|\s]+', "_", title)[:60]
            dest = DEST / f"{code.split('.')[0]}_{safe}_{date}.pdf"
            if dest.exists():
                continue
            try:
                size = download(adjunct, dest)
                n += 1
                print(f"  OK {title[:36]} | {size} bytes")
                time.sleep(0.6)
            except Exception as exc:
                print(f"  FAIL {title[:36]} | {str(exc)[:50]}")
        print(code, f"下载 {n} 份 PDF")


if __name__ == "__main__":
    only = sys.argv[1] if len(sys.argv) > 1 else None
    import sys
    main(only)
