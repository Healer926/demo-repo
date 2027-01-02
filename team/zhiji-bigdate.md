# 成员卡 · zhiji-bigdate（旦知吉）

- 我负责：#5 盲标 batch_B + #7 评估脚本 + #9 基线模型
- 我擅长的：数据评估与建模（做过县级融媒体民生诉求二分类）
- 找我请：GitHub @zhiji-bigdate（急事再微信）
- 这次想练会的：在别人的仓库里开一次 PR、被别人 review 后合并

## 我名下的交付物（v1.1 已交付）

- `labels/round1_zhiji-bigdate.csv`：batch_B 盲标 300 条
- `labels/round2_zhiji-bigdate.csv`：交叉盲标 batch_C 前 100 条
- `scripts/evaluate.py` + `reports/eval_pilot.md`：一致率 89.3%、Cohen's κ 0.869 / 0.864；规则回归与报告
- `scripts/merge_labels.py` + `scripts/train_baseline.py` + `models/MODEL_CARD.md` + `models/baseline_logreg.joblib` + `reports/model_vs_rules.md`：终版标签合并与基线模型（Macro-F1 0.564 vs 规则 v1.1 0.771）
- 对应 Issue：#5 #7 #9（落库 PR #19 #21 #22）
