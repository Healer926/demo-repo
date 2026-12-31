# review/zhiji-bigdate/repro/ — #7 独立复现（在 `final_900.csv` 上重跑评估）

> 关联：Issue #7（离线评估脚本）｜ 产出：`reports/eval_final900_independent_zhiji-bigdate.md`
> 只新增 `review/zhiji-bigdate/repro/` 与本目录未涉及的 1 个报告文件，不改动 main 上任何现有文件。

## 这是什么

用**独立编写的一份评估代码**，在终版人工标签 `labels/final_900.csv`（900 条，含仲裁覆盖）上，
把 `scripts/evaluate.py` 的指标重算一遍，并和 main 已发布的数字逐项对照——验证「数字可复现、移植无偏」。

| 文件 | 作用 |
|---|---|
| `evaluate_independent.py` | 本地 evaluate.py 的副本（规则 v1.0 由 `web/招聘舆情分诊台_v1.0.html` 的 JS 移植；含指标 / 一致性 / golden / report 三子命令）；仅改了 ROOT 路径层级与默认输出路径，避免覆盖 `reports/eval_pilot.md` 与 `labels/arbitration.csv` |
| `repro_final900.py` | 复现驱动：读 `labels/final_900.csv` 重算 v1.0/v1.1 指标、独立重算 300 条双标一致性、重跑 golden_30、与 main 已发布数字对照、做 v1.0 双实现对齐、做「参考标签用 round1 vs final_900」的敏感性 |
| `README.md` | 本文件 |

## 怎么跑

```bash
# 仓库根目录
python review/zhiji-bigdate/repro/repro_final900.py
```

- 依赖：仅 Python 3 标准库（`csv / json / importlib / pathlib / collections / argparse`）。
- 输入：`labels/final_900.csv`、`labels/round1_*.csv`、`labels/round2_*.csv`、`data/golden_30.csv`、`scripts/rules_v1_1.py`。
- 输出：`reports/eval_final900_independent_zhiji-bigdate.md`（默认，`--out` 可改）。

## 结果摘要（本次实跑）

- 规则 v1.1 × `final_900.csv`：联合命中 **638/900（70.9%）**、主类别 Macro-F1 **0.714**、加权 F1 **0.698**、
  红色召回 **26/43**、严重度 Acc **0.789** / Macro-F1 **0.743** / Weighted-F1 **0.780**。
- 规则 v1.0 × `final_900.csv`：联合命中 **635/900（70.6%）**、主类别 Macro-F1 **0.711**、红色召回 **26/43**。
- 双标一致性（300 条，独立重算）：完全一致 268 / 部分一致 11 / 不一致 21（89.3%），
  κ(严重度) **0.869**、κ(主类别) **0.864**。
- golden_30：v1.0 **27/30**（错例 A02/A11/A14，红召回 6/6），v1.1 **30/30**（红召回 6/6）。
- 与 main 已发布数字逐项对照：**16/16 项一致**。
- 双实现对齐：独立移植的 v1.0 与 `scripts/rules_v1_1.py` 的 `version="1.0"` 在 900 条上 **0 分歧**。
- 敏感性：参考标签换回 `round1_*.csv` 主标（未经仲裁覆盖）时，红色条数 44（终版 43），
  v1.1 联合命中 641/900；引用数字时应注明以 `final_900.csv` 为准。

## 边界（请 reviewer 注意）

1. v1.1 的三条修复（A02/A11/A14）只有 `scripts/rules_v1_1.py` 一份实现，本复现**直接调用它作为被测对象**；
   「独立」体现在评估器（指标 / 一致性重算 / v1.0 引擎移植），**不是**第二套 v1.1。
2. 两套规则实现同源于规则库文档与网页 JS，能验证「移植无误」，但不能验证「规则设计好坏」——后者看第 3 节的
   F1 / 红色召回与 `reports/model_vs_rules.md`。若需 v1.1 的第二套实现，可作为 v1.2 的后续项。
3. 原 `scripts/evaluate.py` 与本复现的差别是口径更严格（参考标签改用 `final_900.csv`、指标另写一遍），
   不是否定原实现；主报告 `reports/eval_pilot.md` 仍保留不动。
