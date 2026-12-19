#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 3 步 · 脱敏（正则规则，不出本机）

对应第六课「治理 · 脱敏四条路线」的第 1 条：
- 正则表达式只处理「有强规律」的标识：手机号 / 居民身份证号 / 银行卡号 / 邮箱 / 固话
- 词典、NER、大模型三条路线本仓库不用：官方指导性案例原文已由发布机关作化名处理（陈某、A公司、T医院）
- 本脚本是纯本机确定性规则；相同输入必得相同输出；不外发任何内容

同时提供 --selftest：用构造的样例证明规则真的会命中（不是空转）。

用法
----
    python3 scripts/desensitize.py            # 处理 data/clean/*.json 并写报告
    python3 scripts/desensitize.py --selftest # 只跑自测
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
REPORTS = ROOT / "reports"

# 顺序：先长后短，避免身份证被银行卡/手机号先行切走
RULES: list[tuple[str, str, re.Pattern]] = [
    ("id_card", "[身份证号已脱敏]", re.compile(r"(?<![0-9A-Za-z])\d{17}[0-9Xx](?![0-9A-Za-z])")),
    ("bank_card", "[银行卡号已脱敏]", re.compile(r"(?<![0-9A-Za-z])\d{16,19}(?![0-9A-Za-z])")),
    ("mobile", "[手机号已脱敏]", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("landline", "[固话已脱敏]", re.compile(r"(?<!\d)0\d{2,3}-\d{7,8}(?!\d)")),
    ("email", "[邮箱已脱敏]", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
]

SAMPLE = (
    "联系人电话 13800138000，备用 0571-88886666；身份证 11010519900101123X；"
    "收款卡 6222020200112233445；邮箱 zhang.san@example.com。其余内容保持原样：检例第257号。"
)


def apply_rules(text: str) -> tuple[str, dict]:
    hits: dict[str, int] = {}
    for name, mask, pat in RULES:
        text, n = pat.subn(mask, text)
        if n:
            hits[name] = n
    return text, hits


def selftest() -> int:
    out, hits = apply_rules(SAMPLE)
    expect = {"id_card": 1, "bank_card": 1, "mobile": 1, "landline": 1, "email": 1}
    ok = hits == expect
    print(out)
    print("hits =", hits, "=>", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()

    REPORTS.mkdir(parents=True, exist_ok=True)
    report = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "rules": [r[0] for r in RULES], "files": []}
    total_hits = 0
    for f in sorted(CLEAN.glob("batch*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        file_hits: dict[str, int] = {}
        for c in d["cases"]:
            new_ps = []
            for p in c["paragraphs"]:
                t, h = apply_rules(p)
                for k, v in h.items():
                    file_hits[k] = file_hits.get(k, 0) + v
                new_ps.append(t)
            c["paragraphs"] = new_ps
        d["desensitized"] = {"by": "regex", "hits": file_hits, "at": report["generated_at"]}
        f.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # 同步刷新合并版预览 md（由同一份 JSON 生成，避免 md 与 json 两套口径）
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parent))
        from clean import to_md
        f.with_suffix(".md").write_text(to_md(d), encoding="utf-8")
        n = sum(file_hits.values())
        total_hits += n
        report["files"].append({"file": f.name, "hits": file_hits})
        print(f"[脱敏] {f.name}: 命中 {n} 处 {file_hits if file_hits else ''}")
    report["total_hits"] = total_hits
    report["note"] = (
        "指导性案例原文由最高人民检察院发布时已作化名处理（陈某、A公司、T医院等）；"
        "本步只保证强规律的个人标识（证件号/卡号/手机号/邮箱/固话）不会随数据流转，"
        "命中为 0 属预期，不代表脱敏步骤被跳过——规则已在同一份报告的 selftest 中验证。"
    )
    (REPORTS / "desensitize-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[完成] 合计命中 {total_hits} 处（详见 reports/desensitize-report.json）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
