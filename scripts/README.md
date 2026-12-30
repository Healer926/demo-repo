# scripts/ — 协作脚本

| 脚本 | 谁交付 | 用途 | 对应 Issue |
|---|---|---|---|
| `evaluate.py` | zhiji-bigdate | 读标注文件，算一致率、Cohen's κ、混淆矩阵、各类 P/R/F1、红色召回；对 `golden_30.csv` 跑回归 | #7 |
| `train_baseline.py` | zhiji-bigdate | 用 900 条终版人工标签训练 TF-IDF + 线性模型，与规则引擎对比 | #9 |

## 约定

- 每个脚本顶部 docstring 写清：**一句话用途 + 运行命令 + 输入输出路径 + 依赖**。
- 只用标准库，或把第三方依赖写进仓库根目录 `requirements.txt`；运行命令用 `python scripts/xxx.py ...` 能直接跑。
- 产出（报告、指标、模型文件）写进 `reports/`（或 `models/`），不要覆盖原始数据。
- 不要读取或输出任何真实个人信息；只用 `data/`、`labels/` 里的内容。
- 提交前把**实际运行命令和输出**贴到对应 Issue 里，方便 reviewer 复现。
