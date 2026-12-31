# -*- coding: utf-8 -*-
"""复算 review/zhiji-bigdate 本人盲标 vs main 代标版 的对照统计（仅标准库）。

用法（在仓库根目录）：
    python review/zhiji-bigdate/compare.py
"""
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

PAIRS = [
    ("batch_B（round1，300 条）", "round1_zhiji-bigdate.csv", 300),
    ("batch_C 前 100 条（round2）", "round2_zhiji-bigdate.csv", 100),
]


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def kappa(a, b):
    n = len(a)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[k] / n) * (cb.get(k, 0) / n) for k in set(ca) | set(cb))
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def main():
    for title, fn, n in PAIRS:
        mine = read_csv(HERE / fn)[:n]
        proxy = read_csv(ROOT / "labels" / fn)[:n]
        assert len(mine) == len(proxy) == n, f"{fn} 行数不一致"
        assert all(a["id"] == b["id"] and a["text_masked"] == b["text_masked"] for a, b in zip(mine, proxy)), \
            f"{fn} 的 id/text_masked 与 main 不一致"

        sev_ok = sum(1 for a, b in zip(mine, proxy) if a["严重度"] == b["严重度"])
        cat_ok = sum(1 for a, b in zip(mine, proxy) if a["主类别"] == b["主类别"])
        both_ok = sum(1 for a, b in zip(mine, proxy) if a["严重度"] == b["严重度"] and a["主类别"] == b["主类别"])
        diff = n - both_ok
        print(f"## {title}")
        print(f"  对比 {n} 条；完全一致 {both_ok}（{both_ok / n * 100:.1f}%）；有分歧 {diff}（{diff / n * 100:.1f}%）")
        print(f"  严重度一致 {sev_ok}/{n}（{sev_ok / n * 100:.1f}%），κ={kappa([a['严重度'] for a in mine], [b['严重度'] for b in proxy]):.3f}")
        print(f"  主类别一致 {cat_ok}/{n}（{cat_ok / n * 100:.1f}%），κ={kappa([a['主类别'] for a in mine], [b['主类别'] for b in proxy]):.3f}")


if __name__ == "__main__":
    main()
