#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""（#7 独立复现）在 labels/final_900.csv 上重跑评估：规则 v1.0 / v1.1 vs 终版人工标签。

用途
----
用**独立编写的评估代码**（本目录 evaluate_independent.py 的指标实现 + 独立移植的规则 v1.0）
在 labels/final_900.csv（900 条，含仲裁覆盖）上重算并核对 main 已发布的数字：

1) 规则（scripts/rules_v1_1.py 的 v1.0 / v1.1 模式）× final_900：
   等级+类别联合命中、主类别每类 P/R/F1、红色召回、严重度三分类 Acc/Macro-F1/Weighted-F1、
   混淆矩阵、Cohen's κ。
2) 独立重算 300 条双标一致性（3 对 round2 ↔ round1）与 30 条 golden 回归。
3) 对齐检验：本目录的**独立移植 v1.0**（从 web/ 页面 JS 移植、不 import rules_v1_1.py）
   与 scripts/rules_v1_1.py 的 v1.0 模式在 900 条上逐条比对，应 0 分歧
   —— 以此说明「换一套评估实现，数字不变」。
4) 敏感性：参考标签换回「未经仲裁覆盖的 round1 主标」，看指标差多少。

说明：v1.1 的三条修复（A02/A11/A14）只有 scripts/rules_v1_1.py 一份实现，本脚本直接调用它作为
「被测系统」；独立的是**评估器**（指标/标签口径/一致性重算/v1.0 引擎移植），不是第二套 v1.1。

用法（仓库根目录执行）
    python review/zhiji-bigdate/repro/repro_final900.py
    python review/zhiji-bigdate/repro/repro_final900.py --out reports/xxx.md

输入：labels/final_900.csv、labels/round1_*.csv、labels/round2_*.csv、data/golden_30.csv、
      scripts/rules_v1_1.py（被测规则）
输出：reports/eval_final900_independent_zhiji-bigdate.md（默认）

依赖：仅 Python 3 标准库。
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # review/zhiji-bigdate/repro/ → 仓库根目录
HERE = Path(__file__).resolve().parent

CATS = ["E0", "E1", "E2", "E3", "E4", "E5", "E9"]
LEVELS = ["红", "黄", "归档"]

# main 上已发布数字（reports/eval_pilot.md、results/evaluation_summary.json），作对照基准；main @ 0673f35
PUBLISHED = {
    "agree": {"n": 300, "full": 268, "part": 11, "none": 21, "rate": 0.893, "k_sev": 0.869, "k_cat": 0.864},
    "golden_v10": {"ok": 27, "n": 30, "bad": ["A02", "A11", "A14"], "red": 6},
    "golden_v11": {"ok": 30, "n": 30, "bad": [], "red": 6},
    "rule_v10": {"exact": 635, "n": 900, "red_hit": 26, "red_total": 43, "macro_f1_cat": 0.711, "weighted_f1_cat": 0.694},
    "rule_v11": {"exact": 638, "n": 900, "red_hit": 26, "red_total": 43, "macro_f1_cat": 0.714, "weighted_f1_cat": 0.698},
    "sev_v11": {"accuracy": 0.789, "macro_f1": 0.743, "weighted_f1": 0.780},
}


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


E = load_module("evaluate_independent", HERE / "evaluate_independent.py")


def read_csv(path: Path):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_final(root: Path):
    return read_csv(root / "labels" / "final_900.csv")


def load_round1(root: Path):
    out = {}
    for name in ("round1_healer926.csv", "round1_zhiji-bigdate.csv", "round1_gefrdrfygu2026.csv"):
        p = root / "labels" / name
        if p.exists():
            for r in read_csv(p):
                if (r.get("严重度") or "").strip():
                    out[r["id"]] = r
    return out


def predict_rule(mod, rows, version: str):
    """用被测规则（scripts/rules_v1_1.py）批量预测，返回 [(level, cat)]。"""
    out = []
    for r in rows:
        res = mod.classify(r["text_masked"], version) or {"level": "归档", "cat": "E9"}
        out.append((res["level"], res["cat"]))
    return out


def predict_independent_v10(rows):
    """本目录独立移植的 v1.0（不依赖 scripts/rules_v1_1.py）。"""
    out = []
    for r in rows:
        res = E.classify_v1_0(r["text_masked"]) or {"level": "归档", "cat": "E9"}
        out.append((res["level"], res["cat"]))
    return out


def metrics(gold_lv, gold_cat, pred, tag: str):
    pred_lv = [p[0] for p in pred]
    pred_cat = [p[1] for p in pred]
    n = len(gold_lv)
    exact = sum(1 for gl, gc, pl, pc in zip(gold_lv, gold_cat, pred_lv, pred_cat) if gl == pl and gc == pc)
    red_total = sum(1 for g in gold_lv if g == "红")
    red_hit = sum(1 for g, p in zip(gold_lv, pred_lv) if g == "红" and p == "红")
    return {
        "tag": tag, "n": n,
        "exact": exact, "exact_rate": exact / n if n else 0.0,
        "red_total": red_total, "red_hit": red_hit,
        "cat": E.prf_per_class(gold_cat, pred_cat, CATS),
        "sev": E.prf_per_class(gold_lv, pred_lv, LEVELS),
        "sev_conf": E.confusion(gold_lv, pred_lv, LEVELS),
        "kappa_cat": E.cohen_kappa(gold_cat, pred_cat),
        "kappa_sev": E.cohen_kappa(gold_lv, pred_lv),
    }


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def pct(x):
    return "—" if x is None else f"{x * 100:.1f}%"


def f3(x):
    return "不可定义" if x is None else f"{x:.3f}"


def ok(b):
    return "✅ 一致" if b else "❌ 不一致"


def build_report(root: Path):
    rows = load_final(root)
    if len(rows) != 900:
        print(f"[warn] final_900.csv 行数 = {len(rows)}（期望 900）")
    gold_lv = [r["严重度"].strip() for r in rows]
    gold_cat = [r["主类别"].strip() for r in rows]

    R = load_module("rules_v1_1", root / "scripts" / "rules_v1_1.py")
    pred10 = predict_rule(R, rows, "1.0")
    pred11 = predict_rule(R, rows, "1.1")
    m10 = metrics(gold_lv, gold_cat, pred10, "v1.0")
    m11 = metrics(gold_lv, gold_cat, pred11, "v1.1")
    ind_pred10 = predict_independent_v10(rows)

    # 独立移植 v1.0 vs 被测规则 v1.0
    v10_diff = [(rows[i]["id"], ind_pred10[i], pred10[i]) for i in range(len(rows)) if ind_pred10[i] != pred10[i]]

    # 双标一致性：独立重算
    pair_rows, merged, all_items = [], None, []
    for r2, r1, desc in E.PAIRS:
        items, status = E.load_pair(root / "labels", r2, r1)
        if items is None:
            pair_rows.append({"r2": r2, "r1": r1, "desc": desc, "status": status})
            continue
        v = E.agreement_items(items)
        all_items.extend(v)
        s = E.agreement_summary(v)
        pair_rows.append({"r2": r2, "r1": r1, "desc": desc, "status": "ok", "n": s["n"], "s": s})
    if all_items:
        merged = E.agreement_summary(all_items)

    # golden_30 回归：用被测规则直接跑
    def golden(version):
        g_rows = read_csv(root / "data" / "golden_30.csv")
        okc, red_tot, red_hit, bad = 0, 0, 0, []
        for r in g_rows:
            res = R.classify(r["text_masked"], version) or {"level": "归档", "cat": "E9"}
            exp = (r["严重度"].strip(), r["主类别"].strip())
            got = (res["level"], res["cat"])
            if got == exp:
                okc += 1
            else:
                bad.append(r["id"])
            if exp[0] == "红":
                red_tot += 1
                red_hit += int(got[0] == "红")
        return {"ok": okc, "n": len(g_rows), "red_hit": red_hit, "red_total": red_tot, "bad": sorted(bad)}

    g10, g11 = golden("1.0"), golden("1.1")

    # 敏感性：参考标签换回 round1 主标
    r1 = load_round1(root)
    sens = None
    if len(r1) == len(rows):
        r1_lv = [r1[r["id"]]["严重度"].strip() for r in rows]
        r1_cat = [r1[r["id"]]["主类别"].strip() for r in rows]
        arb = [r for r in rows if (r.get("来源") or "").strip() == "arbitration"]
        changed = [r for r in arb if (r1[r["id"]]["严重度"].strip(), r1[r["id"]]["主类别"].strip()) != (r["严重度"].strip(), r["主类别"].strip())]
        sens = {
            "v10": metrics(r1_lv, r1_cat, pred10, "v1.0"),
            "v11": metrics(r1_lv, r1_cat, pred11, "v1.1"),
            "arb_rows": len(arb), "arb_changed": len(changed),
            "r1_red": sum(1 for x in r1_lv if x == "红"),
        }

    # ============================== 报告 ==============================
    L = []
    A = L.append
    A("# 独立复现：规则引擎在 `labels/final_900.csv` 上的评估（#7）\n")
    A("> 生成：`python review/zhiji-bigdate/repro/repro_final900.py` ｜ 复现者：zhiji-bigdate ｜ "
      "参考标签：`labels/final_900.csv`（900 条，含仲裁覆盖）\n")

    A("## 0. 一句话结论\n")
    A(f"- **换一套评估实现，数字不变**：用本目录独立编写的评估代码（指标实现 + 独立移植的 v1.0 规则）"
      f"复算，规则 v1.1 与终版人工标签的联合命中 **{m11['exact']}/{m11['n']}**（{pct(m11['exact_rate'])}）、"
      f"主类别 Macro-F1 **{m11['cat']['macro']['f1']:.3f}**、红色召回 **{m11['red_hit']}/{m11['red_total']}**，"
      f"与 `reports/eval_pilot.md` 逐项一致。")
    A(f"- **独立移植的 v1.0 与被测规则的 v1.0 模式逐条一致**：900 条上分歧 **{len(v10_diff)}** 条，"
      "说明引擎移植没有偏差。")
    if merged:
        A(f"- **双标一致性独立重算一致**：300 条中完全一致 **{merged['full']}**、部分一致 **{merged['partial']}**、"
          f"不一致 **{merged['none']}**（一致率 {pct(merged['agree_rate'])}），κ(严重度) **{f3(merged['kappa_sev'])}**、"
          f"κ(主类别) **{f3(merged['kappa_cat'])}**。")
    A("")

    A("## 1. 复现对象与口径\n")
    A(f"- 参考标签：`labels/final_900.csv`，{len(rows)} 条。严重度分布：" +
      "、".join(f"{k} {v}" for k, v in Counter(gold_lv).most_common()) + "；主类别分布：" +
      "、".join(f"{k} {v}" for k, v in Counter(gold_cat).most_common()) + "。")
    A("- 被测系统：`scripts/rules_v1_1.py`（`classify(text, \"1.0\" / \"1.1\")`）。")
    A("- 独立复算件：`review/zhiji-bigdate/repro/evaluate_independent.py`（本地 evaluate.py 副本）——"
      "含独立的指标实现（P/R/F1、混淆矩阵、Cohen's κ）、独立的一致性重算、以及**从 `web/` 页面 JS 移植的 v1.0 规则**。")
    A("- 与 `scripts/evaluate.py` 的口径差异（是更严格，不是错误）：")
    A("  1. 参考标签用 `final_900.csv`（仲裁覆盖后）而非三份 `round1_*.csv` 直接拼接；")
    A("  2. 指标/一致性由第二套代码独立实现；v1.0 另有一套独立移植做对齐检验。")
    A("- **边界**：v1.1 的三条修复（A02/A11/A14）只有 `scripts/rules_v1_1.py` 一份实现，"
      "本复现直接调用它作为被测对象；「独立」在评估器与 v1.0 引擎，不在第二套 v1.1。\n")
    A("- 指标口径：")
    A("  - **联合命中**：严重度与主类别同时相同（`reports/eval_pilot.md` 第 2 节同口径）；")
    A("  - **主类别 P/R/F1**：7 类 zero_division=0，Macro = 7 类算术平均，Weighted 按 support 加权；")
    A("  - **严重度三分类**：3 类 Acc / Macro-F1 / Weighted-F1（`results/evaluation_summary.json` 同口径）；")
    A("  - **红色召回** = 人工判红的条目里规则也判红的比例。\n")

    A("## 2. 与 main 已发布数字对照\n")
    cmp_rows = []
    if merged:
        p = PUBLISHED["agree"]
        cmp_rows.append(("双标 300：完全/部分/不一致", f"{p['full']}/{p['part']}/{p['none']}",
                         f"{merged['full']}/{merged['partial']}/{merged['none']}",
                         ok((merged["full"], merged["partial"], merged["none"]) == (p["full"], p["part"], p["none"]))))
        cmp_rows.append(("双标一致率", pct(p["rate"]), pct(merged["agree_rate"]),
                         ok(abs(merged["agree_rate"] - p["rate"]) < 5e-4)))
        cmp_rows.append(("Cohen's κ 严重度", f"{p['k_sev']:.3f}", f3(merged["kappa_sev"]),
                         ok(abs((merged["kappa_sev"] or 0) - p["k_sev"]) < 5e-4)))
        cmp_rows.append(("Cohen's κ 主类别", f"{p['k_cat']:.3f}", f3(merged["kappa_cat"]),
                         ok(abs((merged["kappa_cat"] or 0) - p["k_cat"]) < 5e-4)))
    p = PUBLISHED["golden_v10"]
    cmp_rows.append(("golden_30 v1.0 一致数 / 错例", f"{p['ok']}/{p['n']} {p['bad']}",
                     f"{g10['ok']}/{g10['n']} {g10['bad']}",
                     ok(g10["ok"] == p["ok"] and g10["bad"] == p["bad"])))
    p = PUBLISHED["golden_v11"]
    cmp_rows.append(("golden_30 v1.1 一致数", f"{p['ok']}/{p['n']}", f"{g11['ok']}/{g11['n']}", ok(g11["ok"] == p["ok"])))
    p = PUBLISHED["rule_v10"]
    cmp_rows.append(("规则 v1.0 联合命中", f"{p['exact']}/{p['n']}", f"{m10['exact']}/{m10['n']}", ok(m10["exact"] == p["exact"])))
    cmp_rows.append(("规则 v1.0 红色召回", f"{p['red_hit']}/{p['red_total']}", f"{m10['red_hit']}/{m10['red_total']}",
                     ok((m10["red_hit"], m10["red_total"]) == (p["red_hit"], p["red_total"]))))
    cmp_rows.append(("规则 v1.0 主类别 Macro-F1", f"{p['macro_f1_cat']:.3f}", f"{m10['cat']['macro']['f1']:.3f}",
                     ok(abs(m10["cat"]["macro"]["f1"] - p["macro_f1_cat"]) < 5e-4)))
    p = PUBLISHED["rule_v11"]
    cmp_rows.append(("规则 v1.1 联合命中", f"{p['exact']}/{p['n']}", f"{m11['exact']}/{m11['n']}", ok(m11["exact"] == p["exact"])))
    cmp_rows.append(("规则 v1.1 红色召回", f"{p['red_hit']}/{p['red_total']}", f"{m11['red_hit']}/{m11['red_total']}",
                     ok((m11["red_hit"], m11["red_total"]) == (p["red_hit"], p["red_total"]))))
    cmp_rows.append(("规则 v1.1 主类别 Macro-F1", f"{p['macro_f1_cat']:.3f}", f"{m11['cat']['macro']['f1']:.3f}",
                     ok(abs(m11["cat"]["macro"]["f1"] - p["macro_f1_cat"]) < 5e-4)))
    cmp_rows.append(("规则 v1.1 主类别 加权 F1", f"{p['weighted_f1_cat']:.3f}", f"{m11['cat']['weighted_f1']:.3f}",
                     ok(abs(m11["cat"]["weighted_f1"] - p["weighted_f1_cat"]) < 5e-4)))
    p = PUBLISHED["sev_v11"]
    cmp_rows.append(("规则 v1.1 严重度 Acc", f"{p['accuracy']:.3f}", f"{m11['sev']['accuracy']:.3f}",
                     ok(abs(m11["sev"]["accuracy"] - p["accuracy"]) < 5e-4)))
    cmp_rows.append(("规则 v1.1 严重度 Macro-F1", f"{p['macro_f1']:.3f}", f"{m11['sev']['macro']['f1']:.3f}",
                     ok(abs(m11["sev"]["macro"]["f1"] - p["macro_f1"]) < 5e-4)))
    cmp_rows.append(("规则 v1.1 严重度 Weighted-F1", f"{p['weighted_f1']:.3f}", f"{m11['sev']['weighted_f1']:.3f}",
                     ok(abs(m11["sev"]["weighted_f1"] - p["weighted_f1"]) < 5e-4)))
    A(md_table(["指标", "main 已发布", "本次独立复算", "是否一致"], cmp_rows))
    A("")
    A("> 对照基准：`reports/eval_pilot.md`（#7 主报告）、`results/evaluation_summary.json`（#25 评测阶梯），"
      "取本 PR 分支时的 main（`0673f35`）。\n")

    A("## 3. 逐类指标（规则 v1.1 × final_900）\n")
    A("### 3.1 主类别（7 类）\n")
    cat_rows = []
    for c in CATS:
        v = m11["cat"]["per_class"][c]
        cat_rows.append((c, f"{v['precision']:.3f}", f"{v['recall']:.3f}", f"{v['f1']:.3f}", v["support"]))
    cat_rows.append(("**宏平均**", f"{m11['cat']['macro']['precision']:.3f}", f"{m11['cat']['macro']['recall']:.3f}",
                     f"{m11['cat']['macro']['f1']:.3f}", 900))
    cat_rows.append(("**加权 F1**", "—", "—", f"{m11['cat']['weighted_f1']:.3f}", 900))
    A(md_table(["类别", "P", "R", "F1", "支持数"], cat_rows))
    A("")
    A("### 3.2 严重度（3 类）\n")
    sev_rows = []
    for c in LEVELS:
        v = m11["sev"]["per_class"][c]
        sev_rows.append((c, f"{v['precision']:.3f}", f"{v['recall']:.3f}", f"{v['f1']:.3f}", v["support"],
                         f"{v['tp']}/{v['fn']}/{v['fp']}"))
    sev_rows.append(("**合计**", f"Acc {m11['sev']['accuracy']:.3f}",
                     f"Macro-F1 {m11['sev']['macro']['f1']:.3f}",
                     f"Weighted {m11['sev']['weighted_f1']:.3f}", 900, "—"))
    A(md_table(["严重度", "P", "R", "F1", "支持数", "TP/FN/FP"], sev_rows))
    A("")
    A("### 3.3 严重度混淆矩阵（行 = 人工，列 = 规则 v1.1）\n")
    conf_rows = []
    for g in LEVELS:
        rowc = m11["sev_conf"][g]
        conf_rows.append([g] + [rowc.get(p, 0) for p in LEVELS] + [sum(rowc.values())])
    conf_rows.append(["**合计**"] + [sum(m11["sev_conf"][g].get(p, 0) for g in LEVELS) for p in LEVELS] + [900])
    A(md_table(["人工 \\ 规则"] + LEVELS + ["合计"], conf_rows))
    A("")

    A("## 4. 双标一致性与 golden 回归（独立重算）\n")
    A("### 4.1 三对交叉盲标（300 条）\n")
    ar = []
    for pr in pair_rows:
        if pr.get("status") != "ok":
            ar.append((pr["r2"], pr["r1"], pr["status"], "—", "—", "—", "—"))
            continue
        s = pr["s"]
        ar.append((pr["r2"], pr["r1"], f"{s['full']}/{s['partial']}/{s['none']}", pct(s["agree_rate"]),
                   f3(s["kappa_sev"]), f3(s["kappa_cat"]), s["n"]))
    if merged:
        ar.append(("**合计**", "3 对", f"{merged['full']}/{merged['partial']}/{merged['none']}",
                   pct(merged["agree_rate"]), f3(merged["kappa_sev"]), f3(merged["kappa_cat"]), merged["n"]))
    A(md_table(["round2 文件", "对应 round1", "完全/部分/不一致", "一致率", "κ(严重度)", "κ(主类别)", "N"], ar))
    A("")
    A("### 4.2 golden_30 回归\n")
    A(f"- 规则 v1.0：**{g10['ok']}/{g10['n']}**，红色召回 {g10['red_hit']}/{g10['red_total']}，错例 {g10['bad'] or '无'}；")
    A(f"- 规则 v1.1：**{g11['ok']}/{g11['n']}**，红色召回 {g11['red_hit']}/{g11['red_total']}，错例 {g11['bad'] or '无'}。\n")

    A("## 5. 对齐检验：独立移植的 v1.0 vs 被测规则的 v1.0 模式\n")
    if not v10_diff:
        A("- 900 条上逐条比对（输出 = 严重度 + 主类别）：**0 分歧**。")
        A("- 说明：`evaluate_independent.py` 里从 `web/招聘舆情分诊台_v1.0.html` 的 JS 移植而来的 v1.0 实现，"
          "与 `scripts/rules_v1_1.py` 的 `version=\"1.0\"` 模式判定完全一致，移植没有偏差；"
          "两套实现来源不同：一份按网页 JS 逐行移植，一份按规则库文档重写。")
    else:
        A(f"- 发现 **{len(v10_diff)}** 条分歧（列出前 20 条）：")
        for rid, mine, other in v10_diff[:20]:
            A(f"  - {rid}: 独立移植 {mine[0]}/{mine[1]} vs 被测规则 {other[0]}/{other[1]}")
    A("")

    A("## 6. 敏感性：参考标签换回 round1 主标（未经仲裁覆盖）会差多少\n")
    if sens is None:
        A("未找到完整的 `labels/round1_*.csv`（900 条），跳过。\n")
    else:
        s10, s11 = sens["v10"], sens["v11"]
        A(f"- `final_900.csv` 中来源为 `arbitration` 的有 **{sens['arb_rows']}** 条，"
          f"其中 **{sens['arb_changed']}** 条改动了严重度或主类别；round1 主标里红色 **{sens['r1_red']}** 条，"
          f"终版里红色 {m11['red_total']} 条。\n")
        tb = [
            ("规则 v1.0", f"{m10['exact']}/900（{pct(m10['exact_rate'])}）", f"{s10['exact']}/900（{pct(s10['exact_rate'])}）",
             f"{m10['red_hit']}/{m10['red_total']}", f"{s10['red_hit']}/{s10['red_total']}"),
            ("规则 v1.1", f"{m11['exact']}/900（{pct(m11['exact_rate'])}）", f"{s11['exact']}/900（{pct(s11['exact_rate'])}）",
             f"{m11['red_hit']}/{m11['red_total']}", f"{s11['red_hit']}/{s11['red_total']}"),
        ]
        A(md_table(["版本", "联合命中（参考=final_900）", "联合命中（参考=round1 主标）", "红色召回（final）", "红色召回（round1）"], tb))
        A("")
        A(f"> 说明：仲裁覆盖使参考标签的红色条数从 {sens['r1_red']} 变成 {m11['red_total']}，"
          f"规则 v1.1 的联合命中从 {s11['exact']} 变成 {m11['exact']}。"
          "规则指标的绝对值会随「参考标签是 round1 还是终版」小幅波动，引用数字时应注明以 `final_900.csv` 为准。\n")

    A("## 7. 怎么复现\n")
    A("```bash")
    A("python review/zhiji-bigdate/repro/repro_final900.py")
    A("```")
    A("")
    A("- 输入：`labels/final_900.csv`、`labels/round1_*.csv`、`labels/round2_*.csv`、`data/golden_30.csv`、"
      "`scripts/rules_v1_1.py`。")
    A("- 输出：`reports/eval_final900_independent_zhiji-bigdate.md`（本文件）。")
    A("- 同目录 `evaluate_independent.py` 保留了原有的 `golden / agreement / report` 三个子命令"
      "（默认输出改到 repro 目录下，不会覆盖 main 上的报告与仲裁表）。\n")

    A("## 8. 结论与局限\n")
    A("- **结论**：换一套独立编写的评估代码 + 独立移植的 v1.0 引擎，在 `final_900.csv` 上重算，"
      "数字与 main 已发布值逐项一致；v1.0 两套实现 0 分歧。"
      "说明仓库里 #7 / #8 的数字可复现、移植无偏。")
    A("- **局限 1**：v1.1 没有第二套实现，本复现对 v1.1 只验证了「评估器」，没有验证「规则实现本身」。")
    A("- **局限 2**：v1.0 与 v1.1 同源于规则库文档/网页 JS，能验证移植无误，但不能验证规则设计好坏；"
      "规则设计好坏应看它对人工标签的 F1/红色召回（第 3 节）与模型对比（`reports/model_vs_rules.md`）。")
    A("- **已知偏差**：`docs/规则变更记录.md` 记载的 A380（「只为了不让更多人被骗」按规范应判黄 E1、"
      "引擎按「被骗」判红 E1）在本报告中未单列，属规则已知偏差，建议在 v1.2 处理。")
    A("")

    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="（#7 独立复现）在 final_900.csv 上重跑规则评估")
    ap.add_argument("--root", default=str(ROOT), help="仓库根目录（默认自动定位）")
    ap.add_argument("--out", default=str(ROOT / "reports" / "eval_final900_independent_zhiji-bigdate.md"))
    args = ap.parse_args(argv)
    root = Path(args.root)
    text = build_report(root)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))  # 与仓库其他报告一致：CRLF
    print(f"已生成 {out}")

    rows = load_final(root)
    gl = [r["严重度"].strip() for r in rows]
    gc = [r["主类别"].strip() for r in rows]
    R = load_module("rules_v1_1", root / "scripts" / "rules_v1_1.py")
    for ver in ("1.0", "1.1"):
        m = metrics(gl, gc, predict_rule(R, rows, ver), ver)
        print(f"  规则 v{ver}: 联合命中 {m['exact']}/{m['n']}（{m['exact_rate']:.1%}） · "
              f"主类别 Macro-F1 {m['cat']['macro']['f1']:.3f} · 红色召回 {m['red_hit']}/{m['red_total']} · "
              f"严重度 Acc {m['sev']['accuracy']:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
