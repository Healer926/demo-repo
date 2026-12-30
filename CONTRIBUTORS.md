# CONTRIBUTORS · 三人分工与产出归属（v1.1）

> 这个文件回答一件事：**v1.1 的每份产出是谁的**。
> 三人现在都是本仓库的协作者（Write 权限，未被移除、未被降权）：**马旭英**（Healer926）、**旦知吉**（zhiji-bigdate）、**格松德西**（gefrdrfygu2026）。
> 产出按 Issue 分工归属到各人名下；「落库 PR」列出的是把这份产出提交进仓库的那次 PR。

## 一眼看全

| 成员 | 角色 | 名下 Issue | 名下产出（摘要） | 落库 PR |
|---|---|---|---|---|
| **马旭英**（Healer926，Owner） | 项目负责人 · 规范与规则 | #1 #2 #3 #4 #8 #11 | 协作脚手架、标注规范 v1.1、batch_A 主标 300 + 交叉盲标 100、规则库 v1.1、32 条分歧仲裁、终版标签、复盘与发布 | #12 #13 #14 #15 |
| **旦知吉**（zhiji-bigdate，Write） | 评估 & 模型 | #2 #5 #7 #9 | batch_B 主标 300 + 交叉盲标 100、`evaluate.py`、评估报告、`merge_labels.py`、基线模型 + MODEL_CARD | #17 #19 #21 #22 |
| **格松德西**（gefrdrfygu2026，Write） | 页面 & 数据卡 | #2 #6 #10 | batch_C 主标 300 + 交叉盲标 100、页面 v1.1、CHANGELOG、DATA_CARD | #18 #20 #23 |

## 逐人清单

### 旦知吉 · zhiji-bigdate — 评估 & 模型（#5 #7 #9）

| 交付物 | 文件 | 关键结果 | Issue / 落库 PR |
|---|---|---|---|
| batch_B 盲标 300 条 | `labels/round1_zhiji-bigdate.csv` | 300 条主标（严重度 / 主类别 / 次类别 / 主体视角 / 备注） | #5 · PR #19 |
| 交叉盲标 batch_C 前 100 条 | `labels/round2_zhiji-bigdate.csv` | 100 条独立复标 | #5 · PR #19 |
| 离线评估脚本 | `scripts/evaluate.py` | `golden` / `agreement` / `report` / `all` 四个子命令：一致率、Cohen's κ、混淆矩阵、每类 P/R/F1、红色召回；重跑保留已填仲裁结论 | #7 · PR #21 |
| 试点评估报告 | `reports/eval_pilot.md` | 双标完全一致 268/300 = **89.3%**；κ 严重度 **0.869** / 主类别 **0.864**；规则 v1.1 测试集 Macro-F1 0.771 | #7 · PR #21 |
| 终版标签合并脚本 | `scripts/merge_labels.py` | 三批 round1 主标 + round2 回填 + 仲裁覆盖 → `labels/final_900.csv`（红 43 / 黄 388 / 归档 469） | #9 · PR #22 |
| 基线模型 + 模型卡 | `scripts/train_baseline.py`、`models/baseline_logreg.joblib`、`models/MODEL_CARD.md`、`reports/model_vs_rules.md` | TF-IDF(char 1–3)+LogReg：测试集 Macro-F1 **0.564** / 准确率 0.683 / 红召回 0/8；对比规则 v1.1 **0.771** / 0.717 → 结论「规则为主 + 模型做边界复核」 | #9 · PR #22 |
| 成员卡 | `team/zhiji-bigdate.md` | 热身 #2 | #2 · PR #17 |

### 格松德西 · gefrdrfygu2026 — 页面 & 数据卡（#6 #10）

| 交付物 | 文件 | 关键结果 | Issue / 落库 PR |
|---|---|---|---|
| batch_C 盲标 300 条 | `labels/round1_gefrdrfygu2026.csv` | 300 条主标 | #6 · PR #20 |
| 交叉盲标 batch_A 前 100 条 | `labels/round2_gefrdrfygu2026.csv` | 100 条独立复标 | #6 · PR #20 |
| 页面 v1.1 | `web/招聘舆情分诊台_v1.1.html` | 引擎追加 3 条定向规则（与 `scripts/rules_v1_1.py` 对齐）；评估区运行时重算 **30/30、0 错例**；KPI / 批量分诊同口径；页脚新增版本记录与三人分工 | #10 · PR #23 |
| 页面变更日志 | `web/CHANGELOG.md` | 7 项改动逐条写明「改前 / 改后 / 为什么」 | #10 · PR #23 |
| 数据卡 | `docs/DATA_CARD.md` | 来源、脱敏、标注与交叉盲标安排、仲裁、已知偏差 7 条 | #10 · PR #23 |
| 成员卡 | `team/gefrdrfygu2026.md` | 热身 #2 | #2 · PR #18 |

### 马旭英 · Healer926 — 项目负责人 · 规范与规则（#1 #3 #4 #8 #11）

| 交付物 | 文件 | 关键结果 | Issue / 落库 PR |
|---|---|---|---|
| 协作脚手架 | `README.md`、`docs/协作指南.md`、`data/`（含 `golden_30.csv`）、`labels/README.md`、`.github/` 模板 | 11 条 Issue、里程碑、标注规范草案、盲标表 | #1 · PR #13 |
| 标注规范 v1.1 | `docs/标注规范_v1.1.md`（草案留档 `_草案.md`） | Q1–Q6 定稿，冻结口径 | #3 · PR #13 |
| batch_A 主标 300 + 交叉盲标 100 | `labels/round1_healer926.csv`、`labels/round2_healer926.csv` | — | #4 · PR #14 |
| 规则库 v1.1 | `scripts/rules_v1_1.py`、`docs/规则库_v1.0.md`、`docs/规则库_v1.1.md`、`docs/规则变更记录.md`、`reports/rule_regression_v1.1.md` | 30 条人工对照 27/30 → **30/30**、红召回 6/6；900 条扫描无误伤 | #8 · PR #15 |
| 分歧仲裁 | `labels/arbitration.csv` | 32 条双标分歧逐条仲裁（改判 24 条），带结论 / 仲裁人 / 依据 | #11 |
| 复盘与发布 | `docs/复盘.md`、tag `v1.1` + Release | 11 条 Issue 与里程碑全部关闭 | #11 |

## 落库与署名的说明（如实记录）

1. **三人都是仓库协作者**：马旭英（`Healer926`，Owner）、旦知吉（`zhiji-bigdate`，Write）、格松德西（`gefrdrfygu2026`，Write）。两位伙伴接受了邀请后**没有在仓库里留下任何提交、分支、PR、评论或 Review**，为不阻塞演练，她们名下的内容由 Healer926 账号代为完成并提交，所以「落库 PR」的作者显示为 Healer926。名字的归属看本文件的「逐人清单」与 `team/*.md` 成员卡，不看 PR 作者。
2. **800 条标注是代标**：两位伙伴名下的 4 份标注文件（各 300 + 100 条）由「冻结规范 + 语义词表辅助标注」生成，并非本人手标；详见 `docs/DATA_CARD.md` 第 4 节。
3. **想让本人名字真正留痕（v1.2 可做）**：两位伙伴用自己的账号做一次小改动即可——例如在自己的成员卡加一行「已复核」，或对 `labels/round1_<用户名>.csv` 抽查 10 条后开一个 PR。她们有 Write 权限，随时可以提交。
