#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 2 步 · 清洗（HTML → 结构化 Markdown 中间件）

对应第六课「加工」的三条：
- 二进制/网页都不是可用的语义载体：先取正文节点（#fontzoom），丢弃导航、分享栏、字体控件
- 用规则（Python）把事情做完：段内空白归一、行尾对齐、空段剔除、全角&ensp;转普通空格
- 大模型不参与改写：只做确定性清洗，不改一个字（保留原词，便于回溯官方原文）

输入：data/raw/batchNN.html（collect.py 落盘）
输出：data/clean/batchNN.json  —— 通知 + 逐案例正文（纯文本段数组）
      data/clean/batchNN.md    —— 合并版预览（没有元信息头，enrich.py 才加）
      reports/cleaning-report.json
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
REPORTS = ROOT / "reports"

CASE_NO_RE = re.compile(r"^（检例第(\d+)号）$")
DATE_CN_RE = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日")
THEME_RE = re.compile(r"（([^（）]{1,20}?)主题）")
SPACE_CHARS = "\u00a0\u2002\u2003\u2009\u3000\t"


def norm(s: str) -> str:
    """只折叠空白，不改字。"""
    s = s.translate({ord(c): " " for c in SPACE_CHARS})
    s = re.sub(r"[ ]+", " ", s)
    return s.strip()


def para_text(el) -> str:
    # get_text("") 而不是 " "：中文段落里的 <span> 不能被人为切开
    return norm(el.get_text(""))


def parse_batch(path: Path) -> dict:
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
    tit = soup.select_one(".detail_tit")
    ext = soup.select_one(".detail_extend1")
    zoom = soup.select_one("#fontzoom")
    drop_cnt = len(soup.select(".share_icon, .extend_font, .detail_extend, script, style"))
    paras: list[str] = []
    raw_p = 0
    if zoom:
        for p in zoom.find_all("p"):
            raw_p += 1
            t = para_text(p)
            if t:
                paras.append(t)

    # 切案例：段落恰为「（检例第N号）」时，其前一段是案例名
    marks = [i for i, t in enumerate(paras) if CASE_NO_RE.match(t)]
    if not marks:
        raise ValueError(f"{path.name}: 未找到「（检例第N号）」段落，页面结构可能变了")

    notice = paras[: marks[0] - 1]          # 通知正文（不含首个案例名）
    notice_join = " ".join(notice)
    theme = THEME_RE.search(notice_join)
    theme = theme.group(1) if theme else ""
    if not theme:
        # 有的批次写成「作为第NN批指导性案例（检察公益诉讼起诉指导性案例）发布」，没有「主题」二字
        m = re.search(r"指导性案例（([^（）]+?)）发布", notice_join)
        if m:
            theme = re.sub(r"指导性案例$", "", m.group(1)).strip()
    doc_date = ""
    for m in DATE_CN_RE.finditer(" ".join(notice)):
        doc_date = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

    cases = []
    for k, i in enumerate(marks):
        no = int(CASE_NO_RE.match(paras[i]).group(1))
        end = (marks[k + 1] - 1) if k + 1 < len(marks) else len(paras)
        cases.append(
            {
                "case_no": f"检例第{no}号",
                "no": no,
                "title": paras[i - 1],
                "paragraphs": paras[i + 1 : end],
            }
        )

    page_date = ""
    source = ""
    if ext:
        ext_t = norm(ext.get_text(" ", strip=True))
        mm = re.search(r"时间[：:]\s*(\d{4}-\d{2}-\d{2})", ext_t)
        page_date = mm.group(1) if mm else ""
        mm = re.search(r"来源[：:]\s*(\S+)", ext_t)
        source = mm.group(1) if mm else ""

    return {
        "batch_title": norm(tit.get_text("") if tit else ""),
        "page_date": page_date,
        "doc_date": doc_date,
        "source_site": source,
        "theme": theme,
        "notice": notice,
        "cases": cases,
        "stats": {
            "raw_p": raw_p,
            "kept_p": len(paras),
            "empty_dropped": raw_p - len(paras),
            "shell_nodes_dropped": drop_cnt,
        },
    }


def to_md(d: dict) -> str:
    L = [f"# {d['batch_title']}", ""]
    L += ["> 发布：最高人民检察院 · 来源：高检网 · 通知落款：" + (d["doc_date"] or "—"), ""]
    for t in d["notice"]:
        L += [t, ""]
    for c in d["cases"]:
        L += [f"## {c['title']}（{c['case_no']}）", ""]
        for p in c["paragraphs"]:
            L += [p, ""]
    return "\n".join(L).rstrip() + "\n"


def main() -> int:
    CLEAN.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    report = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "batches": []}
    for k in sorted(manifest, key=int):
        meta = manifest[k]
        src = ROOT / meta["file"]
        d = parse_batch(src)
        d.update({"batch_no": int(k), "url": meta["url"], "fetched_at": meta["fetched_at"], "raw_file": meta["file"]})
        out_json = CLEAN / f"batch{int(k):02d}.json"
        out_json.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (CLEAN / f"batch{int(k):02d}.md").write_text(to_md(d), encoding="utf-8")
        cjk = sum(len(re.findall(r"[\u4e00-\u9fff]", p)) for c in d["cases"] for p in c["paragraphs"])
        report["batches"].append(
            {
                "batch_no": d["batch_no"],
                "batch_title": d["batch_title"],
                "cases": len(d["cases"]),
                "cjk_chars": cjk,
                "doc_date": d["doc_date"],
                "page_date": d["page_date"],
                **d["stats"],
            }
        )
        print(f"[清洗] 第{k}批 → {out_json.name}：{len(d['cases'])} 例 / {cjk} 汉字 / 段 {d['stats']['raw_p']}→{d['stats']['kept_p']}")
    (REPORTS / "cleaning-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
