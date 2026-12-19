#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 4 步 · 增加元信息头 + 建索引

对应第六课「加工 · 元信息头」：标题 / 文号 / 发布时间 / 现行状态 / 效力层级
再补三组本仓库自用的字段：来源 URL、采集时间、脱敏与清洗记录

输出
----
data/cases/检例第257号.md   —— 每案一文件，YAML front matter + 正文
data/index.csv              —— 全部案例的目录（给检索/脚本用）
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
CASES = ROOT / "data" / "cases"

LEVEL = "最高人民检察院指导性案例（参照适用）"
STATUS = "现行有效"
STATUS_BASIS = "采集当日（{collected}）最高检「指导性案例」栏目仍在列；未见废止/替代公告"


def main() -> int:
    CASES.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / "data" / "raw" / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for f in sorted(CLEAN.glob("batch*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        m = manifest[str(d["batch_no"])]
        collected = m.get("fetched_at", "")[:10]
        for c in d["cases"]:
            fm = {
                "title": c["title"],
                "case_no": c["case_no"],
                "batch": d["batch_title"],
                "batch_no": d["batch_no"],
                "theme": d["theme"] or "未标注",
                "issuer": "最高人民检察院",
                "level": LEVEL,
                "doc_date": d["doc_date"],
                "published": d["page_date"],
                "status": STATUS,
                "status_basis": STATUS_BASIS.format(collected=collected),
                "source": d["url"],
                "source_site": "高检网（最高人民检察院官网）",
                "collected_at": collected,
                "version": "clean-v1",
                "desensitized": True,
            }
            head = yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000).strip()
            body = "\n\n".join(c["paragraphs"]).strip()
            md = f"---\n{head}\n---\n\n# {c['title']}（{c['case_no']}）\n\n{body}\n"
            out = CASES / f"{c['case_no']}.md"
            out.write_text(md, encoding="utf-8")
            rows.append(
                {
                    "case_no": c["case_no"],
                    "title": c["title"],
                    "batch_no": d["batch_no"],
                    "batch": d["batch_title"],
                    "theme": d["theme"],
                    "doc_date": d["doc_date"],
                    "published": d["page_date"],
                    "level": LEVEL,
                    "status": STATUS,
                    "chars": len(body),
                    "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()[:16],
                    "file": f"data/cases/{out.name}",
                    "source": d["url"],
                }
            )
            print(f"[元信息] {out.name}  ({len(body)} 字)")
    with open(ROOT / "data" / "index.csv", "w", encoding="utf-8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"[索引] data/index.csv：{len(rows)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
