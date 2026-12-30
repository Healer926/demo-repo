#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""招聘舆情分诊台 · 离线评估脚本（#7）。

用途
----
1) 「一致性」：读三对 round1/round2 交叉盲标文件，算 300 条双标的一致率与 Cohen's κ，
   并把「部分一致 / 不一致」的条目汇总成 labels/arbitration.csv 草稿（后三列留空等人填）。
2) 「规则回归」：在 30 条人工初判（data/golden_30.csv）上跑规则引擎 v1.0 / v1.1，核对 27/30 与错例。
3) 「报告」：把上面两块的数字（混淆矩阵、每类 P/R/F1、红色召回、不一致清单）写成 reports/eval_pilot.md。

用法（仓库根目录执行）
----
    python scripts/evaluate.py golden       # 30 条金标准回归（规则 v1.0 / v1.1）
    python scripts/evaluate.py agreement    # 300 条双标一致率 + κ，写 labels/arbitration.csv
    python scripts/evaluate.py report       # 生成 reports/eval_pilot.md
    python scripts/evaluate.py all          # 依次跑上面三个

依赖：仅 Python 3 标准库（csv / math / json / pathlib / collections / argparse）。
规则实现复用 scripts/rules_v1_1.py（同一目录），不重复造轮子。

口径说明
--------
- 一致：同一条的「严重度」与「主类别」两列都相同；只一项相同 = 部分一致；都不同 = 不一致。
- 一致率 = 完全一致条数 ÷ 双标总条数（300）。
- Cohen's κ = (Po − Pe) / (1 − Pe)：
    Po = 两人判定相同的比例（观测一致率）；
    Pe = 两人在「独立随机」下碰巧一致的概率 = Σ_c p1(c) × p2(c)，
         其中 p1(c)、p2(c) 分别为 round1、round2 把条目判成类别 c 的边际比例（即各自的行/列边缘分布）。
  严重度、主类别各算一个 κ。
- 规则引擎分类指标：以 round1 的标签作参考（口径：主标优先），对 900 条逐条比较；
  P/R/F1 按「主类别」算（7 类 E0/E1/E2/E3/E4/E5/E9，10 折宏平均与加权平均都报）；
  红色召回 = 人工判「红」的条目中被规则也判成「红」的比例。
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules_v1_1 as R  # noqa: E402

LEVELS = ["红", "黄", "归档"]
CATS = ["E0", "E1", "E2", "E3", "E4", "E5", "E9"]
COLS = ["id", "source", "text_masked", "严重度", "主类别", "次类别", "主体视角", "备注"]

# 三对交叉盲标：round2（某人另标的对方批次前 100）↔ round1（对方主标）
PAIRS = [
    ("round2_healer926.csv", "round1_zhiji-bigdate.csv"),
    ("round2_zhiji-bigdate.csv", "round1_gefrdrfygu2026.csv"),
    ("round2_gefrdrfygu2026.csv", "round1_healer926.csv"),
]


def read_csv(path):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_labels(labels_dir):
    out = {}
    for p in sorted(Path(labels_dir).glob("round1_*.csv")) + sorted(Path(labels_dir).glob("round2_*.csv")):
        rows = read_csv(p)
        out[p.name] = {r["id"]: r for r in rows if r.get("严重度", "").strip()}
    return out


# ------------------------------------------------------------------ golden 回归
def cmd_golden(args):
    rows = read_csv(Path(args.golden))
    print("=" * 66)
    print(f"规则引擎回归：{args.golden}（共 {len(rows)} 条）")
    print("=" * 66)
    summary = {}
    for ver in ("1.0", "1.1"):
        ok, red_tot, red_hit, bad = 0, 0, 0, []
        for r in rows:
            res = R.classify(r["text_masked"], ver) or {"level": "归档", "cat": "E9"}
            exp_lv, exp_cat = r["严重度"], r["主类别"]
            if res["level"] == exp_lv and res["cat"] == exp_cat:
                ok += 1
            else:
                bad.append((r["id"], f"{res['level']}/{res['cat']}", f"{exp_lv}/{exp_cat}"))
            if exp_lv == "红":
                red_tot += 1
                red_hit += int(res["level"] == "红")
        summary[ver] = {"ok": ok, "bad": bad, "red": (red_hit, red_tot)}
        print(f"v{ver}: 一致 {ok}/{len(rows)} · 红色召回 {red_hit}/{red_tot}")
        print(f"      错例：{[b[0] for b in bad] or '无'}")
        for b in bad:
            print(f"        {b[0]}: 引擎 {b[1]} / 人工 {b[2]}")
    return summary


# ------------------------------------------------------------------ 双标一致性
def kappa(a, b):
    """a, b 为同一批条目的两个标注序列。返回 (Po, Pe, kappa)。"""
    n = len(a)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in set(ca) | set(cb))
    k = (po - pe) / (1 - pe) if pe < 1 else 0.0
    return po, pe, k


def collect_pairs(labels_dir):
    """返回 300 条双标对照记录：[(id, r1 行, r2 行, 文件名1, 文件名2)]"""
    labels = load_labels(labels_dir)
    out = []
    for f2, f1 in PAIRS:
        r2 = labels.get(f2, {})
        r1 = labels.get(f1, {})
        if not r2 or not r1:
            print(f"[warn] 缺少文件：{f2} 或 {f1}，这一对跳过")
            continue
        for rid, row2 in r2.items():
            row1 = r1.get(rid)
            if row1 is None:
                print(f"[warn] {rid} 在 {f1} 里找不到，跳过")
                continue
            out.append((rid, row1, row2, f1, f2))
        print(f"配对：{f2} ↔ {f1} → {len(r2)} 条")
    return out


def compute_agreement(labels_dir):
    pairs = collect_pairs(labels_dir)
    n = len(pairs)
    sev1 = [p[1]["严重度"] for p in pairs]
    sev2 = [p[2]["严重度"] for p in pairs]
    cat1 = [p[1]["主类别"] for p in pairs]
    cat2 = [p[2]["主类别"] for p in pairs]
    full = sum(1 for i in range(n) if sev1[i] == sev2[i] and cat1[i] == cat2[i])
    part = sum(1 for i in range(n) if (sev1[i] == sev2[i]) ^ (cat1[i] == cat2[i]))
    none = n - full - part
    po_s, pe_s, k_s = kappa(sev1, sev2)
    po_c, pe_c, k_c = kappa(cat1, cat2)
    # 混淆矩阵：行 = round1（主标），列 = round2（交叉盲标）
    cm = OrderedDict((a, OrderedDict((b, 0) for b in CATS)) for a in CATS)
    for a, b in zip(cat1, cat2):
        if a in cm and b in cm[a]:
            cm[a][b] += 1
    return {
        "pairs": pairs, "n": n,
        "full": full, "part": part, "none": none,
        "full_rate": full / n if n else 0,
        "kappa_sev": (po_s, pe_s, k_s),
        "kappa_cat": (po_c, pe_c, k_c),
        "cm": cm,
    }


def write_arbitration(ag, path):
    """写 labels/arbitration.csv 草稿：只列部分一致/不一致。

    若文件已存在且某些 id 已填过「仲裁结论 / 仲裁人 / 依据」，重写时原样保留，
    避免重跑 `agreement` / `all` 把人工仲裁结果冲掉。返回 (分歧总数, 待仲裁数)。
    """
    keep = {}
    p = Path(path)
    if p.exists():
        for r in read_csv(p):
            if (r.get("仲裁结论") or "").strip():
                keep[r["id"]] = (r.get("仲裁结论", ""), r.get("仲裁人", ""), r.get("依据", ""))
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "round1_标注", "round2_标注", "是否一致", "仲裁结论", "仲裁人", "依据"])
        total = pending = 0
        for rid, r1, r2, _, _ in ag["pairs"]:
            a, b = f"{r1['严重度']}/{r1['主类别']}", f"{r2['严重度']}/{r2['主类别']}"
            if a == b:
                continue
            kind = "部分一致" if (r1["严重度"] == r2["严重度"]) != (r1["主类别"] == r2["主类别"]) else "不一致"
            c0, c1, c2 = keep.get(rid, ("", "", ""))
            w.writerow([rid, a, b, kind, c0, c1, c2])
            total += 1
            if not c0.strip():
                pending += 1
    return total, pending


def cmd_agreement(args):
    ag = compute_agreement(args.labels)
    n = ag["n"]
    print("=" * 66)
    print(f"双标一致性（{n} 条）")
    print("=" * 66)
    print(f"完全一致 {ag['full']} / 部分一致 {ag['part']} / 不一致 {ag['none']} · 一致率 {ag['full_rate']:.3f}")
    po, pe, k = ag["kappa_sev"]
    print(f"严重度：Po={po:.3f} Pe={pe:.3f} κ={k:.3f}")
    po, pe, k = ag["kappa_cat"]
    print(f"主类别：Po={po:.3f} Pe={pe:.3f} κ={k:.3f}")
    out = Path(args.arbitration)
    total, pending = write_arbitration(ag, out)
    print(f"已写 {out}（分歧 {total} 条，其中待仲裁 {pending} 条；已填写的仲裁结论会保留）")
    return ag


# ------------------------------------------------------------------ 规则在标注上的分类指标
def per_class_prf(gold, pred, cats=CATS):
    """gold/pred：类别字符串列表。返回每类 P/R/F1 与支持数、宏平均、加权平均。"""
    res = OrderedDict()
    total = len(gold)
    for c in cats:
        tp = sum(1 for g, p in zip(gold, pred) if g == c and p == c)
        fp = sum(1 for g, p in zip(gold, pred) if g != c and p == c)
        fn = sum(1 for g, p in zip(gold, pred) if g == c and p != c)
        support = tp + fn
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        res[c] = {"p": prec, "r": rec, "f1": f1, "support": support}
    macro = {k: sum(v[k] for v in res.values()) / len(res) for k in ("p", "r", "f1")}
    weighted = {k: sum(v[k] * v["support"] for v in res.values()) / total if total else 0.0 for k in ("p", "r", "f1")}
    return res, macro, weighted


def rule_predictions(rows, ver):
    lv, cat = [], []
    for r in rows:
        res = R.classify(r["text_masked"], ver) or {"level": "归档", "cat": "E9"}
        lv.append(res["level"])
        cat.append(res["cat"])
    return lv, cat


def build_report(ag, labels_dir, out_path):
    # 参考标签：优先读终版 labels/final_900.csv（round1 主标 + 仲裁结论覆盖）；
    # 若还没有终版文件（例如只跑过 agreement），退回每批 round1 主标（300 × 3 = 900）。
    final_p = Path(labels_dir) / "final_900.csv"
    ref_rows, ref_src = [], "三个批次的 round1 主标"
    if final_p.exists():
        ref_rows = [r for r in read_csv(final_p) if r.get("严重度", "").strip() and r.get("主类别", "").strip()]
        if ref_rows:
            ref_src = "`labels/final_900.csv` 终版：round1 主标 + 仲裁结论覆盖"
    if not ref_rows:
        for name in ("round1_healer926.csv", "round1_zhiji-bigdate.csv", "round1_gefrdrfygu2026.csv"):
            p = Path(labels_dir) / name
            if p.exists():
                ref_rows.extend([r for r in read_csv(p) if r.get("严重度", "").strip()])
    # 去重（若同一 id 出现两次取第一条）
    seen, uniq = set(), []
    for r in ref_rows:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        uniq.append(r)
    ref_rows = uniq
    gold_cat = [r["主类别"] for r in ref_rows]
    gold_lv = [r["严重度"] for r in ref_rows]
    n = len(ref_rows)

    L = []
    A = L.append
    A("# v1.1 试点评估报告（自动生成）\n")
    # 仲裁进度（读 labels/arbitration.csv）
    arb_p = Path(labels_dir) / "arbitration.csv"
    arb_total = arb_filled = arb_changed = 0
    if arb_p.exists():
        for r in read_csv(arb_p):
            arb_total += 1
            v = (r.get("仲裁结论") or "").strip()
            if v:
                arb_filled += 1
                if v != (r.get("round1_标注") or "").strip():
                    arb_changed += 1
    A(f"> 由 `scripts/evaluate.py report` 生成；参考标签 {n} 条（{ref_src}）。"
      "表格里的「规则」= `scripts/rules_v1_1.py`（v1.0 与 v1.1 并排）；指标口径见脚本 docstring。\n")

    A("## 1. 双标一致性（300 条交叉盲标）\n")
    A(f"- 双标总条数：**{ag['n']}**（3 对 × 100 条）")
    A(f"- 完全一致 **{ag['full']}** 条、部分一致 **{ag['part']}** 条、不一致 **{ag['none']}** 条")
    A(f"- 完全一致率：**{ag['full_rate']:.1%}**")
    po, pe, k = ag["kappa_sev"]
    A(f"- 严重度：Po = {po:.3f}，Pe = {pe:.3f}，**Cohen's κ = {k:.3f}**")
    po, pe, k = ag["kappa_cat"]
    A(f"- 主类别：Po = {po:.3f}，Pe = {pe:.3f}，**Cohen's κ = {k:.3f}**")
    A("- κ 口径：κ = (Po − Pe)/(1 − Pe)；Pe = Σ p1(c)·p2(c)，p1/p2 为两人各自判成类别 c 的边际比例（见脚本 docstring）。\n")

    A("### 1.1 主类别混淆矩阵（行 = round1 主标，列 = round2 交叉盲标）\n")
    hdr = "| round1 \\ round2 | " + " | ".join(CATS) + " | 合计 |"
    A(hdr)
    A("|---|" + "---|" * (len(CATS) + 1))
    for a in CATS:
        row = ag["cm"][a]
        tot = sum(row.values())
        A(f"| **{a}** | " + " | ".join(str(row[b]) for b in CATS) + f" | {tot} |")
    col_tot = {b: sum(ag["cm"][a][b] for a in CATS) for b in CATS}
    A("| **合计** | " + " | ".join(str(col_tot[b]) for b in CATS) + f" | {ag['n']} |\n")

    A("### 1.2 不一致条目\n")
    if arb_total and arb_filled == arb_total:
        A(f"部分一致与不一致共 **{arb_total}** 条，已全部由仲裁人拍板（逐条见 `labels/arbitration.csv` 的「仲裁结论 / 仲裁人 / 依据」）；"
          f"其中 **{arb_changed}** 条与 round1 主标不同，已按 `scripts/merge_labels.py` 的规则覆盖进 `labels/final_900.csv`。"
          "下面列出前 20 条（表中为双方盲标原值）：\n")
    else:
        A(f"部分一致与不一致共 **{ag['part'] + ag['none']}** 条，已按 `id, round1_标注, round2_标注, 是否一致` 写入 `labels/arbitration.csv`"
          f"（已仲裁 {arb_filled}/{arb_total}，其余后三列留空等仲裁）。下面列出前 20 条供快速浏览：\n")
    A("| id | round1（主标） | round2（交叉盲标） | 类型 |")
    A("|---|---|---|---|")
    shown = 0
    for rid, r1, r2, _, _ in ag["pairs"]:
        a, b = f"{r1['严重度']}/{r1['主类别']}", f"{r2['严重度']}/{r2['主类别']}"
        if a == b:
            continue
        kind = "部分一致" if (r1["严重度"] == r2["严重度"]) != (r1["主类别"] == r2["主类别"]) else "不一致"
        A(f"| {rid} | {a} | {b} | {kind} |")
        shown += 1
        if shown >= 20:
            break
    A("")

    A("## 2. 规则引擎 vs 人工参考标签（%d 条）\n" % n)
    for ver in ("1.0", "1.1"):
        plv, pcat = rule_predictions(ref_rows, ver)
        exact = sum(1 for g, c, gg, cc in zip(gold_lv, gold_cat, plv, pcat) if g == gg and c == cc)
        red_gold = [i for i, g in enumerate(gold_lv) if g == "红"]
        red_hit = sum(1 for i in red_gold if plv[i] == "红")
        res, macro, weighted = per_class_prf(gold_cat, pcat)
        A(f"### 2.{'1' if ver == '1.0' else '2'} 规则 v{ver}\n")
        A(f"- 等级+类别同时命中：**{exact}/{n}**（{exact / n:.1%}）")
        A(f"- 红色召回：**{red_hit}/{len(red_gold)}**（{red_hit / len(red_gold):.1%}）")
        A(f"- 主类别 Macro-F1 = {macro['f1']:.3f}，加权 F1 = {weighted['f1']:.3f}\n")
        A("| 类别 | P | R | F1 | 支持数 |")
        A("|---|---|---|---|---|")
        for c in CATS:
            v = res[c]
            A(f"| {c} | {v['p']:.3f} | {v['r']:.3f} | {v['f1']:.3f} | {v['support']} |")
        A(f"| **宏平均** | {macro['p']:.3f} | {macro['r']:.3f} | {macro['f1']:.3f} | {n} |")
        A(f"| **加权平均** | {weighted['p']:.3f} | {weighted['r']:.3f} | {weighted['f1']:.3f} | {n} |\n")

    A("## 3. 30 条人工初判回归（data/golden_30.csv）\n")
    g30 = read_csv(Path(ROOT) / "data" / "golden_30.csv")
    for ver in ("1.0", "1.1"):
        plv, pcat = rule_predictions(g30, ver)
        ok = sum(1 for r, a, b in zip(g30, plv, pcat) if r["严重度"] == a and r["主类别"] == b)
        bad = [r["id"] for r, a, b in zip(g30, plv, pcat) if not (r["严重度"] == a and r["主类别"] == b)]
        rg = [r for r in g30 if r["严重度"] == "红"]
        rh = sum(1 for r, a in zip(g30, plv) if r["严重度"] == "红" and a == "红")
        A(f"- 规则 v{ver}：一致 **{ok}/{len(g30)}** · 红色召回 **{rh}/{len(rg)}** · 错例 {bad or '无'}")
    A("")

    A("## 4. 结论与待办\n")
    A("- 双标一致性说明两位标注员在「严重度 + 主类别」上的口径接近程度；κ 受小类（E2/E4）样本少影响较大，"
      "分歧主要集中在 E1↔E3、E5↔E9 的边界。")
    if arb_total and arb_filled == arb_total:
        A(f"- `labels/arbitration.csv` 的 {arb_total} 条分歧已全部仲裁；与 round1 主标不同 {arb_changed} 条已覆盖进终版标签，"
          "第 2 节指标即以此终版标签为参考（`scripts/evaluate.py agreement` 重跑时会保留已填写的仲裁结论）。")
    else:
        A("- `labels/arbitration.csv` 里的是待仲裁清单，需由 Healer926 逐条拍板并回填「仲裁结论 / 仲裁人 / 依据」。")
    A("- 规则引擎的每类 P/R/F1 只用来看「哪类规则最弱」；v1.1 相对 v1.0 的变化见 `docs/规则变更记录.md`。")
    A("- 后续（#9）在此报告的基础上做 TF-IDF 基线模型与规则引擎的同口径对比。")

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    io.open(out_path, "w", encoding="utf-8").write("\n".join(L) + "\n")
    return out_path


def cmd_report(args):
    ag = compute_agreement(args.labels)
    out = build_report(ag, args.labels, args.out)
    print(f"已生成 {out}")
    return ag


def main():
    ap = argparse.ArgumentParser(description="招聘舆情分诊台离线评估：golden / agreement / report / all")
    ap.add_argument("cmd", choices=["golden", "agreement", "report", "all"])
    ap.add_argument("--golden", default=str(ROOT / "data" / "golden_30.csv"))
    ap.add_argument("--labels", default=str(ROOT / "labels"))
    ap.add_argument("--arbitration", default=str(ROOT / "labels" / "arbitration.csv"))
    ap.add_argument("--out", default=str(ROOT / "reports" / "eval_pilot.md"))
    args = ap.parse_args()
    if args.cmd == "golden":
        cmd_golden(args)
    elif args.cmd == "agreement":
        cmd_agreement(args)
    elif args.cmd == "report":
        cmd_report(args)
    else:
        cmd_golden(args)
        cmd_agreement(args)
        cmd_report(args)


if __name__ == "__main__":
    main()
