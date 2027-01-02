#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分组误差审计 + 误报漏报明细（课程作业任务三）

做什么
------
1. 用与 run_eval.py 完全相同的 5 折分组切分与「上下文+文本」模型，得到 900 条 OOF 预测。
2. 按 3 个审计维度看误报/漏报：
   - 来源渠道（App Store / 黑猫投诉 / 应用宝）
   - 主体视角（求职者 / 招聘者 / 不确定）
   - 文本长度（短文本 <5 字 / 中 / 长 ≥50 字）
   口径：把「红/黄」视为需报（reportable），「归档」视为不需报。
   - 误报率 = 实际「归档」但被判为「红或黄」的条数 / 该组实际「归档」条数
   - 漏报率 = 实际「红或黄」但被判为「归档」的条数 / 该组实际「红或黄」条数
3. 抽样导出误报/漏报明细（各取前若干条）到 results/error_cases.csv。

运行： python scripts/audit_errors.py
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parent.parent
sys_path = ROOT / "scripts"


def main():
    import sys
    sys.path.insert(0, str(sys_path))
    from run_eval import load_rows, ctx_frame, make_folds, LEVELS, SEED

    rows = load_rows()
    n = len(rows)
    y = [r["严重度"] for r in rows]
    texts = [r["text_masked"] for r in rows]
    ctx = ctx_frame(rows)
    folds = make_folds(rows, k=5, seed=SEED)

    oof = [None] * n
    for k in range(5):
        tr, te = folds != k, folds == k
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 3), min_df=2, sublinear_tf=True)
        Xtr = np.hstack([vec.fit_transform([texts[i] for i in np.where(tr)[0]]).toarray(), ctx[tr].values.astype(float)])
        Xte = np.hstack([vec.transform([texts[i] for i in np.where(te)[0]]).toarray(), ctx[te].values.astype(float)])
        clf = LogisticRegression(max_iter=3000, class_weight="balanced", C=4.0, random_state=SEED)
        clf.fit(Xtr, [y[i] for i in np.where(tr)[0]])
        pred = clf.predict(Xte)
        for i, p in zip(np.where(te)[0], pred):
            oof[i] = p

    def is_report(v):
        return v in ("红", "黄")

    def group_metrics(keyfunc):
        groups = defaultdict(lambda: {"n": 0, "neg": 0, "fp": 0, "pos": 0, "fn": 0, "tp": 0, "tn": 0})
        for i, r in enumerate(rows):
            g = groups[keyfunc(r, i)]
            t, p = y[i], oof[i]
            g["n"] += 1
            if is_report(t):
                g["pos"] += 1
                if is_report(p):
                    g["tp"] += 1
                else:
                    g["fn"] += 1
            else:
                g["neg"] += 1
                if is_report(p):
                    g["fp"] += 1
                else:
                    g["tn"] += 1
        out = {}
        for k, g in groups.items():
            out[k] = {
                "n": g["n"], "pos": g["pos"], "neg": g["neg"],
                "tp": g["tp"], "fn": g["fn"], "fp": g["fp"], "tn": g["tn"],
                "fp_rate": round(g["fp"] / g["neg"], 4) if g["neg"] else None,
                "fn_rate": round(g["fn"] / g["pos"], 4) if g["pos"] else None,
                "recall": round(g["tp"] / g["pos"], 4) if g["pos"] else None,
                "precision": round(g["tp"] / (g["tp"] + g["fp"]), 4) if (g["tp"] + g["fp"]) else None,
            }
        return out

    def src_of(r, i):
        return {"A": "App Store", "B": "黑猫投诉", "C": "应用宝"}.get(r["batch"], r["batch"])

    def len_bucket(r, i):
        L = len(r["text_masked"])
        if L < 5:
            return "短文本(<5字)"
        if L < 50:
            return "中文本(5-49字)"
        return "长文本(≥50字)"

    by_src = group_metrics(src_of)
    by_persp = group_metrics(lambda r, i: r["主体视角"])
    by_len = group_metrics(len_bucket)
    by_lv = group_metrics(lambda r, i: r["严重度"])

    # 误报/漏报明细
    errs = []
    for i, r in enumerate(rows):
        t, p = y[i], oof[i]
        if t == p:
            continue
        typ = "误报" if (not is_report(t) and is_report(p)) else ("漏报" if (is_report(t) and not is_report(p)) else "类别错")
        if t == "红" and p == "黄":
            typ = "红降黄(漏报红)"
        errs.append({
            "idx": i, "id": r["id"], "批次": r["batch"], "来源": src_of(r, i),
            "文本": r["text_masked"], "真实": t, "预测": p,
            "真实主类别": r["主类别"], "视角": r["主体视角"], "错型": typ,
        })

    out = {
        "by_source": by_src, "by_perspective": by_persp, "by_length": by_len, "by_level": by_lv,
        "error_counts": dict(Counter(e["错型"] for e in errs)),
        "n_errors": len(errs),
        "n": n,
    }
    with open(ROOT / "results" / "audit_groups.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    with open(ROOT / "results" / "error_cases.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "真实", "预测", "错型", "真实主类别", "视角", "来源", "文本"])
        w.writeheader()
        for e in errs:
            w.writerow({k: e[k] for k in w.fieldnames})

    # 打印摘要
    print("=== 按来源 ===")
    for k, v in by_src.items():
        print(f"{k:<10} n={v['n']:<4} 误报率={v['fp_rate']} 漏报率={v['fn_rate']} 召回={v['recall']} 精确={v['precision']}")
    print("=== 按视角 ===")
    for k, v in by_persp.items():
        print(f"{k:<8} n={v['n']:<4} 误报率={v['fp_rate']} 漏报率={v['fn_rate']}")
    print("=== 按长度 ===")
    for k, v in by_len.items():
        print(f"{k:<16} n={v['n']:<4} 误报率={v['fp_rate']} 漏报率={v['fn_rate']}")
    print("=== 错型计数 ===", out["error_counts"], "总错", len(errs))


if __name__ == "__main__":
    main()
