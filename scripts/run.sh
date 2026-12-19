#!/bin/sh
# 一条命令跑完四步：采集 → 清洗 → 脱敏 → 元信息
# 用法：  sh scripts/run.sh
set -e
cd "$(dirname "$0")/.."

echo "== 1/4 采集（增量） =="
python3 scripts/collect.py

echo "== 2/4 清洗 =="
python3 scripts/clean.py

echo "== 3/4 脱敏（本机正则） =="
python3 scripts/desensitize.py
python3 scripts/desensitize.py --selftest

echo "== 4/4 元信息头 + 索引 =="
python3 scripts/enrich.py

echo "== 完成 =="
echo "案例目录: data/cases/"
echo "索引:     data/index.csv"
echo "报告:     reports/"
