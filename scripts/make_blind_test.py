#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
20 条盲测：抽样 + 生成盲测表 + 生成 HTML 盲测工具。
- 从 900 条中用固定随机种子抽 20 条匿名样本（去掉 id/标签，只留文本）。
- 盲测表要求：先纯人工独立判断（写耗时），再看模型建议（规则 v1.1 作为可用模型）重判。
- 本脚本只负责生成空白盲测表与 HTML 工具，不填任何答案——填写必须由人完成。
"""
import csv, json, random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "final_900.csv"
AUD = ROOT / "audit"
SEED = 20261230
N = 20

rows = list(csv.DictReader(open(DATA, encoding="utf-8-sig")))
rows = [r for r in rows if r["严重度"] in ("红", "黄", "归档") and r["text_masked"].strip()]
random.seed(SEED)
# 分层抽样：按严重度比例抽（红 43/900≈4.8% → 1 条；黄 388/900≈43% → 9 条；归档 469/900≈52% → 10 条）
from collections import defaultdict
by = defaultdict(list)
for r in rows:
    by[r["严重度"]].append(r)
quota = {"红": 1, "黄": 9, "归档": 10}
sample = []
for lv, q in quota.items():
    pool = sorted(by[lv], key=lambda r: r["id"])
    sample += random.sample(pool, q)
random.shuffle(sample)

# 输出匿名盲测表（不含真实标签、不含 id 原文；保留匿名编号 B01..B20 与映射文件仅本地保存）
AUD.mkdir(exist_ok=True)
blind = []
mapping = []
for i, r in enumerate(sample, 1):
    blind.append({"匿名编号": f"B{i:02d}", "文本": r["text_masked"]})
    mapping.append({"匿名编号": f"B{i:02d}", "id": r["id"], "真实严重度": r["严重度"], "真实主类别": r["主类别"]})

with open(AUD / "盲测样本_20条_匿名.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["匿名编号", "文本"])
    w.writeheader(); w.writerows(blind)
with open(AUD / "盲测样本_mapping_勿泄露.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["匿名编号", "id", "真实严重度", "真实主类别"])
    w.writeheader(); w.writerows(mapping)
with open(AUD / "盲测样本_mapping_勿泄露.json", "w", encoding="utf-8") as f:
    json.dump({"seed": SEED, "quota": quota, "items": mapping}, f, ensure_ascii=False, indent=2)

# 规则模型建议（v1.1）——仅用于第二阶段「看模型建议」；写入单独文件，第一阶段不可见
import sys
sys.path.insert(0, str(ROOT / "scripts"))
import rules_v1_1 as R
sug = []
for b in blind:
    res = R.classify(b["文本"], "1.1")
    sug.append({"匿名编号": b["匿名编号"], "模型建议严重度": res["level"], "模型建议主类别": res["cat"]})
with open(AUD / "盲测样本_模型建议_第二阶段用.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["匿名编号", "模型建议严重度", "模型建议主类别"])
    w.writeheader(); w.writerows(sug)

print("抽样完成：", len(blind), "条；配额", quota)
print("样本映射（勿对外）：", [(m["匿名编号"], m["id"], m["真实严重度"]) for m in mapping])
