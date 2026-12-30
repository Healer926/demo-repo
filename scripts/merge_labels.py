#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合并 900 条终版标签 -> labels/final_900.csv（#9 的输入）。

合并规则（口径写死，便于复现）：
1) 以各批次的 round1（主标）为基准：batch_A←round1_healer926、batch_B←round1_zhiji-bigdate、
   batch_C←round1_gefrdrfygu2026，共 900 条；
2) 若某条 round1 为空，则用该批次的交叉盲标 round2 回填；
3) 若 labels/arbitration.csv 中该 id 已有「仲裁结论」（非空），以仲裁结论覆盖。
4) 输出列：id,batch,text_masked,严重度,主类别,次类别,主体视角,备注,来源

用法：python scripts/merge_labels.py [--out labels/final_900.csv]
"""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BATCH_R1 = [("A", "round1_healer926.csv"), ("B", "round1_zhiji-bigdate.csv"), ("C", "round1_gefrdrfygu2026.csv")]


def read_csv(p):
    with io.open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_arb(p):
    """returns {id: {'严重度':..,'主类别':..}} for rows whose 仲裁结论 is filled as '红/E3' style"""
    if not p.exists():
        return {}
    out = {}
    for r in read_csv(p):
        v = (r.get("仲裁结论") or "").strip()
        if not v:
            continue
        if "/" in v:
            lv, cat = v.split("/", 1)
            out[r["id"]] = {"严重度": lv.strip(), "主类别": cat.strip()}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default=str(ROOT / "labels"))
    ap.add_argument("--out", default=str(ROOT / "labels" / "final_900.csv"))
    args = ap.parse_args()
    labels = Path(args.labels)
    arb = parse_arb(labels / "arbitration.csv")

    # 收集 round1（含为空的情况）与 round2（交叉盲标）
    r1_by_id, r2_by_id = {}, {}
    for name in [b[1] for b in BATCH_R1]:
        for r in read_csv(labels / name):
            r1_by_id[r["id"]] = r
    for p in sorted(labels.glob("round2_*.csv")):
        for r in read_csv(p):
            if r.get("严重度", "").strip():
                r2_by_id[r["id"]] = r

    rows, backfill, patched = [], 0, 0
    for batch, name in BATCH_R1:
        for r in read_csv(labels / name):
            base = r1_by_id.get(r["id"], r)
            src = name
            if not base.get("严重度", "").strip() and r["id"] in r2_by_id:
                base, src = r2_by_id[r["id"]], "round2(回填)"
                backfill += 1
            if r["id"] in arb:
                lv, cat = arb[r["id"]]["严重度"], arb[r["id"]]["主类别"]
                base = dict(base, 严重度=lv, 主类别=cat)
                src = "arbitration"
                patched += 1
            rows.append({
                "id": r["id"], "batch": batch, "text_masked": r["text_masked"],
                "严重度": base.get("严重度", ""), "主类别": base.get("主类别", ""),
                "次类别": base.get("次类别", ""), "主体视角": base.get("主体视角", ""),
                "备注": base.get("备注", ""), "来源": src,
            })

    out = Path(args.out)
    cols = ["id", "batch", "text_masked", "严重度", "主类别", "次类别", "主体视角", "备注", "来源"]
    with io.open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    missing = [r["id"] for r in rows if not r["严重度"] or not r["主类别"]]
    print(f"合并 {len(rows)} 条 -> {out}；round2 回填 {backfill} 条；仲裁覆盖 {patched} 条；缺失 {len(missing)} 条 {missing[:5]}")


if __name__ == "__main__":
    main()
