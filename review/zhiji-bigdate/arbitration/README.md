# review/zhiji-bigdate/arbitration · #5 仲裁争议清单建议（101 条分歧逐条建议）

本目录是对 **#5 补交盲标（PR #33）** 中 101 条分歧（`batch_B` 71 条 + `batch_C` 前 100 条 30 条）的**逐条仲裁建议清单**：每条给出「建议类型 / 建议结论 / 规范依据」，供 Healer926 按《标注规范 v1.1》§7 仲裁时参考。

> **只提建议，不改任何现有文件**：`labels/*`、`scripts/*`、`results/*`、`reports/*` 均未改动；`labels/final_900.csv` 仍是 v1.1 已发布的标签。
> **本人（zhiji-bigdate）是争议一方**，本清单按规范条文给出建议、不代表结论；最终**由 Healer926 拍板**（§7）。

## 文件清单

| 文件 | 说明 |
|---|---|
| `proposal.csv` | 101 条分歧的建议清单（扩展 `labels/arbitration.csv` 的对照列 + 建议 / 依据） |
| `build_proposal.py` | 生成 `proposal.csv` 的脚本（仅标准库；读现有标注文件 + 内嵌逐条判断，自动校验并写文件） |
| `README.md` | 本说明 |

## 一、范围：101 条分歧从哪来

来源与 PR #33 的 `diff_vs_proxy.md` 完全一致——只比 **严重度** 与 **主类别** 两个主字段：

| 组 | 对比对象 | 条数 | 是否一致（部分一致 / 不一致） |
|---|---|---|---|
| batch_B（round1） | 代标版 `labels/round1_zhiji-bigdate.csv` vs 本人盲标 `review/zhiji-bigdate/round1_zhiji-bigdate.csv` | 71 | 25 / 46 |
| batch_C 前 100（round2） | 代标版 `labels/round2_zhiji-bigdate.csv` vs 本人盲标 `review/zhiji-bigdate/round2_zhiji-bigdate.csv` | 30 | 16 / 14 |
| **合计** | | **101** | **41 / 60** |

`是否一致` 沿用 `scripts/evaluate.py` 的口径：严重度 + 主类别都相同 = 一致（不在本表内）；只一项相同 = 部分一致；都不同 = 不一致。

## 二、按证据分三组看（这是读 proposal.csv 的前提）

| 组 | 条数 | 第三方标（另一个人对同一条的独立标注） | 证据强度 |
|---|---|---|---|
| **A. batch_B 前 100** | 20 | 有：`labels/round2_healer926.csv`（Healer926 对 batch_B 前 100 的交叉盲标）；且这 20 条**已在 `labels/arbitration.csv` 有仲裁结论**（已进 `final_900`） | 强：已有终局结论 |
| **B. batch_B 第 101–300** | 51 | **无**：`round2_healer926` 只覆盖 batch_B 前 100 | 中：仅「代标 vs 本人盲标」两方，按规范逐条建议 |
| **C. batch_C 前 100** | 30 | 有但**不独立**：`labels/round2_zhiji-bigdate.csv` 前 100 行与 `labels/round1_gefrdrfygu2026.csv` 前 100 行**五字段逐条完全相同（100/100）** → 代标版在这一批就是 gefrdrfygu2026 的主标本身 | 中：实为「gefrdrfygu2026 主标 vs 本人盲标」两人分歧 |

补充数字（均可复算，见第四节）：

- **A 组（batch_B 前 100）**：本人盲标与 Healer926 的 round2 交叉盲标**完全一致 95/100**（严重度 98/100、主类别 95/100）；代标版与 round2 一致 **77/100**（严重度 84、主类别 78）。
  - 20 条分歧里：**第三方标 = 本人盲标 18 条**，第三方标与双方都不同 2 条（A334、A367）；20 条已仲裁结论中，**与本人盲标完全一致 19/20**，仅 A355 同为「黄」、类别不同（仲裁 黄/E3，本人盲标 黄/E1）。
- **B 组（batch_B 第 101–300）**：无第三方标。本人盲标在 51 条里按规范逐条复核后：**采纳本人盲标 37、维持代标版 3、提交仲裁会讨论 11**。
- **C 组（batch_C 前 100）**：代标版与 gefrdrfygu2026 主标同源（100/100 逐字段相同），所以「第三方标」列对 C 组只是复述代标版，不构成独立证据；本人盲标 vs 该主标完全一致 70/100（严重度 85、主类别 71）。30 条里：**采纳本人盲标 23、提交仲裁会讨论 7、维持代标版 0**。

> 对 C 组的提醒：因为 `round2_zhiji-bigdate.csv` 与 `round1_gefrdrfygu2026.csv` 前 100 行完全相同，`labels/README.md` 所记「交叉盲标」在这一批并未产生独立复标——这会影响「双标一致率 / κ」的解释（同源则 κ 偏高），已作为事实写明，不下定性结论。

## 三、建议类型说明与分布

| 建议类型 | 含义 | 条数 |
|---|---|---|
| `已仲裁（沿用终版）` | 这 20 条 `labels/arbitration.csv` 已有结论且已进 `final_900`，**不重审**；`建议结论` 即终版值 | 20 |
| `采纳本人盲标` | 按规范条文（§2.1 / §2.2 / §3 / §5 / Q1–Q6 / golden 先例）支持本人盲标，建议改判为 `建议结论` | 60（B 37 + C 23） |
| `提交仲裁会讨论` | 规范未明确覆盖、或两方证据两可的边界例；`建议结论` 是本人倾向，请仲裁会定 | 18（B 11 + C 7） |
| `维持代标版` | 复核后认为代标版更贴合规范，本人盲标不坚持 | 3（B 3） |

> 说明：`维持代标版` 只有 3 条（A410、A425、C102），是本人复核时主动撤回的边界盲标；`提交仲裁会讨论` 18 条里既有 5–6 字的极短文本（A411、C026、C227），也有规范未覆盖或仅在附录/边界表未写的类别（学历歧视、入职垫钱、在职信息强制填写），以及指向含混或疑似反讽的条目（C147、C155、C206、C219）；**如果仲裁会认为「两可时优先维持现状」，这 18 条大部分可直接按代标版处理，对结论影响有限。**

## 四、复算

```bash
python review/zhiji-bigdate/arbitration/build_proposal.py
```

脚本只读以下 7 个现有文件：`labels/round1_zhiji-bigdate.csv`、`labels/round2_zhiji-bigdate.csv`、`review/zhiji-bigdate/round1_zhiji-bigdate.csv`、`review/zhiji-bigdate/round2_zhiji-bigdate.csv`、`labels/round2_healer926.csv`、`labels/round1_gefrdrfygu2026.csv`、`labels/arbitration.csv`（20 条已仲裁），生成并覆盖本目录 `proposal.csv`；末尾自检：101 条、id 不重不漏、建议结论取值合法、`采纳` / `维持` 的结论与对应一方一致。

## 五、给 Healer926 的采纳路径（需要您决定，本 PR 不动任何现有文件）

1. **先看 `proposal.csv` 第 7–9 列**（建议类型 / 建议结论 / 依据）逐条过一遍；可只挑 `提交仲裁会讨论` 的 18 条拍板，其余按建议处理。
2. 若要落地改判，有两条路（都**不在本 PR**里做）：
   - **路 A（最小改动，推荐）**：只对「采纳」的条目改 `labels/round1_zhiji-bigdate.csv`（batch_B 侧）与 `labels/round2_zhiji-bigdate.csv`（batch_C 侧）的 `严重度`/`主类别`，再重跑 `scripts/merge_labels.py` → `labels/final_900.csv`；
   - **路 B**：扩展 `scripts/evaluate.py` 的 `write_arbitration()`，让 `labels/arbitration.csv` 能保留「非 300 条双标样本」的仲裁行（**注意**：现在 `evaluate.py agreement` 重写 `arbitration.csv` 时只按双标样本的 32 条生成，直接给 `arbitration.csv` 追加本清单的 id 会被重跑冲掉），这会动 #7 的脚本，建议单开 Issue 评审。
3. **⚠️ 影响提示**：上面任一路落地后，`final_900` 的标签会变，已发布的评测数字（联合命中、Macro-F1、红色召回等）也会变，`results/*`、`reports/*`、`docs/评测与审计报告` 需要一起重跑并如实修订。**是否在 v1.1 收口后动这些数字，请您定；本人建议把本清单留作「下一版标注口径修订」的输入，而不是现在改动已发布结果。**

## 六、边界

- 本目录文件不参与 `scripts/evaluate.py`、`scripts/train_baseline.py`、`scripts/merge_labels.py` 的默认输入路径。
- 依据中的章节号一律对应 `docs/标注规范_v1.1.md`（§2.1 类别定义、§2.2 严重度、§3 判定顺序、§5 边界情形、Q1–Q6 定稿结论）；「golden A07/A02」对应 `data/golden_30.csv` 的先例。
- 本人为争议一方，逐条判断不可避免带有本人盲标立场；`提交仲裁会讨论` 的 18 条已尽量把两种可能的依据都写出，方便您直接拍板。
