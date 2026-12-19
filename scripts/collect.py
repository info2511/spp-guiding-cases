#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 1 步 · 增量采集（最高人民检察院「指导性案例」）

做什么
------
列表页 →（按批号增量）→ 批次页原始 HTML → data/raw/

设计约束（对应第六课「采集」三档里的「自动」档）
- 低频：默认只补最新 2 个尚未采集的批次，每请求间隔 2 秒
- 合规：仅公开栏目、无登录；UA 标明用途；不抓全文站（只走官方列表给出的链接）
- 增量：data/raw/manifest.json 记录已落盘批次（含 sha256），重跑只补新批次
- 可回退：原始 HTML 原样保留，清洗失败可原地重读，不必重抓

用法
----
    python3 scripts/collect.py                 # 增量：最多补 2 个新批次
    python3 scripts/collect.py --max-new 1     # 只补 1 个
    python3 scripts/collect.py --dry-run       # 只看列表里有哪些新批次，不下载
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "manifest.json"

LIST_URL = "https://www.spp.gov.cn/spp/jczdal/index.shtml"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "legal-data-pipeline/0.1 (personal study; low-frequency incremental; github.com/info2511)"
)


def fetch(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def parse_list(html: str) -> list[dict]:
    """从列表页取 /spp/jczdal/... 的批次链接，按批号倒序。"""
    out: dict[int, dict] = {}
    for m in re.finditer(
        r'href="(/spp/jczdal/\d{6}/t\d{8}_\d+\.shtml)"[^>]*>\s*([^<]+?)\s*<', html
    ):
        path, title = m.group(1), m.group(2).strip()
        mm = re.search(r"第([一二三四五六七八九十百零〇\d]+)批", title)
        if not mm:
            continue
        no = cn_to_int(mm.group(1))
        if no is None:
            continue
        out.setdefault(no, {"batch_no": no, "title": title, "url": "https://www.spp.gov.cn" + path})
    return sorted(out.values(), key=lambda x: x["batch_no"], reverse=True)


_CN = {"零": 0, "〇": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn_to_int(s: str) -> int | None:
    """一 → 1；六十三 → 63；一百零五 → 105。够用到三位数。"""
    if s.isdigit():
        return int(s)
    if "百" in s:
        a, _, b = s.partition("百")
        h = _CN.get(a, 1) if a else 1
        rest = cn_to_int(b) if b else 0
        return h * 100 + (rest or 0)
    if "十" in s:
        a, _, b = s.partition("十")
        t = _CN.get(a, 1) if a else 1
        u = _CN.get(b, 0) if b else 0
        return t * 10 + u
    if len(s) == 1 and s in _CN:
        return _CN[s]
    return None


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {}


def save_manifest(m: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="增量采集最高检指导性案例批次页")
    ap.add_argument("--max-new", type=int, default=2, help="本次最多新抓几个批次（默认 2）")
    ap.add_argument("--delay", type=float, default=2.0, help="批次页之间的间隔秒数（默认 2）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    print(f"[列表] {LIST_URL}")
    html = fetch(LIST_URL).decode("utf-8", "ignore")
    batches = parse_list(html)
    print(f"[列表] 解析到 {len(batches)} 个批次（{batches[-1]['batch_no']}–{batches[0]['batch_no']}）")

    manifest = load_manifest()
    todo = [b for b in batches if str(b["batch_no"]) not in manifest]
    print(f"[增量] 已入库 {len(manifest)} 批；新增候选 {len(todo)} 批：" + "、".join(f"第{b['batch_no']}批" for b in todo[:6]))
    if args.dry_run or not todo:
        return 0

    picked = todo[: args.max_new]
    for k, b in enumerate(picked):
        no = b["batch_no"]
        print(f"[抓取] 第{no}批 {b['title']}  {b['url']}")
        raw = fetch(b["url"])
        fn = RAW / f"batch{no:02d}.html"
        fn.write_bytes(raw)
        soup = BeautifulSoup(raw.decode("utf-8", "ignore"), "html.parser")
        page_date = ""
        el = soup.select_one(".detail_extend1")
        if el:
            mm = re.search(r"时间[：:]\s*(\d{4}-\d{2}-\d{2})", el.get_text(" ", strip=True))
            page_date = mm.group(1) if mm else ""
        manifest[str(no)] = {
            "batch_no": no,
            "title": b["title"],
            "url": b["url"],
            "file": f"data/raw/{fn.name}",
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "page_date": page_date,
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        save_manifest(manifest)
        if k < len(picked) - 1:
            time.sleep(args.delay)
    print(f"[完成] 本次新增 {len(picked)} 批；manifest 共 {len(manifest)} 批")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
