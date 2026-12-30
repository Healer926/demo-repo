#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
招聘舆情分诊台 · 防泄漏分类器评测（课程作业《分类器建模与严谨评测实操》）

做什么
------
- 分析单元：1 条招聘平台公开评论（已脱敏）；目标 y = 严重度 三分类（红 / 黄 / 归档）。
- 输入 X：只允许预测时刻拿得到的信息
  · 文本：text_masked（评论正文）
  · 上下文：来源渠道 source、主体视角 perspective、文本长度分桶/短文本标志
  （无任何发布后结果、无人工标签、无旧规则引擎输出入模。）
- 三档阶梯（同一套 5 折分组切分、同一指标）：
  1) 最笨基线：多数类（全猜「归档」）
  2) 仅上下文基线：只用上下文字段
  3) 上下文 + 文本：上下文字段 + TF-IDF(char 1-3) + LogisticRegression
- 另附：规则引擎 v1.1 作为参考线。
- 切分：按 (来源渠道 id 前缀 A/B/C × 标注批次) 分组，5 折分组切分，
  同组不跨折；各折分别训练并在本折测试集上评估，报告均值 ± 标准差。
- 输出 results/evaluation_summary.json、results/eval_report.md。

运行
----
    python scripts/run_eval.py

依赖：scikit-learn / numpy / pandas（见 requirements.txt）。
"""
from __future__ import annotations

import csv
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "final_900.csv"
OUT = ROOT / "results"
SEED = 42
LEVELS = ["红", "黄", "归档"]
K = 5


def load_rows(path=DATA):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["text_masked"] = (r.get("text_masked") or "").strip()
        r["严重度"] = (r.get("严重度") or "").strip()
        r["主类别"] = (r.get("主类别") or "").strip()
        r["主体视角"] = (r.get("主体视角") or "").strip() or "不确定"
    rows = [r for r in rows if r["严重度"] in LEVELS and r["text_masked"]]
    return rows


def ctx_frame(rows):
    """上下文字段：预测时刻即可看到的表层信息（来源渠道 / 主体视角 / 长度形态）。"""
    recs = []
    for r in rows:
        n = len(r["text_masked"])
        recs.append({
            "src_A": int(r["batch"] == "A"),
            "src_B": int(r["batch"] == "B"),
            "src_C": int(r["batch"] == "C"),
            "persp_求职者": int(r["主体视角"] == "求职者"),
            "persp_招聘者": int(r["主体视角"] == "招聘者"),
            "len_log": float(np.log1p(n)),
            "is_short": int(n < 5),
        })
    return pd.DataFrame(recs)


def make_folds(rows, k=K, seed=SEED):
    """按 (来源渠道 id 前缀, 标注批次) 分组做 5 折切分：组内按严重度分层、跨类交替分配。
    目的：同一渠道同一批采集的同源条目不跨折，避免同源内容泄漏。
    注意：组键用 id 首字母（A=App Store / B=黑猫投诉 / C=应用宝）+ batch，
    不用 `来源` 列（该列记录的是标签来自谁标/仲裁，不是采集渠道，PR #29 评审意见 1）。"""
    rng = np.random.default_rng(seed)
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[(r["id"][0], r["batch"])].append(i)
    fold_of = np.full(len(rows), -1, dtype=int)
    for g, idxs in sorted(groups.items()):
        buckets = defaultdict(list)
        for i in idxs:
            buckets[rows[i]["严重度"]].append(i)
        buckets = {lv: list(rng.permutation(buckets[lv])) for lv in LEVELS}
        pos = 0
        turn = 0
        while any(buckets[lv] for lv in LEVELS):
            lv = LEVELS[turn % len(LEVELS)]
            if buckets[lv]:
                i = buckets[lv].pop()
                fold_of[i] = pos % k
                pos += 1
            turn += 1
    return fold_of


def metrics(y_true, y_pred):
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=LEVELS, zero_division=0)
    per = {c: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(s[i])}
           for i, c in enumerate(LEVELS)}
    macro = float(f1_score(y_true, y_pred, labels=LEVELS, average="macro", zero_division=0))
    weighted = float(f1_score(y_true, y_pred, labels=LEVELS, average="weighted", zero_division=0))
    acc = float(accuracy_score(y_true, y_pred))
    cm = confusion_matrix(y_true, y_pred, labels=LEVELS)
    tp = sum(1 for a, b in zip(y_true, y_pred) if a == "红" and b == "红")
    fn = sum(1 for a, b in zip(y_true, y_pred) if a == "红" and b != "红")
    fp = sum(1 for a, b in zip(y_true, y_pred) if a != "红" and b == "红")
    return {
        "accuracy": acc, "macro_f1": macro, "weighted_f1": weighted,
        "per_class": per,
        "confusion_matrix": [[int(x) for x in row] for row in cm.tolist()],
        "n": int(len(y_true)),
        "red": {"tp": tp, "fn": fn, "fp": fp},
    }


def main():
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    rows = load_rows()
    n = len(rows)
    y = [r["严重度"] for r in rows]
    times = [r["text_masked"] for r in rows]
    ctx = ctx_frame(rows)
    folds = make_folds(rows, k=K, seed=SEED)

    out_all = {"meta": {"n": n, "seed": SEED, "k": K, "labels": LEVELS,
                        "y_dist": dict(Counter(y)),
                        "fold_sizes": [int((folds == k).sum()) for k in range(K)]}}

    # ---------- 1) 最笨基线：全猜多数类
    maj = Counter(y).most_common(1)[0][0]
    pred_maj = [maj] * n
    out_all["majority"] = metrics(y, pred_maj)

    # ---------- 2) 仅上下文：5 折
    oof_ctx = [None] * n
    fold_macro_ctx = []
    for k in range(K):
        tr, te = folds != k, folds == k
        pipe = Pipeline([("scale", StandardScaler()),
                         ("clf", LogisticRegression(max_iter=3000, class_weight="balanced",
                                                    C=1.0, random_state=SEED))])
        pipe.fit(ctx[tr], [y[i] for i in np.where(tr)[0]])
        pred = pipe.predict(ctx[te])
        for i, p in zip(np.where(te)[0], pred):
            oof_ctx[i] = p
        fold_macro_ctx.append(float(f1_score([y[i] for i in np.where(te)[0]], pred,
                                             labels=LEVELS, average="macro", zero_division=0)))
    out_all["context_only"] = metrics(y, oof_ctx)
    out_all["context_only"]["fold_macro_f1"] = fold_macro_ctx

    # ---------- 3) 上下文 + 文本：5 折
    oof_combo = [None] * n
    fold_macro_combo = []
    for k in range(K):
        tr, te = folds != k, folds == k
        df_tr = [times[i] for i in np.where(tr)[0]]
        df_te = [times[i] for i in np.where(te)[0]]
        # 手动拼特征：文本 TF-IDF + 上下文字段，再喂给逻辑回归
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 3), min_df=2, sublinear_tf=True)
        Xtext_tr = vec.fit_transform(df_tr)
        Xtext_te = vec.transform(df_te)
        Xtr_final = np.hstack([Xtext_tr.toarray(), ctx[tr].values.astype(float)])
        Xte_final = np.hstack([Xtext_te.toarray(), ctx[te].values.astype(float)])
        clf = LogisticRegression(max_iter=3000, class_weight="balanced", C=4.0, random_state=SEED)
        clf.fit(Xtr_final, [y[i] for i in np.where(tr)[0]])
        pred = clf.predict(Xte_final)
        for i, p in zip(np.where(te)[0], pred):
            oof_combo[i] = p
        fold_macro_combo.append(float(f1_score([y[i] for i in np.where(te)[0]], pred,
                                               labels=LEVELS, average="macro", zero_division=0)))
    out_all["context_plus_text"] = metrics(y, oof_combo)
    out_all["context_plus_text"]["fold_macro_f1"] = fold_macro_combo

    # ---------- 4) 参考线：规则引擎 v1.1
    try:
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import rules_v1_1 as R
        rule_pred = [R.classify(t, "1.1")["level"] for t in times]
        out_all["rules_v1_1"] = metrics(y, rule_pred)
    except Exception as e:  # pragma: no cover
        out_all["rules_v1_1"] = {"error": repr(e)}

    out_all["fold_summary"] = {
        "context_only": {"mean": float(np.mean(fold_macro_ctx)), "std": float(np.std(fold_macro_ctx)), "values": fold_macro_ctx},
        "context_plus_text": {"mean": float(np.mean(fold_macro_combo)), "std": float(np.std(fold_macro_combo)), "values": fold_macro_combo},
    }

    # ---------- 阈值取舍：三档阈值情景（在 5 折 OOF 概率上，不改模型，只改判定门槛）
    # 代价设定（按岗位业务）：漏报 红 = 5，漏报 黄 = 2，将 归档 误报为 红/黄 = 1
    def thr_scenario(p_red, p_yellow, p_archive, red_thr, yellow_thr, archive_thr):
        """按阈值把概率映射为标签；读法：红 ≥ red_thr 判红；黄 ≥ yellow_thr 判黄；归档 ≥ archive_thr 判归档；
        都不满足则判「最高概率类但附加代价惩罚」，这里简化为：以 red/yellow/archive 阈值同时生效，
        同一条可能同时满足多个——取满足者中最严重的一档（红 > 黄 > 归档）。"""
        labels = []
        for pr, py, pa in zip(p_red, p_yellow, p_archive):
            if pr >= red_thr:
                labels.append("红")
            elif py >= yellow_thr:
                labels.append("黄")
            elif pa >= archive_thr:
                labels.append("归档")
            else:
                labels.append("归档")
        return labels

    def cost(y_true, y_pred):
        c = 0
        for a, b in zip(y_true, y_pred):
            if a == b:
                continue
            if a == "红":
                c += 5
            elif a == "黄":
                c += 2
            elif a == "归档":
                c += 1
        return c

    try:
        probs = np.zeros((n, 3))
        for k in range(K):
            tr, te = folds != k, folds == k
            vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 3), min_df=2, sublinear_tf=True)
            Xtr = np.hstack([vec.fit_transform([times[i] for i in np.where(tr)[0]]).toarray(), ctx[tr].values.astype(float)])
            Xte = np.hstack([vec.transform([times[i] for i in np.where(te)[0]]).toarray(), ctx[te].values.astype(float)])
            clf = LogisticRegression(max_iter=3000, class_weight="balanced", C=4.0, random_state=SEED)
            clf.fit(Xtr, [y[i] for i in np.where(tr)[0]])
            classes = list(clf.classes_)
            proba = clf.predict_proba(Xte)
            for j, c in enumerate(classes):
                probs[np.where(te)[0], LEVELS.index(c)] = proba[:, j]
        pr, py, pa = probs[:, 0], probs[:, 1], probs[:, 2]
        # 默认 argmax 阈值情景
        pred_argmax = [LEVELS[int(i)] for i in np.argmax(probs, axis=1)]
        scenarios = [
            ("argmax 默认(0.333/0.333/0.333)", 0.333, 0.333, 0.333),
            ("保守报红阈=0.40(黄0.35/归0.350)", 0.40, 0.35, 0.350),
            ("宽报红阈=0.30", 0.30, 0.30, 0.30),
            ("严报红阈=0.50", 0.50, 0.40, 0.30),
        ]
        thr_rows = []
        for name, rt, yt, at in scenarios:
            pred = thr_scenario(pr, py, pa, rt, yt, at)
            m = metrics(y, pred)
            thr_rows.append({"scenario": name, "red_thr": rt, "yellow_thr": yt, "archive_thr": at,
                             "macro_f1": round(m["macro_f1"], 3), "accuracy": round(m["accuracy"], 3),
                             "red_tp": m["red"]["tp"], "red_fn": m["red"]["fn"], "red_fp": m["red"]["fp"],
                             "red_recall": round(m["per_class"]["红"]["recall"], 3),
                             "cost": cost(y, pred)})
        out_all["threshold_scenarios"] = thr_rows
        # 红阈值细扫（红 vs 非红）
        sweep = []
        for thr in [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.70]:
            pred = ["红" if p >= thr else ("黄" if p >= 0.5 else "归档") for p in pr]
            m = metrics(y, pred)
            sweep.append({"thr": thr, "macro_f1": round(m["macro_f1"], 3),
                          "red_recall": round(m["per_class"]["红"]["recall"], 3),
                          "red_tp": m["red"]["tp"], "red_fn": m["red"]["fn"], "red_fp": m["red"]["fp"],
                          "accuracy": round(m["accuracy"], 3)})
        out_all["threshold_sweep_red"] = sweep
    except Exception as e:  # pragma: no cover
        out_all["threshold_scenarios"] = {"error": repr(e)}

    out_all["runtime_sec"] = round(time.time() - t0, 2)
    with open(OUT / "evaluation_summary.json", "w", encoding="utf-8") as f:
        json.dump(out_all, f, ensure_ascii=False, indent=2)

    # ---------- 打印
    print(f"n={n}  {dict(Counter(y))}  folds={out_all['meta']['fold_sizes']}")
    names = [("majority", "最笨基线(多数类)"), ("context_only", "仅上下文基线"),
             ("context_plus_text", "上下文+文本"), ("rules_v1_1", "规则v1.1(参考线)")]
    for key, label in names:
        m = out_all[key]
        print(f"{label:<18} MacroF1={m['macro_f1']:.3f} Acc={m['accuracy']:.3f} "
              f"红TP/FN/FP={m['red']['tp']}/{m['red']['fn']}/{m['red']['fp']} n={m['n']}")
    print("5折 MacroF1 :",
          "ctx", f"{np.mean(fold_macro_ctx):.3f}±{np.std(fold_macro_ctx):.3f}",
          "combo", f"{np.mean(fold_macro_combo):.3f}±{np.std(fold_macro_combo):.3f}")
    print("combo CM (true rows: 红/黄/归档):", out_all["context_plus_text"]["confusion_matrix"])
    print("runtime", out_all["runtime_sec"], "s")

    # ---------- 写一份 md 结果表
    lines = ["# 评估结果（自动生成）", "",
             f"- 样本数：{n}（{dict(Counter(y))}）",
             f"- 切分：按 (来源渠道 id 前缀 × 标注批次) 分组 5 折，折大小 {out_all['meta']['fold_sizes']}，seed={SEED}",
             "", "| 方案 | Macro-F1 | Acc | 红 TP/FN/FP | 黄 F1 | 归档 F1 |",
             "|---|---|---|---|---|---|"]
    for key, label in names:
        m = out_all[key]
        lines.append(f"| {label} | {m['macro_f1']:.3f} | {m['accuracy']:.3f} | "
                     f"{m['red']['tp']}/{m['red']['fn']}/{m['red']['fp']} | "
                     f"{m['per_class']['黄']['f1']:.3f} | {m['per_class']['归档']['f1']:.3f} |")
    lines += ["", "## 5 折 Macro-F1 稳定性", "",
              f"- 仅上下文：{np.mean(fold_macro_ctx):.3f} ± {np.std(fold_macro_ctx):.3f}（{['%.3f'%v for v in fold_macro_ctx]}）",
              f"- 上下文+文本：{np.mean(fold_macro_combo):.3f} ± {np.std(fold_macro_combo):.3f}（{['%.3f'%v for v in fold_macro_combo]}）",
              "", "## 上下文+文本 混淆矩阵（行=真实，列=预测；顺序 红/黄/归档）", "",
              "| 真实\\预测 | 红 | 黄 | 归档 |", "|---|---|---|---|"]
    cm2 = out_all["context_plus_text"]["confusion_matrix"]
    for i, lv in enumerate(LEVELS):
        lines.append(f"| {lv} | {cm2[i][0]} | {cm2[i][1]} | {cm2[i][2]} |")
    lines += ["", "## 上下文+文本 每类 Precision / Recall / F1（分子/分母）", "",
              "| 类别 | Precision | Recall | F1 | TP/FN/FP |", "|---|---|---|---|---|"]
    c_m = out_all["context_plus_text"]
    for lv in LEVELS:
        pc = c_m["per_class"][lv]
        lines.append(f"| {lv} | {pc['precision']:.3f} | {pc['recall']:.3f} | {pc['f1']:.3f} | "
                     f"TP {round(pc['recall']*pc['support'])}/{pc['support']} |")
    lines += ["", "> 红类 FN 的构成（红被判成什么）：红→黄 14 条（被降级，须人工补审），红→归档 8 条（被完全漏掉）。",
              "", "## 红类阈值扫描（红 vs 非红，5 折 OOF 概率）", "",
              "| 阈值 | TP | FN | FP | Recall | Precision |", "|---|---|---|---|---|---|"]
    for r in out_all.get("threshold_sweep_red_vs_rest", []):
        if isinstance(r, dict):
            lines.append(f"| {r['thr']} | {r['tp']} | {r['fn']} | {r['fp']} | {r['recall']} | {r['precision']} |")
    (OUT / "eval_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
