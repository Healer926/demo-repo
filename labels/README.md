# labels/ — 标注产出（按这个命名，别改）

## 文件命名

| 文件 | 谁交 | 内容 |
|---|---|---|
| `round1_healer926.csv` | Healer926 | batch_A 全 300 条盲标 |
| `round1_zhiji-bigdate.csv` | zhiji-bigdate | batch_B 全 300 条盲标 |
| `round1_gefrdrfygu2026.csv` | gefrdrfygu2026 | batch_C 全 300 条盲标 |
| `round2_healer926.csv` | Healer926 | 交叉盲标 batch_B **前 100 行**（只填前 100 行） |
| `round2_zhiji-bigdate.csv` | zhiji-bigdate | 交叉盲标 batch_C **前 100 行**（只填前 100 行） |
| `round2_gefrdrfygu2026.csv` | gefrdrfygu2026 | 交叉盲标 batch_A **前 100 行**（只填前 100 行） |
| `arbitration.csv` | Healer926（汇总） | 分歧条目的仲裁记录（由 #7 的评估脚本自动生成待仲裁清单，再人工补结论） |

## 怎么做

1. 把对应的 `data/batch_X.csv` **复制**一份到 `labels/` 并改成上表的文件名。
2. 用 Excel / WPS / 任意编辑器打开，只填 `严重度`、`主类别`、`次类别`、`主体视角`、`备注` 五列。
   - round2 文件只填**前 100 行**（第 2～101 行）；第 102 行往后保持空白，交给另一个人做。
3. 保存为 UTF-8 CSV（保留原表头，不要加列、不要删列、不要改 id 顺序）。
4. 全部填完后走分支 + PR（见 `docs/协作指南.md`），PR 里 `Closes #你的Issue号`。

## 校验（提交前自己先过一遍）

- 行数：round1 = 300 条数据 + 1 行表头；round2 前 100 行有 5 列 → 数据行仍是 300 行 + 表头（后 200 行为空）。
- `id` 序列与源文件完全一致（不多不少不乱序）。
- 每行 `严重度 ∈ {红, 黄, 归档}`；`主类别 ∈ {E0,E1,E2,E3,E4,E5,E9}`。
- 每行 `主体视角 ∈ {求职者, 招聘者, 不确定}`。
- 主类别是 E0/E9 的，`次类别`留空；其他类别没同时命中就留空。
- 拿不准的行：仍要填一个最可能的值，并在 `备注` 开头写 `?` 跟上理由（例：`? 看起来像 E1 也像 E3，按岗位不实先记 E1`）。

> 不想用 Excel？也可以写个小脚本逐行处理，只要产出文件满足上面格式即可。

## 当前状态（v1.1 结项，2026-12-30）

- `round1_*.csv`、`round2_*.csv`：6 份均已填满（round1 各 300 条、round2 各前 100 条）。
- `arbitration.csv`：32 条双标分歧**已全部仲裁**（仲裁人 Healer926，逐条含「仲裁结论 / 仲裁人 / 依据」）；其中 24 条与 round1 主标不同，会由 `scripts/merge_labels.py` 覆盖进终版。
- `final_900.csv`：`merge_labels.py` 的产出，900 条、来源列标注了每条取自 `round1_*.csv` 还是 `arbitration`（32 条）。
- 提醒：`python scripts/evaluate.py agreement` 重写 `arbitration.csv` 时会保留已填写的后三列；不要再手工清空。
