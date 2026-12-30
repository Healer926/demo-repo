#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""导出 20 条典型错例 + 分组审计的分子分母明细（供报告与答辩用）。"""
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errs = list(csv.DictReader(open(ROOT / "results" / "error_cases.csv", encoding="utf-8-sig")))
aud = json.load(open(ROOT / "results" / "audit_groups.json", encoding="utf-8"))

# 选 20 条：按错型分层抽样（固定顺序，便于引用）
wanted = {"红降黄(漏报红)": 8, "漏报": 6, "误报": 6}
picked = []
for typ, q in wanted.items():
    sub = [e for e in errs if e["错型"] == typ]
    picked += sub[:q]
picked = picked[:20]
with open(ROOT / "results" / "error_cases_20.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["id", "真实", "预测", "错型", "真实主类别", "视角", "来源", "文本"])
    w.writeheader()
    for e in picked:
        w.writerow({k: e[k] for k in w.fieldnames})

print("20 条错例类型分布：")
from collections import Counter
print(Counter(e["错型"] for e in picked))
print("\n=== 分组审计明细 ===")
for dim in ["by_source", "by_perspective", "by_length", "by_level"]:
    print(f"\n[{dim}]")
    for k, v in aud[dim].items():
        print(f"  {k}: n={v['n']} 正(需报)={v['pos']} 负={v['neg']} TP={v['tp']} FN={v['fn']} FP={v['fp']} "
              f"误报率={v['fp_rate']} 漏报率={v['fn_rate']} 召回={v['recall']} 精确={v['precision']}")
