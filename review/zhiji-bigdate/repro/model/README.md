# review/zhiji-bigdate/repro/model/ — #9 独立复现（基线模型重训与指标重算）

> 关联：Issue #9（基线模型：TF-IDF + 线性分类器 vs 规则引擎）｜ 产出：`reports/model_independent_zhiji-bigdate.md`
> 只新增本目录（2 个文件）与 1 个报告文件，不改动 main 上任何现有文件。

## 这是什么

在 `labels/final_900.csv`（900 条终版人工标签）上，按 `scripts/train_baseline.py` 的配置与
同一个 8:2 分层划分（`random_state=42`）**从零重训** 4 个候选模型 + 1 个严重度模型，
用**自行实现的指标函数**（纯标准库）复算，逐项对照 `reports/model_vs_rules.md` 与
`models/MODEL_CARD.md` 里已发布的数字。

| 文件 | 作用 |
|---|---|
| `repro_model.py` | 重训 + 独立指标复算 + 工件一致性校验 + 多随机种子稳定性；自动生成报告 |
| `README.md` | 本文件 |

## 怎么跑

```bash
# 仓库根目录；需要 scikit-learn / numpy / joblib（见 requirements.txt）
python review/zhiji-bigdate/repro/model/repro_model.py
# 可选参数：--final --model --report --seeds 0,1,2,3,7,42,99,2024
```

- 输出：`reports/model_independent_zhiji-bigdate.md`（默认路径，`--report` 可改）。
- 不写任何现有文件；不重新训练/覆盖 `models/baseline_logreg.joblib`。

## 结果摘要（本次实跑）

- **逐项对照 52/52 项一致**：4 个候选模型 ×（Macro-F1 / Weighted-F1 / 准确率）= 12 项、
  规则 v1.0/v1.1 × 3 = 6 项、5 折 CV 均值 0.586 与标准差 0.077、严重度准确率 0.767 与红色召回 0/8、
  规则红色召回 5/8（v1.0、v1.1）、推荐模型每类 P/R/F1/支持数 28 项。
- **工件一致性**：入库 `models/baseline_logreg.joblib` 与本次重训模型在 180 条测试样本上
  **预测 0/180 不一致**，概率最大绝对差 `4.96e-14`；词表 5135 维一致。
- **多随机种子稳定性（新增）**：8 个 random_state 重复划分，模型 Macro-F1 均值 **0.560 ± 0.053**
  （0.481–0.660），规则 v1.1 均值 **0.735 ± 0.030**（0.678–0.776）；**8/8 个种子上规则均高于模型**，
  平均领先 +0.175（最小 +0.018）——「规则 v1.1 > 基线模型」的结论不依赖单次划分。
- 数据质量：`text_masked` 精确重复文本 0 组；batch A/B/C 各 300 条。

## 口径发现（新，未改动 main 文件）

- `reports/model_vs_rules.md` 与 `models/MODEL_CARD.md` 把严重度模型写成「推荐特征 + LogReg」，
  而推荐模型特征是 `char_wb` **1–3**gram；但 `scripts/train_baseline.py` 第 125 行实际用的是
  `char_wb` **2–4**gram。已发布数字（准确率 0.767、红召回 0/8）**只与 2–4 对应**；
  若照文字描述改成 1–3，则是准确率 0.772、红召回 1/8。
- 建议下一版把文档措辞改为「char_wb 2–4 + LogReg」，或把脚本改成 1–3 后重算。
  本复现按**实际代码口径 2–4**对照（并通过），2–4 与 1–3 两种结果都写进报告。

## 边界（请 reviewer 注意）

1. 本复现的「独立」在**重训过程**（从原始文本重新 fit）、**指标函数**（另写一套）、**工件校验**
   （入库 pickle vs 重训模型）；模型超参、随机种子、数据与 `scripts/train_baseline.py` 保持一致，
   否则对照就没有意义。规则引擎是直接调用仓库现有 `scripts/rules_v1_1.py` 作为被测对象，
   **不是**第二套 v1.1 实现（这一点同 #7 的复现）。
2. `requirements.txt` 锁定 `scikit-learn==1.9.1`，本次环境为 1.10.0：加载旧 pickle 有
   `InconsistentVersionWarning`，但预测与概率在浮点误差内一致，未发现跨版本漂移；
   建议长期仍按锁定版本运行以消除告警。
3. 已发布数字里「推荐模型」是按**测试集 Macro-F1 最高**从 4 个候选里选出的
   （测试集参与了模型选择），对模型略偏乐观；即便如此仍远低于规则 v1.1，多随机种子复核也一致。
