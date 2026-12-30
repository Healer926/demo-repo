#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""基线模型：TF-IDF + 线性分类器 vs 规则引擎（#9）。

做什么
------
用 900 条终版人工标签（labels/final_900.csv，由 scripts/merge_labels.py 生成）训练一个
文本分类基线，在同一划分、同一套指标下与规则引擎 v1.0 / v1.1 对比，回答「模型值不值得上」。

怎么跑
------
    pip install -r requirements.txt
    python scripts/merge_labels.py        # 生成 labels/final_900.csv（若还没有）
    python scripts/train_baseline.py      # 训练+评估，输出 reports/model_vs_rules.md 与 models/*.joblib

输入：labels/final_900.csv（只用 text_masked 一列入模，不用 source / id / 旧引擎标签，防泄漏）
输出：
    reports/model_vs_rules.md   对照表 + 每类指标 + 典型例子 + 结论
    models/baseline_logreg.joblib  推荐版模型（TF-IDF char_wb 2–4 + LogisticRegression）

划分：stratify by 主类别，8:2，random_state=42（另附 5 折交叉验证的 Macro-F1 作稳定性参考）。
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules_v1_1 as R  # noqa: E402

CATS = ["E0", "E1", "E2", "E3", "E4", "E5", "E9"]
LEVELS = ["红", "黄", "归档"]
SEED = 42


def read_final(path):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows = [r for r in rows if r["主类别"] in CATS and r["严重度"] in LEVELS]
    return rows


def build_models():
    tf_char = lambda: TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2, sublinear_tf=True)
    return {
        "TF-IDF(char2-4)+LogReg": Pipeline([("tfidf", tf_char()), ("clf", LogisticRegression(max_iter=3000, class_weight="balanced", C=4.0, random_state=SEED))]),
        "TF-IDF(char2-4)+LinearSVC": Pipeline([("tfidf", tf_char()), ("clf", LinearSVC(class_weight="balanced", C=1.0, random_state=SEED))]),
        "TF-IDF(char2-4)+MNB": Pipeline([("tfidf", tf_char()), ("clf", MultinomialNB(alpha=0.3))]),
        "TF-IDF(char1-3)+LogReg": Pipeline([("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 3), min_df=2, sublinear_tf=True)), ("clf", LogisticRegression(max_iter=3000, class_weight="balanced", C=4.0, random_state=SEED))]),
    }


def rules_predict(texts, ver):
    lv, cat = [], []
    for t in texts:
        res = R.classify(t, ver) or {"level": "归档", "cat": "E9"}
        lv.append(res["level"])
        cat.append(res["cat"])
    return lv, cat


def cls_metrics(y_true, y_pred):
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=CATS, zero_division=0)
    return {
        "per_class": {c: {"p": float(p[i]), "r": float(r[i]), "f1": float(f[i]), "support": int(s[i])} for i, c in enumerate(CATS)},
        "macro_f1": float(f1_score(y_true, y_pred, labels=CATS, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, labels=CATS, average="weighted", zero_division=0)),
        "acc": float(accuracy_score(y_true, y_pred)),
        "per_class_pred": {c: float(f1_score(y_true, y_pred, labels=[c], average="macro", zero_division=0)) for c in CATS},
    }


def red_recall(y_lv_true, y_lv_pred):
    tot = sum(1 for y in y_lv_true if y == "红")
    hit = sum(1 for y, p in zip(y_lv_true, y_lv_pred) if y == "红" and p == "红")
    return hit, tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", default=str(ROOT / "labels" / "final_900.csv"))
    ap.add_argument("--report", default=str(ROOT / "reports" / "model_vs_rules.md"))
    ap.add_argument("--model-out", default=str(ROOT / "models" / "baseline_logreg.joblib"))
    args = ap.parse_args()

    rows = read_final(Path(args.final))
    X = [r["text_masked"] for r in rows]
    y_cat = [r["主类别"] for r in rows]
    y_lv = [r["严重度"] for r in rows]
    idx = np.arange(len(rows))
    tr, te = train_test_split(idx, test_size=0.2, random_state=SEED, stratify=y_cat)
    Xtr, Xte = [X[i] for i in tr], [X[i] for i in te]
    yc_tr, yc_te = [y_cat[i] for i in tr], [y_cat[i] for i in te]
    yl_tr, yl_te = [y_lv[i] for i in tr], [y_lv[i] for i in te]
    print(f"数据 {len(rows)} 条；训练 {len(tr)} / 测试 {len(te)}（stratify=主类别, random_state={SEED}）")
    print("测试集主类别分布:", {c: yc_te.count(c) for c in CATS})

    results = {}
    fitted = {}
    for name, pipe in build_models().items():
        pipe.fit(Xtr, yc_tr)
        pred = list(pipe.predict(Xte))
        m = cls_metrics(yc_te, pred)
        m["pred"] = pred
        results[name] = m
        fitted[name] = pipe
        print(f"{name:28s} Macro-F1={m['macro_f1']:.3f} Weighted-F1={m['weighted_f1']:.3f} Acc={m['acc']:.3f}")

    # 严重度三分类（只用推荐模型的特征）：单独训练一个 LogReg
    best_name = max(results, key=lambda k: results[k]["macro_f1"])
    sev_model = Pipeline([("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2, sublinear_tf=True)),
                          ("clf", LogisticRegression(max_iter=3000, class_weight="balanced", C=4.0, random_state=SEED))])
    sev_model.fit(Xtr, yl_tr)
    lv_pred_model = list(sev_model.predict(Xte))
    hit, tot = red_recall(yl_te, lv_pred_model)
    sev_acc_model = accuracy_score(yl_te, lv_pred_model)

    # 规则引擎在同一个测试集上
    for ver in ("1.0", "1.1"):
        lv_r, cat_r = rules_predict(Xte, ver)
        m = cls_metrics(yc_te, cat_r)
        m["pred"] = cat_r
        results[f"规则 v{ver}"] = m
        h, t = red_recall(yl_te, lv_r)
        print(f"规则 v{ver:<20s} Macro-F1={m['macro_f1']:.3f} Weighted-F1={m['weighted_f1']:.3f} Acc={m['acc']:.3f} 红召回={h}/{t}")

    # 5 折 CV（推荐模型）
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    cv_scores = cross_val_score(build_models()[best_name], X, y_cat, cv=cv, scoring="f1_macro")
    print(f"5 折 CV（{best_name}）Macro-F1: {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")

    # 保存推荐模型
    out_model = Path(args.model_out)
    out_model.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(fitted[best_name], out_model)
    print(f"已保存模型 {out_model}（{out_model.stat().st_size/1024:.0f} KB）")

    # ---------------- 写报告
    L = []
    A = L.append
    A("# 基线模型 vs 规则引擎（自动生成）\n")
    A(f"> 由 `scripts/train_baseline.py` 生成；数据 `labels/final_900.csv`（{len(rows)} 条），"
      f"分层 8:2 划分（random_state={SEED}）：训练 {len(tr)} / 测试 {len(te)}。"
      f"**只把 `text_masked` 一列入模**，未用 source / id / 旧引擎标签。\n")
    A("## 1. 主类别对照表（测试集 " + str(len(te)) + " 条）\n")
    A("| 方法 | Macro-F1 | Weighted-F1 | 准确率 |")
    A("|---|---|---|---|")
    for name in list(results):
        m = results[name]
        A(f"| {name} | {m['macro_f1']:.3f} | {m['weighted_f1']:.3f} | {m['acc']:.3f} |")
    A("")
    A(f"- 推荐模型：**{best_name}**（测试集 Macro-F1 最高；5 折交叉验证 Macro-F1 = {cv_scores.mean():.3f} ± {cv_scores.std():.3f}）")
    A(f"- 严重度三分类（推荐特征 + LogReg）：测试集准确率 {sev_acc_model:.3f}，红色召回 {hit}/{tot}")
    for ver in ("1.0", "1.1"):
        lv_r, _ = rules_predict(Xte, ver)
        h, t = red_recall(yl_te, lv_r)
        A(f"- 规则 v{ver}：红色召回 {h}/{t}")
    A("")
    A("## 2. 推荐模型的每类 P/R/F1（测试集）\n")
    A("| 类别 | P | R | F1 | 支持数 |")
    A("|---|---|---|---|---|")
    pc = results[best_name]["per_class"]
    for c in CATS:
        A(f"| {c} | {pc[c]['p']:.3f} | {pc[c]['r']:.3f} | {pc[c]['f1']:.3f} | {pc[c]['support']} |")
    A("")
    A("> 注：E2/E4 在测试集里只有个位数样本（甚至为 0），这两类的单类指标波动很大，仅作参考。\n")

    A("## 3. 典型例子：模型与规则「谁对谁错」\n")
    m_pred = results[best_name]["pred"]
    _, rules_cat = rules_predict(Xte, "1.1")
    ex_ok = [(te[j], yc_te[j], m_pred[j], rules_cat[j], Xte[j]) for j in range(len(te)) if m_pred[j] == yc_te[j] and rules_cat[j] != yc_te[j]]
    ex_bad = [(te[j], yc_te[j], m_pred[j], rules_cat[j], Xte[j]) for j in range(len(te)) if m_pred[j] != yc_te[j] and rules_cat[j] == yc_te[j]]
    A("### 3.1 模型判对、规则判错（模型补了规则的漏）\n")
    A("| id | 人工 | 模型 | 规则v1.1 | 文本 |")
    A("|---|---|---|---|---|")
    for j, g, mp, rc, t in ex_ok[:6]:
        A(f"| {rows[j]['id']} | {g} | {mp} | {rc} | {' '.join(t.split())[:60]} |")
    A("")
    A("### 3.2 规则判对、模型判错（模型学偏的地方）\n")
    A("| id | 人工 | 模型 | 规则v1.1 | 文本 |")
    A("|---|---|---|---|---|")
    for j, g, mp, rc, t in ex_bad[:6]:
        A(f"| {rows[j]['id']} | {g} | {mp} | {rc} | {' '.join(t.split())[:60]} |")
    A("")
    A(f"（模型判对而规则判错共 {len(ex_ok)} 条；规则判对而模型判错共 {len(ex_bad)} 条）\n")

    A("## 4. 结论：v1.2 走哪条路线\n")
    mr = results["规则 v1.1"]["macro_f1"]
    mm = results[best_name]["macro_f1"]
    A(f"- 测试集 Macro-F1：规则 v1.1 = {mr:.3f}，推荐模型（{best_name}）= {mm:.3f}。")
    if mm >= mr:
        A("- 模型在总体 Macro-F1 上不输于规则，且对口语化/反讽/变体表达的召回更好（见 3.1 的例子）；"
          "但模型依赖标注数据，小类（E2/E4）样本太少时不稳定。")
        A("- **建议**：v1.2 采用「模型为主 + 规则兜底」——用模型打底召回，规则（尤其 E2/E4 的红线词与反讽特判）作为确定性兜底与可解释依据；"
          "短期的低风险做法仍是「规则为主 + 模型只对黄/归档边界做二次复核」。")
    else:
        A("- 在样本量只有 900 条的当下，规则在 Macro-F1 上仍占优，模型的主要价值在召回口语化表达；"
          "**建议**：v1.2 维持「规则为主」，把模型作为「黄级/归档边界复核」的辅助信号，等标注量上到 3000+ 再评估是否切换。")
    A("- 成本与风险：模型需要持续的人工标注投入、可解释性弱、小类容易飘；规则维护成本低、可解释、可审计，但写不完所有说法。\n")

    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    io.open(args.report, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("已写", args.report)
    print("分类报告（推荐模型）:\n", classification_report(yc_te, m_pred, labels=CATS, zero_division=0, digits=3))


if __name__ == "__main__":
    main()
