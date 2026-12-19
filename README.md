# 最高检指导性案例 · 最小法律数据闭环

> 四明山法师 AI 夜校（第四期）第六节结课作业 · **Steve L.**
> 数据源：[最高人民检察院 · 指导性案例](https://www.spp.gov.cn/spp/jczdal/index.shtml)（官方公开栏目）

把 **10 件最高检指导性案例**（第六十二、六十三批，检例第 252–261 号，约 3.37 万汉字）按第六课
「**识别 → 采集 → 加工 → 治理 → 应用 → 发布**」走成一条**可重复跑的增量管线**：
网页原样落盘 → 规则清洗成 Markdown → 本机正则脱敏 → 加 YAML 元信息头 → Git 留痕、公开可查。

| 六步 | 本仓库对应物 | 落点 |
| --- | --- | --- |
| 识别 | 只选**一个权威源、两个最新批次**：发布机关是最高检、能回到原文、现行有效可核、类案检索跨项目复用 | 本 README §「为什么是这批数据」 |
| 采集 | `scripts/collect.py`：列表页 → 批次页，增量（`manifest.json` 记 sha256），低频 2 秒间隔 | `data/raw/batch62.html` `batch63.html` |
| 加工 | `scripts/clean.py`：只取 `#fontzoom` 正文，剥离导航/分享/字号控件；空白归一、空段剔除；**不改一个字** | `data/clean/batchNN.json` `batchNN.md` |
| 治理 | ① `scripts/desensitize.py` 五条本机正则（证件号/卡号/手机号/固话/邮箱）+ 自测 ② YAML 元信息头 ③ Git 变更账本 ④ 只放公开文本、不放任何客户/项目材料 | `reports/desensitize-report.json` `data/cases/*.md` |
| 应用 | `data/index.csv` 可直接被脚本/Agent 读取检索；每案一篇 Markdown，可做关键词检索、类案对照、摘要抽取 | `data/index.csv` |
| 发布 | 本仓库（公开）+ 本 README；下一批新案例出现时重跑一条命令即可增量 | GitHub |

---

## 为什么是这批数据（四维筛子）

| 维度 | 判断 |
| --- | --- |
| 权威性 | 最高人民检察院官网「指导性案例」栏目，发布机关即原文出处；不是二手转载 |
| 时效性 | 取栏目中**最新两批**（第六十三批 2026-07-15 印发、第六十二批 2026-02-26 印发）；`status` 字段注明核对日期与依据 |
| 可引用性 | 每篇带官方页面 URL；正文逐段原样，不改写、不摘要，可逐字回原文核对 |
| 可复用性 | 指导性案例是「**应当参照**」的类案检索核心素材，跨案件、跨年度反复用，不是一次性资料 |

> 合规：只取公开栏目中列表页给出的链接，**只抓 2 批共 10 篇**，请求间隔 2 秒，UA 标明用途与仓库地址；
> 不做全站爬取、不绕过任何访问控制。后续增量也请保持同样频率（低频、少量、自用）。

---

## 目录结构

```
spp-guiding-cases/
├── scripts/
│   ├── collect.py      # 1 采集：列表 → 批次页 → data/raw/（增量）
│   ├── clean.py        # 2 清洗：HTML → 结构化 JSON + 合并版 md
│   ├── desensitize.py  # 3 脱敏：五条本机正则；--selftest 自测
│   ├── enrich.py       # 4 元信息头（YAML）+ data/index.csv
│   └── run.sh          # 一条命令跑完 1→4
├── data/
│   ├── raw/            # 原始 HTML（不动）+ manifest.json（批号/URL/sha256/抓取时间）
│   ├── clean/          # batchNN.json（结构） + batchNN.md（无元信息的合并预览）
│   ├── cases/          # 每案一篇：YAML front matter + 正文（最终交付物）
│   └── index.csv       # 十例目录：案号/标题/批次/主题/文号日期/发布日期/状态/文件/来源
├── reports/
│   ├── cleaning-report.json
│   └── desensitize-report.json
├── requirements.txt
├── LICENSE
└── README.md
```

## 快速开始

```bash
pip install -r requirements.txt
sh scripts/run.sh            # 增量采集 → 清洗 → 脱敏 → 元信息
python3 scripts/desensitize.py --selftest   # 证明脱敏规则会命中（构造样例）
```

单独跑某一步：

```bash
python3 scripts/collect.py --dry-run      # 只看列表里还有哪些新批次
python3 scripts/collect.py --max-new 1    # 只补下一批（建议一次 ≤2 批）
```

## 元信息头（每个 `data/cases/检例第NNN号.md` 的 YAML）

| 字段 | 含义 | 例 |
| --- | --- | --- |
| `title` / `case_no` | 案例名 / 文号 | 陈某抢劫再审抗诉案 / 检例第257号 |
| `batch` / `batch_no` / `theme` | 批次与主题 | 第六十三批指导性案例 / 63 / 刑事抗诉 |
| `issuer` / `level` | 发布机关 / 效力层级 | 最高人民检察院 / 最高人民检察院指导性案例（参照适用） |
| `doc_date` / `published` | 通知落款日 / 官网发布日 | 2026-07-15 / 2026-08-05 |
| `status` / `status_basis` | 现行状态 + 判断依据 | 现行有效 / 采集日栏目仍在列、未见废止替代公告 |
| `source` / `source_site` | 原文链接 / 站点 | `https://www.spp.gov.cn/...` / 高检网 |
| `collected_at` / `version` / `desensitized` | 采集日 / 清洗版本 / 是否已脱敏 | 2026-12-19 / clean-v1 / true |

## 三个容易被问到的点

**1）脱敏命中是 0，是不是没做？**
不是。最高检发布时已对当事人作化名处理（陈某、A 公司、T 医院等），正文中不含强规律的个人标识。
`desensitize.py` 是**管线里的固定关卡**：规则对构造样例（手机号/身份证/银行卡/固话/邮箱各 1）全部命中，
见 `reports/desensitize-report.json` 的 selftest 输出；一旦未来批次或自采材料里出现这类字段会被就地替换。

**2）为什么清洗不用大模型？**
第六课的第 19 页把清洗分三级：固定模式给 sed → 跨行逻辑给 Python → 语义去噪才给大模型。
本任务全是**固定模式 + 跨行结构**（取正文节点、切案例、空白归一），用 Python 足够，且**可复现、零 token、可审计**。
大模型只用来做「写脚本」这一步，没有进入数据处理链路。

**3）大模型直接读这些 md 还会出错吗？**
仍可能。元信息头只降低读错属性（文号、时效、层级）的概率，不替代核对——
涉及引用时以官方页面原文为准；本仓库只是**把原文整理成 Agent 好读的形状**，不生产法律判断。

## 许可与边界

- 代码：MIT（见 `LICENSE`）。
- 数据：文本着作权归原发布机关（最高人民检察院），本仓库仅作学习研究用途的公开文本整理与格式转换，**以官网原文为准**。
- 本仓库不构成法律意见；指导性案例的参照适用需结合现行法与个案判断。
