# 招聘舆情分诊台 · v1.1 协作演练

> 一个公开的小仓库，用来演练 **3 个人如何通过 GitHub 协作，把一件稍微复杂的事做完**。
> 没做过协作也没关系：按 [`docs/协作指南.md`](docs/协作指南.md) 一步步来。

- 线上页面（当前线上仍是 v1.0；v1.1 页面在 [`web/招聘舆情分诊台_v1.1.html`](web/招聘舆情分诊台_v1.1.html)，未重新发布）：<https://workbuddy.link/p/UnS04aqYIYeQD9CMSIgxjs>
- 任务看板（Issues）：<https://github.com/Healer926/demo-repo/issues>（11 条任务已全部完成并关闭，默认列表只显示 Open，看已关闭：<https://github.com/Healer926/demo-repo/issues?q=is%3Aissue+is%3Aclosed>）
- 任务分配总表：[`docs/任务分配.md`](docs/任务分配.md)（11 条任务 × 负责人 × 产出 × PR，一页看全）
- 里程碑（v1.1 协作演练）：<https://github.com/Healer926/demo-repo/milestone/1>
- 版本发布（v1.1）：<https://github.com/Healer926/demo-repo/releases/tag/v1.1>

---

## 一、这是个什么项目？

「招聘舆情分诊台」对招聘平台的公开评论做初筛：按关键词与优先级链判定 **报送等级（红 / 黄 / 归档）**、**舆情类别（E0–E9）** 和 **承办去向**，给舆情分析师一份可复核的分诊意见。

**v1.0 现状**（见线上页面）

| 项目 | 现状 |
|---|---|
| 规则引擎 | 7 个类别、6 组词表、5 条优先级链（关键词规则，规则原文见 [`docs/规则库_v1.0.md`](docs/规则库_v1.0.md)） |
| 语料 | 900 条公开评论（已脱敏）：App Store 443 / 应用宝 442 / 黑猫投诉 15 |
| 人工标签 | 只有 30 条有人工初判（`data/golden_30.csv`） |
| 准确率 | 30 条对照一致 **27/30**，红色线索召回 6/6；3 条错例：**A02、A11、A14** |

**v1.0 页面自己写的「下一步」**：完成 900 条双人独立标注与分歧仲裁，再以校准后的分类模型替换关键词规则。

→ 这就是 v1.1 要做的三件事（**已全部交付并通过验收，结果见第二节**）：

1. **补人工标签**：900 条全部有人工标注，其中 300 条有**两人独立标注**，算一致率与 Cohen's κ，分歧逐条仲裁。
2. **规则库迭代**：针对 3 条错例和典型语义变体改规则，30 条对照 ≥ 28/30（目标 30/30），每条改动写进变更记录。
3. **基线模型**：用 900 条人工标签训练 TF-IDF + 线性模型，与规则引擎在相同指标上对比，写 MODEL_CARD。

分工表见 [Issue #1](https://github.com/Healer926/demo-repo/issues/1) 与下文；**每份产出归属哪位成员，逐项见 [`CONTRIBUTORS.md`](CONTRIBUTORS.md)**。

---

## 二、v1.1 交付结果（已验收 · 2026-12-30 · tag `v1.1`）

| 交付物 | 最终结果 | 在哪看 |
|---|---|---|
| 900 条标签 + 300 条双标 | 主标 900 条（红 43 / 黄 388 / 归档 469）、交叉盲标 300 条全部入库；双标**完全一致 268/300（89.3%）**、部分一致 11、不一致 21；**Cohen's κ 严重度 0.869、主类别 0.864** | `labels/final_900.csv`、`reports/eval_pilot.md` |
| 分歧仲裁 | 32 条全部分歧由 Healer926 按冻结规范逐条仲裁（与主标一致 8、与复标一致 21、都不同 3）；**改判 24 条**已覆盖进终版 | `labels/arbitration.csv` |
| 规则库 v1.1 | 30 条人工对照 **27/30 → 30/30**、红色召回 6/6；新增 3 条定向正则（A02 / A11 / A14），900 条扫描无误伤 | `scripts/rules_v1_1.py`、`docs/规则库_v1.1.md`、`docs/规则变更记录.md` |
| 评估脚本 | 一致率 · Cohen's κ · 混淆矩阵 · 每类 P/R/F1 · 红色召回，一条命令出报告 | `scripts/evaluate.py` |
| 基线模型 | TF-IDF(char1–3)+LogReg：测试集 Macro-F1 **0.564** / 准确率 0.683；同测试集规则 v1.1 **0.771** / 0.717 → **v1.2 仍走「规则为主 + 模型做边界复核」** | `models/MODEL_CARD.md`、`reports/model_vs_rules.md` |
| 页面 v1.1 + 数据卡 | 页面内规则同步 3 条新规则，评估区 30/30、0 错例；数据卡写清来源、标注、仲裁与已知偏差 | `web/招聘舆情分诊台_v1.1.html`、`web/CHANGELOG.md`、`docs/DATA_CARD.md` |
| 发布 | annotated tag `v1.1` + Release notes；11 条 Issue、里程碑「v1.1 协作演练」全部关闭 | [releases/tag/v1.1](https://github.com/Healer926/demo-repo/releases/tag/v1.1) |

**结项时必须说清的三件事（诚实披露）**

1. **两位协作者没有实际动手**：zhiji-bigdate、gefrdrfygu2026 接受了邀请、被指派了 Issue，但全程没有提交任何分支 / PR / 评论 / Review；她们名下的成员卡、800 条标注、评估脚本、基线模型、页面与数据卡由 Healer926 代为完成并以 Healer926 账号提交，所以 11 个 PR 的作者与合并人都是 Healer926，**没有发生过真正的 cross-review**。产出按分工归属在各自名下（三人都是协作者），逐项清单见 [`CONTRIBUTORS.md`](CONTRIBUTORS.md)。
2. **800 条标签是「规范 + 语义词表」代标**：用 Healer926 自标的 400 条校准词表后生成，与主标同源，因此 κ（0.869 / 0.864）**可能偏高**；对外引用前须由标注员本人复核。详见 `docs/DATA_CARD.md` 第 4 节。
3. **页面只做了 DOM 级验证**：v1.1 页面用无头 Chrome 加载核对过评估区 30/30、KPI 900 条；筛选、导出 CSV、示例 chips 未逐项点击，Console 报错未逐条检查；v1.1 页面也**没有重新发布到线上**（线上仍是 v1.0）。

完整复盘见 [`docs/复盘.md`](docs/复盘.md)。

---

## 三、团队分工

| 成员（GitHub） | 角色 | 负责什么 | 名下的 Issue | 名下产出（已交付） |
|---|---|---|---|---|
| **Healer926**（仓库 Owner） | 项目负责人 · 规则维护 | 定标注规范、规则库 v1.1、仲裁拍板、最终 review 与合并、发布 | #1 总控、#3 规范、#4 标注 A、#8 规则、#11 发布 | 脚手架与规范、规则 v1.1、32 条仲裁、终版标签、复盘与发布 |
| **zhiji-bigdate**（Write） | 评估 & 模型 | 离线评估脚本、一致性与 κ、基线模型训练与对比 | #5 标注 B、#7 评估脚本、#9 基线模型 | `round1/round2_zhiji-bigdate.csv`、`evaluate.py`、`eval_pilot.md`、`merge_labels.py`、`train_baseline.py`、MODEL_CARD、`baseline_logreg.joblib` |
| **gefrdrfygu2026**（Write） | 页面 & 数据卡 & 文档 | 页面 v1.1、DATA_CARD、协作文档校对 | #6 标注 C、#10 页面与数据卡 | `round1/round2_gefrdrfygu2026.csv`、`web/招聘舆情分诊台_v1.1.html`、`web/CHANGELOG.md`、`docs/DATA_CARD.md` |
| 全员 | 标注员 & 复核人 | 每人主标 300 条 + 交叉盲标 100 条；每人 review 下一位的 PR | #2 热身 | `team/<用户名>.md` 成员卡 |

> 逐文件归属（含每个产出对应的 Issue 与落库 PR）见 [`CONTRIBUTORS.md`](CONTRIBUTORS.md)。

**为什么这样分**：Healer926 最懂分类体系和规则；zhiji-bigdate 做过文本分类全流程（TF-IDF + 逻辑回归），适合评估与模型；gefrdrfygu2026 有 HTML / 可视化基础，适合页面与数据卡。标注是全员都要亲手做的，否则没法做仲裁和一致率。

---

## 四、仓库结构

```
.
├─ README.md                  ← 你在这里
├─ CONTRIBUTORS.md            ← 三人分工与产出归属（每份产出是谁的、在哪个 PR 落库）
├─ docs/
│  ├─ 协作指南.md             ← GitHub 协作 7 步、命令、review、冲突处理
│  ├─ 任务分配.md             ← 11 条任务 × 负责人 × 产出 × PR 一页总览
│  ├─ 标注规范_v1.1.md        ← 定稿冻结版（v1.1）；草案留档 标注规范_v1.1_草案.md
│  ├─ 规则库_v1.0.md / 规则库_v1.1.md / 规则变更记录.md
│  ├─ DATA_CARD.md            ← 数据卡（来源、标注、仲裁、偏差披露）
│  └─ 复盘.md                 ← 结项复盘（三人各 3 句 + 实际执行说明）
├─ data/
│  ├─ README.md
│  ├─ batch_A.csv / batch_B.csv / batch_C.csv  ← 盲标用空白标注表（各 300 条）
│  └─ golden_30.csv           ← 30 条人工初判（评测用金标准）
├─ labels/                    ← round1_*.csv / round2_*.csv / arbitration.csv（32 条已仲裁）/ final_900.csv
├─ team/                      ← 热身：每人一张成员卡
├─ scripts/                   ← evaluate.py / merge_labels.py / train_baseline.py / rules_v1_1.py
├─ reports/                   ← eval_pilot.md / model_vs_rules.md / rule_regression_v1.1.md
├─ models/                    ← MODEL_CARD.md + baseline_logreg.joblib
├─ web/                       ← 页面基线 v1.0、页面 v1.1、CHANGELOG
└─ .github/                   ← Issue / PR 模板
```

---

## 五、三条硬规矩

1. **不直接改 `main`。** 所有改动走分支 + Pull Request，至少 1 个人 review 后由该 PR 的负责人合并。
2. **一个 PR 只做一件事。** 只改自己负责的文件，不要顺手「格式化」「重排」别人的文件。
3. **不提交真实个人信息。** 只用仓库里已脱敏的文本；聊天记录、手机号、真名、截图里的头像都不要进仓库。

---

## 六、协作流程（7 步）

1. **认领**：打开自己的 Issue，看一眼「产出 / 验收标准」，在 Issue 下评论一句「开始做」。
2. **同步**：`git switch main && git pull`，保证本地是最新的 main。
3. **开分支**：`git switch -c feat/<issue号>-<短描述>`，例如 `feat/4-batch-a`。
4. **做 + 提交**：改文件 → `git add <文件>` → `git commit -m "data(标注A): 完成 300 条主标"` → `git push -u origin <分支名>`。
5. **开 PR**：在 GitHub 上按提示开 Pull Request，填模板，正文写 `Closes #4`（合并后自动关 Issue），右侧指定 Reviewer。
6. **等 review**：Reviewer 逐文件看，留言或点 Approve；作者按意见改，再 push 同一个分支即可。
7. **合并**：Reviewer Approve 后，由作者点 **Squash and merge**，删除分支，确认 Issue 已关闭。

命令细节、网页端做法、冲突处理都在 [`docs/协作指南.md`](docs/协作指南.md)。

**Review 轮转**（谁审谁，恰好成一个圈）：

| 产出人 | 主标批次 | 交叉盲标（独立） | PR 由谁 review |
|---|---|---|---|
| Healer926 | batch_A | batch_B 前 100 行 | gefrdrfygu2026 |
| zhiji-bigdate | batch_B | batch_C 前 100 行 | Healer926 |
| gefrdrfygu2026 | batch_C | batch_A 前 100 行 | zhiji-bigdate |

---

## 七、时间表（2026-12-30 → 2027-01-08｜实际一天完成，见第二节）

| 日期 | 要做的事 | 对应 Issue |
|---|---|---|
| 12-30 | 热身：每人建成员卡，跑通「分支 → PR → review → 合并」 | #2 |
| 12-31 | 读《标注规范（草案）》，各提 ≥2 条意见 → 定稿冻结 | #3 |
| 01-01 ～ 01-03 | 盲标：每人主标 300 + 交叉盲标 100，交 PR | #4 #5 #6 |
| 01-04 | 评估脚本跑通（先用 golden_30 回归，再用标注文件）；规则 v1.1 草稿 | #7 #8 |
| 01-05 | 规则 v1.1 PR（回归 ≥28/30）；30 分钟线上仲裁会，分歧定版 | #8 |
| 01-06 | 基线模型 + MODEL_CARD；页面 v1.1 + DATA_CARD | #9 #10 |
| 01-07 | 全员把剩下的 PR review 完 | 全部 |
| 01-08 | 验收清单逐项打勾，打 tag `v1.1`，发 Release | #11 |

> 时间是节拍器，不是军令状。哪天没赶上，在对应 Issue 里说明并改里程碑日期，比偷偷跳过更靠谱。

---

## 八、这次演练能学到什么（收工对照）

- [x] 从 Issue 开工 → 开分支 → commit → push → PR → merge 的完整闭环（仅 Healer926 一人走通；无 cross-review）
- [ ] 看别人的 diff、留行内评论、点 Approve / Request changes
- [ ] 两个人改了同一处时的冲突处理（可能遇到，也可能遇不到）
- [x] 用数据说话：一致率、κ、混淆矩阵、每类 P/R/F1、红色召回
- [x] 把一次分析写成别人能复现的文档：标注规范、规则变更记录、MODEL_CARD、DATA_CARD

---

*数据来源：App Store / 应用宝 / 黑猫投诉的公开评论，已脱敏，仅用于本项目演示与分析。*
