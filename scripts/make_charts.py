#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""画作业报告用的 3 张图：阶梯对照柱状图、混淆矩阵热力图、分组漏报/误报对比图。"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "results" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

d = json.load(open(ROOT / "results" / "evaluation_summary.json", encoding="utf-8"))
aud = json.load(open(ROOT / "results" / "audit_groups.json", encoding="utf-8"))

# ---------- 图1 阶梯对照
names = ["多数类\n(最笨基线)", "仅上下文\n基线", "上下文+文本\n(最终方案)"]
keys = ["majority", "context_only", "context_plus_text"]
vals = [d[k]["macro_f1"] for k in keys]
fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=160)
bars = ax.bar(names, vals, color=["#9aa7b4", "#7aa7d9", "#1f6fd0"], width=0.55)
for b, v in zip(bars, vals):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.015, f"{v:.3f}", ha="center", fontsize=11)
ax.axhline(d["rules_v1_1"]["macro_f1"], color="#c62828", ls="--", lw=1.2)
ax.text(2.1, d["rules_v1_1"]["macro_f1"] + 0.012, f"规则v1.1参考线 {d['rules_v1_1']['macro_f1']:.3f}", color="#c62828", fontsize=9)
ax.set_ylim(0, 1.0)
ax.set_ylabel("Macro-F1（5折分组 OOF，n=900）")
ax.set_title("三档阶梯对照：只看上下文 → 加上文本特征后真实提升")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(FIG / "fig1_ladder.png")
plt.close(fig)

# ---------- 图2 combo 混淆矩阵
cm = np.array(d["context_plus_text"]["confusion_matrix"])
levels = ["红", "黄", "归档"]
fig, ax = plt.subplots(figsize=(5.2, 4.2), dpi=160)
im = ax.imshow(cm, cmap="Blues")
ax.set_xticks(range(3)); ax.set_yticks(range(3))
ax.set_xticklabels(levels); ax.set_yticklabels(levels)
ax.set_xlabel("模型预测"); ax.set_ylabel("真实标签")
for i in range(3):
    for j in range(3):
        ax.text(j, i, str(cm[i, j]), ha="center", va="center",
                color="white" if cm[i, j] > cm.max() / 2 else "#1c2530", fontsize=13)
ax.set_title("上下文+文本 的混淆矩阵（5折 OOF，n=900）")
fig.tight_layout()
fig.savefig(FIG / "fig2_confusion.png")
plt.close(fig)

# ---------- 图3 分来源 误报率/漏报率
src = aud["by_source"]
order = ["App Store", "黑猫投诉", "应用宝"]
fp_rate = [src[s]["fp_rate"] for s in order]
fn_rate = [src[s]["fn_rate"] for s in order]
x = np.arange(len(order)); w = 0.36
fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=160)
b1 = ax.bar(x - w / 2, fp_rate, w, label="误报率", color="#c62828")
b2 = ax.bar(x + w / 2, fn_rate, w, label="漏报率", color="#b7791f")
for b in list(b1) + list(b2):
    ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.005, f"{b.get_height():.2f}", ha="center", fontsize=9)
ax.set_xticks(x); ax.set_xticklabels(order)
ax.set_ylim(0, 0.32)
ax.set_ylabel("比例")
ax.set_title("分组审计（按来源）：应用宝漏报率最高、App Store 与黑猫误报率高")
ax.legend(fontsize=9, frameon=False)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(FIG / "fig3_group_audit.png")
plt.close(fig)
print("figures saved:", [p.name for p in FIG.iterdir()])
