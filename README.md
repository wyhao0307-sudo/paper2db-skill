# paper2db-skill

**面向全学科科研工作者的低 Token 文献建库工作流** —— 零额外 API 费用，把几百篇科研论文压缩、抽取并校验为**可原文溯源**、可直接用于机器学习（ML）与 Meta 分析的结构化数据库（SQLite + FTS5 + CSV + JSONL）。

原生遵循开放 Agent Skills 标准，一行命令即可部署至 **Antigravity、Cursor、Claude Code、Codex、WorkBuddy** 五大主流 AI IDE。

---

## 为什么做这个工具？（痛点对比）

很多科研人用 AI 建文献库时，会把大量额度烧在“写一次性爬虫/清洗脚本”、“硬塞完整论文全文（含引言与参考文献）”、以及“每篇论文单开重型 Agent 重复注入工具定义”上。

基于一份真实 **273 篇文献建库对话日志（12 轮、482,102 字符上下文、195 次主对话工具调用、近 300 次子 Agent 调用）** 的复盘，我们把流水线重构为 **确定性本地 CLI + 跨学科 Domain Pack + 批打包抽取**：

| 环节 | 传统 AI 对话建库 | `paper2db-skill` 架构 |
| :--- | :--- | :--- |
| **检索 / 解析 / 校验代码** | 对话中现写现改（数十次 `edit_file` 滚雪球） | **0 LLM Token**：全部固化为标准 Python CLI |
| **无关文献过滤** | 跑完 LLM 抽取才发现 16 篇 `off-topic` | **Stage 1.5 正则预筛**：0 Token 提前剔除 |
| **论文表格与正文输入** | 全文转 Markdown（单篇高达 70 KB+） | **Stage 2.5 降维**：XML 表格直出紧凑 TSV + Methods 前置 + 裁剪冗余段落（实测正文压缩 **~60%**，相对原始 XML 体积压降 **~89%**） |
| **LLM 批抽取开销** | 1 篇启动 1 个带全套工具的重型子 Agent | **Stage 3.0 批打包**：4–6 篇合并 1 个无工具纯 JSON 任务包，消除 ~80% 固定系统提示词开销，支持断点续传与 429 熔断 |
| **数据可信度** | 依赖模型自觉，易出现幻觉数字 | **Stage 4 双重原文回溯**：强制 `evidence_quote` 原文子串/高相似度匹配 + 所有数值在**未裁剪原始全文**中逐字比对，拦截“润色改写”与幻觉 |

---

## 跨学科架构：Core Engine + Domain Pack

```text
[层 0] SKILL.md（跨 IDE 调度协议：仅做边界对齐 + 命令行触发 + 审计抽检）
   │
   ▼
[层 1] 零第三方依赖 Python CLI（Python 3.9+ 标准库即可跑通 XML/API 全流程）
   ├─ init      -> 载入学科配置 domain.json，初始化 SQLite + FTS5
   ├─ search    -> OpenAlex / Crossref / Europe PMC 批量检索与 DOI 去重
   ├─ prefilter -> Stage 1.5 零 Token 正则包含/排除预筛 + 优先级打分
   ├─ fetch     -> Europe PMC JATS XML / Elsevier TDM API 合法全文拉取
   ├─ squeeze   -> Stage 2.5 原生表格直出 TSV + Methods 前置 + 冗余裁剪
   ├─ pack      -> Stage 3.0 多篇合并打包为 Batch Packet（自带断点续传）
   └─ ingest/audit -> Stage 4 枚举/物理边界校验 + 原文数字 Grounding + 导出 CSV
   │
   ▼
[层 2] 学科插件库 domain_packs/（换学科 = 换一份 domain.json）
   ├─ 01_materials_catalysis  -> 材料与催化实验库（制备、BET、反应条件、动力学、MW 富化）
   ├─ 02_clinical_meta        -> 医学/生信/临床 Meta 库（RCT/队列、样本量、OR/HR/RR、CI、p 值）
   ├─ 03_social_empirical     -> 经管/社科实证文献库（DID/IV/FE、样本期、系数、显著性）
   └─ _template               -> 空白通用模板（任何学科 3 轮问答即可定制）
```

---

## 一行命令安装到你的 AI IDE

无需配置复杂环境变量（支持 Windows / macOS / Linux，安装到当前项目目录，不占系统盘）：

```bash
git clone https://github.com/wyhao0307-sudo/paper2db-skill.git
cd paper2db-skill

# 一键安装到所有主流 IDE 的当前工作区（Antigravity / Cursor / Claude Code / Codex / WorkBuddy）
node install.mjs --platform all --scope workspace --target /你的科研项目目录

# 或仅安装到指定工具（支持逗号分隔）
node install.mjs --platform cursor,workbuddy --scope workspace --target /你的科研项目目录
```

安装路径映射规则：
- **Antigravity / Codex**：`<target>/.agents/skills/paper2db/`（全局模式：`~/.gemini/config/skills/`、`~/.codex/skills/`）
- **Cursor**：`<target>/.cursor/skills/paper2db/`
- **Claude Code**：`<target>/.claude/skills/paper2db/`
- **WorkBuddy**：`<target>/.workbuddy/skills/paper2db/`

---

## 3 分钟实操 Quickstart（零依赖直跑）

以“材料与环境催化（`01_materials_catalysis`）”为例（切换医学 Meta 只需把 `--pack` 改为 `02_clinical_meta`）：

```bash
# 1. 初始化工作区与 SQLite 库
python skills/paper2db/scripts/paper2db.py init --workspace ./my_db --pack 01_materials_catalysis

# 2. 检索开放获取文献（无需任何 API Key）
python skills/paper2db/scripts/paper2db.py search --workspace ./my_db --query "biochar persulfate bisphenol" --sources europepmc --limit 8 --oa-only

# 3. 零 Token 预筛 + 拉取全文 XML + 表格 TSV 压缩 + 批打包
python skills/paper2db/scripts/paper2db.py prefilter --workspace ./my_db
python skills/paper2db/scripts/paper2db.py fetch --workspace ./my_db --limit 5
python skills/paper2db/scripts/paper2db.py squeeze --workspace ./my_db
python skills/paper2db/scripts/paper2db.py pack --workspace ./my_db --batch-size 5
```

此时会在 `./my_db/corpus/packets/` 下生成极度精简的 `batch_001.md`：
- 在 **Antigravity** 中使用 `skills/paper2db/adapters/antigravity_workflow.py`（批打包并发 + HTTP 429 自动熔断）。
- 在 **Cursor / Claude Code / Codex / WorkBuddy** 中按 `skills/paper2db/adapters/generic_batch_prompt.md` 将 `batch_XXX.md` 输出保存为 `corpus/extractions/batch_XXX.json`。

最后执行确定性入库、原文数值溯源审计与导出：

```bash
python skills/paper2db/scripts/paper2db.py ingest --workspace ./my_db
python skills/paper2db/scripts/paper2db.py audit --workspace ./my_db
```

导出产物位于 `./my_db/exports/`：
- `<domain_id>_dataset.csv`（UTF-8 BOM，Excel 直接打开不乱码）
- `<domain_id>_dataset.jsonl`
- `audit_report.json`（含外键检查、数值 Grounding 通过率、压缩率与抽检样本）

仓库已内置两套**真实开放获取论文实跑样例**（均达到 **100% 原文数值回溯**）：
- 材料催化样例：[examples/catalysis_demo/](examples/catalysis_demo/)（`59.86%` 正文压缩率，5 条催化/吸附对照行）
- 临床 Meta 样例：[examples/clinical_demo/](examples/clinical_demo/)（`71.54%` 正文压缩率，ACTIV-6 RCT 3 条临床终点行）

---

## 常见边界与避坑说明

1. **订阅额度物理上限**：零额外 API 费用意味着仍受限于各平台对话/并发窗口。本框架通过 **0-Token 预筛 + TSV 表格压缩 + 多篇批打包 + 自动断点续传** 把单次窗口可处理篇数最大化；如触发限流，已落盘的 `corpus/extractions/*.json` 会自动跳过，绝不重复消耗。
2. **付费期刊全文权限**：OpenAlex / Crossref / Europe PMC 无需任何密钥即可合规抓取元数据与 OA 全文 XML；如需拉取 Elsevier（ScienceDirect）非 OA 期刊全文，请在项目目录放置 `.env`（配置 `ELSEVIER_API_KEY` 与校园网 IP / `ELSEVIER_INST_TOKEN`），`fetch` 会自动启用 `no_proxy` 直连校园网通道，切勿对出版商网页做无节制爬虫。

---

## License

[MIT](./LICENSE)
