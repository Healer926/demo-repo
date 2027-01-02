#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""招聘舆情分诊台 · 离线评估脚本（Issue #7）——**独立复现副本**。

本文件是 zhiji-bigdate 本地版本的逐字副本（规则 v1.0/v1.1 由网页 JS 移植，自带实现、
不依赖 scripts/rules_v1_1.py），仅改动两处：ROOT 路径层级、以及默认输出路径改到
repro 目录下，避免误覆盖 main 上已发布的 reports/eval_pilot.md 与 labels/arbitration.csv。
完整复现请运行同目录的 repro_final900.py（参考标签用 labels/final_900.csv）。

原说明如下：


一句话用途
    用同一套指标回答三件事：规则引擎 v1.0 在 golden_30 上是否仍是 27/30；
    双人盲标的一致率与 Cohen's κ 是多少；规则预测相对人工盲标的每类 P/R/F1 与红色召回是多少。

运行命令（在仓库根目录）
    python scripts/evaluate.py golden      # 规则引擎 v1.0 跑 golden_30 回归：一致数 / 红色召回 / 错例 id
    python scripts/evaluate.py agreement   # 读三对 round1/round2，算一致率与 κ，写 labels/arbitration.csv 草稿
    python scripts/evaluate.py report      # 生成 reports/eval_pilot.md：混淆矩阵、每类 P/R/F1、红色召回、分歧清单

输入
    data/golden_30.csv                    30 条人工初判（金标准，用于规则回归）
    labels/round1_<user>.csv              各批次 300 条主标（人工盲标，用于分类指标）
    labels/round2_<user>.csv              交叉盲标前 100 条（与另一人的 round1 配对算一致性）
    三对配对关系（round2 的 100 条 ↔ 另一人 round1 的同 100 条）：
        round2_healer926.csv  ↔ round1_zhiji-bigdate.csv
        round2_zhiji-bigdate.csv ↔ round1_gefrdrfygu2026.csv
        round2_gefrdrfygu2026.csv ↔ round1_healer926.csv
    （缺哪个文件就跳过对应配对并在输出里标「待交付」，不报错）

输出
    golden    仅打印到终端；复现 27/30、错例 A02/A11/A14、红色召回 6/6 时返回码 0，否则 1
    agreement 打印 + 覆盖写 labels/arbitration.csv（列：id,round1_标注,round2_标注,是否一致,仲裁结论,仲裁人,依据；后三列留空）
    report    打印摘要 + 写 reports/eval_pilot.md

规则引擎
    本文件内置规则引擎 v1.0 的 Python 移植（对应 web/招聘舆情分诊台_v1.0.html 的 classify() 与
    docs/规则库_v1.0.md，逐条同构）。若同目录存在 #8 交付的 scripts/rules_v1_1.py，会额外用它的
    v1.1 实现并列对比；没有也不影响 v1.0 的回归和一致率计算。

口径（写进报告）
    完全一致 = 严重度与主类别都相同；部分一致 = 只一项相同；不一致 = 都不同。
    一致率 = 完全一致条数 ÷ 双标总条数。
    Cohen's κ = (Po − Pe) / (1 − Pe)；Po = 两人标得相同的比例；
      Pe = Σ_k p1(k)·p2(k)，p1(k)/p2(k) 为两方各自把样本标成 k 类的边际占比（严重度、主类别各算一个 κ）。
    分类指标：以 round1 人工盲标为 gold、规则输出为 prediction；每类 P/R/F1 对 7 个主类别计算
      （未出现的类按 0 计，zero_division=0 口径）；macro = 7 类算术平均；weighted = 按 support 加权。
    红色召回 = 人工判「红」的条目里，规则也判「红」的比例。

依赖：仅 Python 3 标准库（csv / re / argparse / pathlib / collections / datetime）。
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import sys
from collections import Counter, OrderedDict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # review/zhiji-bigdate/repro/ → 仓库根目录
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

# 可选的规则 v1.1 实现（#8 交付后自动启用；缺失不影响 v1.0）
try:  # pragma: no cover - 依赖仓库内文件是否存在
    import rules_v1_1 as _RULES_V11  # type: ignore
except Exception:  # noqa: BLE001
    _RULES_V11 = None

# ============================================================================
# 一、规则引擎 v1.0 的 Python 移植
#     与 web/招聘舆情分诊台_v1.0.html 第 268–346 行、docs/规则库_v1.0.md 逐条同构
# ============================================================================
CATS = OrderedDict([
    ("E2", {"name": "招转培与收费", "kw": ["培训费", "培训贷", "培训协议", "押金", "保证金", "先交钱", "交钱", "要交", "扫码支付",
                                        "分期贷款", "贷款", "分期", "办证", "办理证件", "证件费", "体检费", "服装费", "入职费",
                                        "车费", "报销", "招转培"]}),
    ("E4", {"name": "隐私与安全", "kw": ["泄露", "屏蔽", "前公司", "被看到", "还能看到", "骚扰", "隐私"]}),
    ("E1", {"name": "虚假招聘与岗位不实", "kw": ["虚假", "假招聘", "挂羊头", "名不副实", "不招人", "僵尸岗", "僵尸", "幌子", "中介",
                                            "人机", "刷kpi", "与实际不符", "虚拟招聘", "跑十几公里", "转厂", "原厂区", "水分", "骗人"]}),
    ("E3", {"name": "平台规则与付费争议", "kw": ["涨价", "乱涨", "乱收费", "退款", "退费", "封号", "封禁", "封了", "会员", "套餐",
                                            "道具", "沟通钥匙", "曝光", "算法", "推荐", "充值", "续费", "购买", "缴费", "缴纳",
                                            "下架", "拉黑"]}),
    ("E5", {"name": "服务体验与沟通", "kw": ["已读不回", "不回复", "没回复", "没有任何回复", "没人看", "没人回", "石沉大海", "无视",
                                        "不理", "态度", "不回消息", "杳无音讯"]}),
    ("E0", {"name": "正面 / 中性 / 建议", "kw": ["最好", "很好", "不错", "好评", "喜欢", "方便", "点赞", "谢谢", "祝", "建议",
                                             "希望", "能不能", "给力", "爱上", "客气"]}),
    ("E9", {"name": "噪声", "kw": []}),
])
ORDER = ["E2", "E4", "E1", "E3", "E5"]
CATS_MAIN = ["E0", "E1", "E2", "E3", "E4", "E5", "E9"]
LEVELS = ["红", "黄", "归档"]

RED_E1 = re.compile(r"受骗|上当|被骗|骗钱|诈骗|骗了")
ZH = ["续费", "套餐", "沟通钥匙", "封号", "封禁", "我司", "我们公司", "发布职位", "企业", "招聘者", "账号", "充钱", "购买",
      "本店", "店里", "招聘包月", "道具"]
QZ = ["应聘", "面试", "投递", "简历", "求职", "找工作", "入职", "让我", "通知我", "寻找职位", "招聘信息"]
PRICE_RE = re.compile(r"(\d{2,4})\D{0,14}(\d{2,4})")
PRICE_CTX = re.compile(r"岗位|套餐|会员|元|块")
IRONY_RE = re.compile(r"五星好评")
IRONY_INSTALLMENT_RE = re.compile(r"(分|共)\s*[0-9一二三四五六七八九十]+\s*期")


def _js_len(t: str) -> int:
    """JS 的 String.length 按 UTF-16 码元计数（emoji 记 2），这里保持一致以复现「t.length < 5」特判。"""
    return len(t.encode("utf-16-le")) // 2


def _pack(level: str, cat: str, hit_words: list[str], persp: str, conf: float) -> dict:
    return {"level": level, "cat": cat, "name": CATS[cat]["name"], "persp": persp,
            "hit_words": list(dict.fromkeys(hit_words)), "conf": round(conf, 2)}


def classify_v1_0(raw: str):
    """规则引擎 v1.0：与页面 classify(raw) 同构；空文本返回 None。"""
    t = (raw or "").strip()
    if not t:
        return None
    low = t.lower()
    hits = {c: [k for k in spec["kw"] if k.lower() in low] for c, spec in CATS.items()}
    hit_words = [w for c in CATS for w in hits[c]]
    # 价格变体：形如“398三个岗位……518两个岗位”
    if PRICE_RE.search(t) and PRICE_CTX.search(t):
        hits["E3"].append("价格数字变化")

    pos = len(hits["E0"])
    persp = "招聘者" if any(k in t for k in ZH) else ("求职者" if any(k in t for k in QZ) else "不确定")

    # 反讽特判
    if IRONY_RE.search(t) and IRONY_INSTALLMENT_RE.search(t):
        return _pack("归档", "E9", ["五星好评 + 分期"], persp, 0.62)
    # 过短特判（与页面一致：按 JS length < 5）
    if _js_len(t) < 5:
        return _pack("归档", "E9", hit_words, persp, 0.4)

    cat = None
    for c in ORDER:
        if hits.get(c):
            cat = c
            break

    if cat is None:
        if pos >= 1:
            return _pack("归档", "E0", hits["E0"], persp, 0.6 + 0.04 * pos)
        return _pack("归档", "E9", [], persp, 0.35)
    if cat == "E5" and pos >= 2:
        return _pack("归档", "E0", hits["E0"], persp, 0.55 + 0.04 * pos)

    if cat == "E2":
        level = "红"
    elif cat == "E4":
        level = "红"
    elif cat == "E1":
        level = "红" if RED_E1.search(t) else "黄"
    else:  # E3 / E5
        level = "黄"

    conf = min(0.95, 0.55 + 0.045 * len(hit_words) + (0.03 if level == "红" else 0))
    return _pack(level, cat, hit_words, persp, conf)


def classify_v1_1(raw: str):
    """规则引擎 v1.1（若 scripts/rules_v1_1.py 存在则调用，否则返回 None）。"""
    if _RULES_V11 is None:
        return None
    r = _RULES_V11.classify(raw, "1.1")
    if r is None:
        return None
    return {"level": r["level"], "cat": r["cat"], "name": r.get("name", ""), "persp": r.get("persp", ""),
            "hit_words": r.get("hitWords", []), "conf": r.get("conf")}


def classify(version: str, raw: str):
    if version == "1.0":
        return classify_v1_0(raw)
    if version == "1.1":
        return classify_v1_1(raw)
    raise ValueError(f"unknown rules version: {version}")


def available_rule_versions():
    vers = ["1.0"]
    if _RULES_V11 is not None:
        vers.append("1.1")
    return vers


# ============================================================================
# 二、通用读取与指标
# ============================================================================
def read_csv(path: Path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def label(row: dict):
    """取一行的 (严重度, 主类别)，空值返回 (None, None)。"""
    return (row.get("严重度", "").strip() or None, row.get("主类别", "").strip() or None)


def safe_div(a: float, b: float) -> float:
    return a / b if b else 0.0


def prf_per_class(gold: list[str], pred: list[str], classes=CATS_MAIN):
    """每类 P/R/F1 + support（zero_division=0）。"""
    out = OrderedDict()
    n = len(gold)
    for c in classes:
        tp = sum(1 for g, p in zip(gold, pred) if g == c and p == c)
        fp = sum(1 for g, p in zip(gold, pred) if g != c and p == c)
        fn = sum(1 for g, p in zip(gold, pred) if g == c and p != c)
        support = sum(1 for g in gold if g == c)
        prec = safe_div(tp, tp + fp)
        rec = safe_div(tp, tp + fn)
        f1 = safe_div(2 * prec * rec, prec + rec)
        out[c] = {"tp": tp, "fp": fp, "fn": fn, "support": support, "precision": prec, "recall": rec, "f1": f1}
    macro = {
        "precision": sum(v["precision"] for v in out.values()) / len(out),
        "recall": sum(v["recall"] for v in out.values()) / len(out),
        "f1": sum(v["f1"] for v in out.values()) / len(out),
    }
    total_support = sum(v["support"] for v in out.values())
    weighted_f1 = sum(v["f1"] * v["support"] for v in out.values()) / total_support if total_support else 0.0
    acc = safe_div(sum(1 for g, p in zip(gold, pred) if g == p), n)
    return {"per_class": out, "macro": macro, "weighted_f1": weighted_f1, "accuracy": acc, "n": n}


def confusion(gold: list[str], pred: list[str], classes=CATS_MAIN):
    m = OrderedDict((g, Counter()) for g in classes)
    for g, p in zip(gold, pred):
        m[g][p] += 1
    return m


def cohen_kappa(a: list[str], b: list[str]):
    """返回 (kappa, Po, Pe)；Pe==1 时 kappa 为 None（不可定义）。"""
    n = len(a)
    if n == 0:
        return None, None, None
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    vals = sorted(set(a) | set(b))
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[v] / n) * (cb[v] / n) for v in vals)
    if pe >= 1.0:
        return None, po, pe
    return (po - pe) / (1 - pe), po, pe


def fmt(x, nd=3):
    if x is None:
        return "不可定义"
    if isinstance(x, float):
        if math.isnan(x):
            return "—"
        return f"{x:.{nd}f}"
    return str(x)


def pct(x, nd=1):
    if x is None:
        return "—"
    return f"{x * 100:.{nd}f}%"


# ============================================================================
# 三、golden：规则引擎 v1.0 复现 27/30
# ============================================================================
EXPECTED_OK = 27
EXPECTED_BAD = {"A02", "A11", "A14"}


def golden_eval(golden_path: Path, version: str):
    rows = read_csv(golden_path)
    ok, red_total, red_hit = 0, 0, 0
    bad = []
    for r in rows:
        res = classify(version, r["text_masked"])
        exp_lv, exp_cat = r["严重度"].strip(), r["主类别"].strip()
        got_lv, got_cat = (res["level"], res["cat"]) if res else ("归档", "E9")
        if (got_lv, got_cat) == (exp_lv, exp_cat):
            ok += 1
        else:
            bad.append({"id": r["id"], "text": r["text_masked"], "exp": f"{exp_lv}/{exp_cat}", "got": f"{got_lv}/{got_cat}"})
        if exp_lv == "红":
            red_total += 1
            red_hit += int(got_lv == "红")
    return {"n": len(rows), "ok": ok, "red_total": red_total, "red_hit": red_hit, "bad": bad, "version": version}


def cmd_golden(args) -> int:
    golden = Path(args.golden)
    print(f"== 规则引擎 × golden_30 回归（{golden}）==")
    res = golden_eval(golden, "1.0")
    print(f"[规则 v1.0] 一致 {res['ok']}/{res['n']} · 红色召回 {res['red_hit']}/{res['red_total']} · 错例 id: "
          f"{sorted(b['id'] for b in res['bad']) or '无'}")
    for b in res["bad"]:
        print(f"    - {b['id']}: 规则 {b['got']} ≠ 人工 {b['exp']} | {b['text'][:48]}")

    pass_ok = (res["ok"] == EXPECTED_OK and {b["id"] for b in res["bad"]} == EXPECTED_BAD
               and res["red_hit"] == res["red_total"] == 6)
    if pass_ok:
        print("[PASS] 与 v1.0 基线一致：27/30，错例恰为 A02、A11、A14，红色召回 6/6。")
    else:
        print(f"[FAIL] 与 v1.0 基线不一致（期望 27/30、错例 A02/A11/A14、红色召回 6/6）——请检查 classify_v1_0 移植是否有偏差。")

    if _RULES_V11 is not None:
        res11 = golden_eval(golden, "1.1")
        print(f"[规则 v1.1] 一致 {res11['ok']}/{res11['n']} · 红色召回 {res11['red_hit']}/{res11['red_total']} · 错例 id: "
              f"{sorted(b['id'] for b in res11['bad']) or '无'}")
    else:
        print("[规则 v1.1] 未检测到 scripts/rules_v1_1.py（#8 尚未合入），跳过对比。")
    return 0 if pass_ok else 1


# ============================================================================
# 四、agreement：一致率 / κ / arbitration 草稿
# ============================================================================
# (round2 文件, 对应 round1 文件, 批次说明)
PAIRS = [
    ("round2_healer926.csv", "round1_zhiji-bigdate.csv", "batch_B 前 100 条（Healer926 交叉盲标 ↔ zhiji-bigdate 主标）"),
    ("round2_zhiji-bigdate.csv", "round1_gefrdrfygu2026.csv", "batch_C 前 100 条（zhiji-bigdate 交叉盲标 ↔ gefrdrfygu2026 主标）"),
    ("round2_gefrdrfygu2026.csv", "round1_healer926.csv", "batch_A 前 100 条（gefrdrfygu2026 交叉盲标 ↔ Healer926 主标）"),
]
PAIR_ROWS = 100  # 交叉盲标只填前 100 行


def load_pair(label_dir: Path, r2_name: str, r1_name: str):
    """读取一对标注；返回 (items, status)。items 为 dict 列表：id, r1_sev, r1_cat, r2_sev, r2_cat。"""
    p2, p1 = label_dir / r2_name, label_dir / r1_name
    missing = [n for n, p in ((r2_name, p2), (r1_name, p1)) if not p.exists()]
    if missing:
        return None, "待交付（缺 " + "、".join(f"labels/{m}" for m in missing) + "）"
    rows2 = read_csv(p2)[:PAIR_ROWS]
    rows1 = read_csv(p1)[:PAIR_ROWS]
    ids1 = [r["id"] for r in rows1]
    ids2 = [r["id"] for r in rows2]
    if ids1 != ids2:
        return None, "id 序列不一致（请检查两个文件是否同一批次前 100 行）"
    items = []
    for a, b in zip(rows1, rows2):  # a = round1 主标，b = round2 交叉盲标
        s1, c1 = label(a)
        s2, c2 = label(b)
        items.append({"id": a["id"], "r1_sev": s1, "r1_cat": c1, "r2_sev": s2, "r2_cat": c2})
    return items, "ok"


def agreement_items(items):
    """逐条判定 完全一致/部分一致/不一致。"""
    out = []
    for it in items:
        same_sev = it["r1_sev"] == it["r2_sev"]
        same_cat = it["r1_cat"] == it["r2_cat"]
        if same_sev and same_cat:
            verdict = "完全一致"
        elif same_sev or same_cat:
            verdict = "部分一致"
        else:
            verdict = "不一致"
        out.append({**it, "same_sev": same_sev, "same_cat": same_cat, "verdict": verdict})
    return out


def agreement_summary(verdicts):
    n = len(verdicts)
    c = Counter(v["verdict"] for v in verdicts)
    # κ 用同一批双标条目：两两配对 (r1, r2)
    k_sev, po_sev, pe_sev = cohen_kappa([v["r1_sev"] for v in verdicts], [v["r2_sev"] for v in verdicts])
    k_cat, po_cat, pe_cat = cohen_kappa([v["r1_cat"] for v in verdicts], [v["r2_cat"] for v in verdicts])
    return {
        "n": n, "full": c.get("完全一致", 0), "partial": c.get("部分一致", 0), "none": c.get("不一致", 0),
        "agree_rate": safe_div(c.get("完全一致", 0), n) if n else None,
        "kappa_sev": k_sev, "po_sev": po_sev, "pe_sev": pe_sev,
        "kappa_cat": k_cat, "po_cat": po_cat, "pe_cat": pe_cat,
    }


def collect_agreement(label_dir: Path):
    rows = []
    all_items = []
    for r2, r1, desc in PAIRS:
        items, status = load_pair(label_dir, r2, r1)
        if items is None:
            rows.append({"r2": r2, "r1": r1, "desc": desc, "status": status, "n": 0, "verdicts": None, "summary": None})
            continue
        v = agreement_items(items)
        all_items.extend(v)
        rows.append({"r2": r2, "r1": r1, "desc": desc, "status": "ok", "n": len(v), "verdicts": v, "summary": agreement_summary(v)})
    merged = agreement_summary(all_items) if all_items else None
    return rows, merged, all_items


def write_arbitration(path: Path, all_items):
    """写 labels/arbitration.csv 草稿：只列非「完全一致」的条目，后三列留空等人填。
    若文件已存在且某些条目已填了仲裁结论/仲裁人/依据，按 id 保留已填内容（重跑不丢仲裁结果）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["id", "round1_标注", "round2_标注", "是否一致", "仲裁结论", "仲裁人", "依据"]
    filled = {}
    if path.exists():
        try:
            for r in read_csv(path):
                if r.get("id") and any((r.get(k) or "").strip() for k in ("仲裁结论", "仲裁人", "依据")):
                    filled[r["id"].strip()] = {k: (r.get(k) or "").strip() for k in ("仲裁结论", "仲裁人", "依据")}
        except Exception:  # 旧文件损坏时不阻塞重写
            filled = {}
    rows = []
    for v in all_items:
        if v["verdict"] == "完全一致":
            continue
        keep = filled.get(v["id"], {})
        rows.append({
            "id": v["id"],
            "round1_标注": f"{v['r1_sev']}/{v['r1_cat']}",
            "round2_标注": f"{v['r2_sev']}/{v['r2_cat']}",
            "是否一致": v["verdict"],
            "仲裁结论": keep.get("仲裁结论", ""), "仲裁人": keep.get("仲裁人", ""), "依据": keep.get("依据", ""),
        })

    def sort_key(r):
        m = re.match(r"^([A-Za-z]+)(\d+)$", r["id"])
        return (m.group(1), int(m.group(2))) if m else (r["id"], 0)

    rows.sort(key=sort_key)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\r\n")
        w.writeheader()
        w.writerows(rows)
    return rows


def cmd_agreement(args) -> int:
    label_dir = Path(args.labels_dir)
    rows, merged, all_items = collect_agreement(label_dir)
    print("== 双人标注一致性（严重度 + 主类别）==")
    for r in rows:
        if r["status"] != "ok":
            print(f"  - {r['r2']} ↔ {r['r1']}: {r['status']}")
            continue
        s = r["summary"]
        print(f"  - {r['r2']} ↔ {r['r1']}: N={s['n']} 完全一致={s['full']} 部分一致={s['partial']} 不一致={s['none']} "
              f"一致率={pct(s['agree_rate'])} κ(严重度)={fmt(s['kappa_sev'])} κ(主类别)={fmt(s['kappa_cat'])}")
    if merged:
        print(f"  = 合计 N={merged['n']} 完全一致={merged['full']} 部分一致={merged['partial']} 不一致={merged['none']} "
              f"一致率={pct(merged['agree_rate'])} κ(严重度)={fmt(merged['kappa_sev'])} (Po={fmt(merged['po_sev'])}, Pe={fmt(merged['pe_sev'])}) "
              f"κ(主类别)={fmt(merged['kappa_cat'])} (Po={fmt(merged['po_cat'])}, Pe={fmt(merged['pe_cat'])})")
    else:
        print("  尚未有可用的双标配对（等 labels/round1_* 与 round2_* 交付）")
    arb_path = Path(args.arbitration)
    arb_rows = write_arbitration(arb_path, all_items)
    print(f"已写 {arb_path.as_posix()}（待仲裁 {len(arb_rows)} 条：部分一致+不一致；未填的仲裁列留空，已填的按 id 保留）")
    return 0


# ============================================================================
# 五、report：reports/eval_pilot.md
# ============================================================================
def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def rule_vs_human(label_dir: Path, version: str):
    """以所有可用 round1 标注为 gold，规则预测为 pred，算主类别与严重度指标。"""
    files = sorted(label_dir.glob("round1_*.csv"))
    gold_c, pred_c, gold_s, pred_s, ids = [], [], [], [], []
    per_file = []
    for f in files:
        rows = read_csv(f)
        per_file.append((f.name, len(rows)))
        for r in rows:
            res = classify(version, r["text_masked"])
            lv, cat = (res["level"], res["cat"]) if res else ("归档", "E9")
            gold_c.append(r["主类别"].strip())
            pred_c.append(cat)
            gold_s.append(r["严重度"].strip())
            pred_s.append(lv)
            ids.append(r["id"])
    if not gold_c:
        return None
    cat_m = prf_per_class(gold_c, pred_c)
    sev_m = prf_per_class(gold_s, pred_s, LEVELS)
    red_total = sum(1 for s in gold_s if s == "红")
    red_hit = sum(1 for g, p in zip(gold_s, pred_s) if g == "红" and p == "红")
    conf = confusion(gold_c, pred_c)
    sev_conf = confusion(gold_s, pred_s, LEVELS)
    # 红色误报：人工非红但规则判红
    red_fp = [(i, g, p) for i, g, p in zip(ids, gold_s, pred_s) if g != "红" and p == "红"]
    red_fn = [(i, g, p) for i, g, p in zip(ids, gold_s, pred_s) if g == "红" and p != "红"]
    return {"n": len(gold_c), "files": per_file, "cat": cat_m, "sev": sev_m, "conf": conf, "sev_conf": sev_conf,
            "red_total": red_total, "red_hit": red_hit, "red_fp": red_fp, "red_fn": red_fn,
            "gold_c": gold_c, "pred_c": pred_c}


def render_report(label_dir: Path, golden_path: Path, report_path: Path):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    versions = available_rule_versions()
    lines = []
    A = lines.append

    A("# 招聘舆情分诊台 v1.1 · 离线评估报告（eval_pilot）")
    A("")
    A(f"> 生成时间：{timestamp}　｜　生成命令：`python scripts/evaluate.py report`　｜　本文件由脚本生成，改数字请改数据后重跑，不要手改。")
    A("")
    A("## 0. 数据快照与口径")
    A("")
    A("- **规则回归**：`data/golden_30.csv`（30 条，含人工初判），规则引擎 v1.0（`web/招聘舆情分诊台_v1.0.html` 的 `classify()` 在本脚本内的 Python 移植）"
      + ("；同时并列 #8 的规则 v1.1（`scripts/rules_v1_1.py`）。" if "1.1" in versions else "；#8 的 `scripts/rules_v1_1.py` 尚未合入，暂无 v1.1 数字。"))
    A("- **双人一致性**：`labels/round1_<user>.csv`（主标 300 条）与 `labels/round2_<user>.csv`（交叉盲标前 100 条），三对配对关系见下表。")
    A("- **分类指标**：以仓库里**已交付的 round1 人工盲标**为 gold、规则输出为 prediction（同一批样本、同一套指标）；round2 不参与分类指标（只用于一致性）。")
    A("- 类别集合：`E0 E1 E2 E3 E4 E5 E9`；严重度：`红 黄 归档`。每类 P/R/F1 对 7 类全量计算（未出现的类按 0 计，`zero_division=0` 口径）；"
      "macro = 7 类算术平均；weighted = 按 support 加权；**红色召回** = 人工判「红」的条目里规则也判「红」的比例（不是红类精确率）。")
    A("")

    # ---------------- 1. golden ----------------
    A("## 1. 规则引擎 × golden_30 回归")
    A("")
    g_res = {v: golden_eval(golden_path, v) for v in versions}
    rows = []
    for v in versions:
        r = g_res[v]
        rows.append([f"v{v}", f"{r['ok']}/{r['n']}", f"{r['red_hit']}/{r['red_total']}",
                     "、".join(sorted(b["id"] for b in r["bad"])) or "—"])
    A(md_table(["规则版本", "一致（严重度+主类别）", "红色召回", "不一致 id"], rows))
    A("")
    for v in versions:
        r = g_res[v]
        if r["bad"]:
            A(f"**v{v} 不一致明细**")
            A("")
            A(md_table(["id", "文本（截断）", "人工初判", "规则输出"],
                       [[b["id"], b["text"].replace("|", "\\|")[:36] + ("…" if len(b["text"]) > 36 else ""), b["exp"], b["got"]] for b in r["bad"]]))
            A("")
    v10 = g_res["1.0"]
    A(f"- 验收对照：v1.0 复现 **{v10['ok']}/{v10['n']}**、错例 **{('、'.join(sorted(b['id'] for b in v10['bad'])) or '无')}**、红色召回 **{v10['red_hit']}/{v10['red_total']}** "
      f"→ {'符合' if (v10['ok'] == 27 and {b['id'] for b in v10['bad']} == EXPECTED_BAD) else '不符合'}预期。"
      + (f" 规则 v1.1 为 {g_res['1.1']['ok']}/{g_res['1.1']['n']}。" if "1.1" in g_res else ""))
    A("")

    # ---------------- 2. agreement ----------------
    A("## 2. 双人标注一致性（严重度 + 主类别）")
    A("")
    A("**口径**：同一条的「严重度 + 主类别」两列都相同 = **完全一致**；只一项相同 = **部分一致**；都不同 = **不一致**。"
      "**一致率** = 完全一致条数 ÷ 双标总条数。")
    A("")
    A("**Cohen's κ** = (Po − Pe) / (1 − Pe)：Po = 两人标得相同的比例；Pe = Σₖ p₁(k)·p₂(k)，"
      "其中 p₁(k)、p₂(k) 分别是两个标注者把样本标成第 k 类的边际占比（即「碰巧一致」的概率）。"
      "严重度（红/黄/归档）与主类别（E0–E9）**各算一个 κ**；区间参考：<0.20 轻微、0.21–0.40 一般、0.41–0.60 中等、0.61–0.80 高度、>0.80 几乎完全。")
    A("")
    pairs, merged, all_items = collect_agreement(label_dir)
    rows = []
    for p in pairs:
        if p["status"] != "ok":
            rows.append([f"`{p['r2']}` ↔ `{p['r1']}`", "—", "—", "—", "—", "—", "—", "—", p["status"]])
            continue
        s = p["summary"]
        rows.append([f"`{p['r2']}` ↔ `{p['r1']}`", s["n"], s["full"], s["partial"], s["none"], pct(s["agree_rate"]),
                     fmt(s["kappa_sev"]), fmt(s["kappa_cat"]), "已计算"])
    if merged:
        rows.append(["**合计（可用配对）**", f"**{merged['n']}**", merged["full"], merged["partial"], merged["none"],
                     f"**{pct(merged['agree_rate'])}**", f"**{fmt(merged['kappa_sev'])}**", f"**{fmt(merged['kappa_cat'])}**", "—"])
    A(md_table(["配对（round2 ↔ round1）", "双标 N", "完全一致", "部分一致", "不一致", "一致率", "κ（严重度）", "κ（主类别）", "状态"], rows))
    A("")
    if merged:
        A(f"- 合计：双标 **{merged['n']}** 条，完全一致 **{merged['full']}** 条，一致率 **{pct(merged['agree_rate'])}**；"
          f"严重度 κ = **{fmt(merged['kappa_sev'])}**（Po={fmt(merged['po_sev'])}，Pe={fmt(merged['pe_sev'])}）；"
          f"主类别 κ = **{fmt(merged['kappa_cat'])}**（Po={fmt(merged['po_cat'])}，Pe={fmt(merged['pe_cat'])}）。")
        pending = [p for p in pairs if p["status"] != "ok"]
        if pending:
            pend_txt = "；".join("`" + p["r2"] + "`（" + p["status"] + "）" for p in pending)
            A("- 待补齐：" + pend_txt + "。 #4–#6 全部交付后重跑本脚本，三对合计 300 条即满口径。")
        A(f"- 分歧条目（部分一致 + 不一致，共 **{merged['partial'] + merged['none']}** 条已可用配对）已写入 `labels/arbitration.csv` 草稿，后三列（仲裁结论/仲裁人/依据）留空待 Healer926 仲裁会拍板。")
        A("")
        # 分歧类型说明
        A("**分歧构成**：" + f"部分一致 {merged['partial']} 条（只严重度或只主类别对上一项），不一致 {merged['none']} 条（两项都不同）。")
        A("")

    # ---------------- 3. rules vs human ----------------
    A("## 3. 规则引擎 vs 人工盲标（分类指标）")
    A("")
    human_files = sorted(f.name for f in label_dir.glob("round1_*.csv"))
    if not human_files:
        A("（尚无 `labels/round1_*.csv` 人工标注，跳过。）")
    else:
        A("gold = " + "、".join(f"`{n}`" for n in human_files) + " 的「严重度 / 主类别」人工标签；prediction = 规则引擎对同一 `text_masked` 的输出。")
        A("")
        rv = {v: rule_vs_human(label_dir, v) for v in versions}
        any_r = next(iter(rv.values()))
        A(f"**样本量**：{any_r['n']} 条（" + "、".join(f"{n} {c} 条" for n, c in any_r["files"]) + "）")
        A("")
        A("### 3.1 总体指标")
        A("")
        rows = []
        for v in versions:
            r = rv[v]
            sev_acc = r["sev"]["accuracy"]
            rows.append([f"规则 v{v}", fmt(r["cat"]["accuracy"]), fmt(r["cat"]["macro"]["precision"]),
                         fmt(r["cat"]["macro"]["recall"]), fmt(r["cat"]["macro"]["f1"]), fmt(r["cat"]["weighted_f1"]),
                         fmt(sev_acc), f"{r['red_hit']}/{r['red_total']}"])
        A(md_table(["系统", "主类别准确率", "Macro-P", "Macro-R", "Macro-F1", "Weighted-F1", "严重度三分类准确率", "红色召回"], rows))
        A("")
        A(f"**红色召回**说明：人工判「红」共 {any_r['red_total']} 条；规则判红且人工也红的 {any_r['red_hit']} 条 → 红色召回 {any_r['red_hit']}/{any_r['red_total']} = {pct(safe_div(any_r['red_hit'], any_r['red_total']))}。"
          "（同时附：人工非红但规则判红（误报）"
          + "；".join(f"v{v} {len(rv[v]['red_fp'])} 条" for v in versions) + "。）")
        A("")
        for v in versions:
            r = rv[v]
            A(f"### 3.{versions.index(v) + 2} 主类别每类 P/R/F1（规则 v{v}）")
            A("")
            rows = []
            for c in CATS_MAIN:
                m = r["cat"]["per_class"][c]
                rows.append([c, CATS[c]["name"], m["support"], m["tp"], m["fp"], m["fn"],
                             fmt(m["precision"]), fmt(m["recall"]), fmt(m["f1"])])
            rows.append(["**macro**", "—", r["n"], "—", "—", "—", fmt(r["cat"]["macro"]["precision"]),
                         fmt(r["cat"]["macro"]["recall"]), fmt(r["cat"]["macro"]["f1"])])
            rows.append(["**weighted**", "—", r["n"], "—", "—", "—", "—", "—", fmt(r["cat"]["weighted_f1"])])
            A(md_table(["主类别", "名称", "support", "TP", "FP", "FN", "Precision", "Recall", "F1"], rows))
            A("")
            A(f"**主类别混淆矩阵（行 = 人工 gold，列 = 规则 v{v} 预测）**")
            A("")
            cms = [[f"**{g}**"] + [r["conf"][g].get(p, 0) for p in CATS_MAIN] + [sum(r["conf"][g].values())] for g in CATS_MAIN]
            A(md_table(["人工 \\ 规则"] + CATS_MAIN + ["合计"], cms))
            A("")
            A(f"**严重度混淆矩阵（行 = 人工，列 = 规则 v{v}）**")
            A("")
            scm = [[f"**{g}**"] + [r["sev_conf"][g].get(p, 0) for p in LEVELS] + [sum(r["sev_conf"][g].values())] for g in LEVELS]
            A(md_table(["人工 \\ 规则"] + LEVELS + ["合计"], scm))
            A("")

        # auto observations
        r = rv[versions[-1]]
        A(f"### 3.{2 + len(versions)} 自动观察（由本次数据直接算出）")
        A("")
        cls = [(c, r["cat"]["per_class"][c]) for c in CATS_MAIN if r["cat"]["per_class"][c]["support"] > 0]
        cls.sort(key=lambda x: x[1]["f1"])
        weakest = "、".join(f"{c}（F1={fmt(m['f1'])}，support={m['support']}）" for c, m in cls[:3])
        A(f"- 规则 v{versions[-1]} 最弱的三个主类别：{weakest}。")
        conf_pairs = []
        for g in CATS_MAIN:
            for p, k in r["conf"][g].items():
                if p != g:
                    conf_pairs.append((k, g, p))
        conf_pairs.sort(reverse=True)
        if conf_pairs:
            A("- 最大的三类混淆（人工 gold → 规则预测）：" + "；".join(f"{g}→{p} {k} 条" for k, g, p in conf_pairs[:3]) + "。")
        A(f"- 红色漏报（人工红、规则未判红）：{len(r['red_fn'])} 条" + (f"（{', '.join(i for i, _, _ in r['red_fn'][:12])}{'…' if len(r['red_fn']) > 12 else ''}）" if r['red_fn'] else "") + "。")
        A(f"- 红色误报（人工非红、规则判红）：{len(r['red_fp'])} 条" + (f"（{', '.join(i for i, _, _ in r['red_fp'][:12])}{'…' if len(r['red_fp']) > 12 else ''}）" if r['red_fp'] else "") + "。")
        A("")

    # ---------------- 4. notes ----------------
    A("## 4. 复现与待办")
    A("")
    A("```bash")
    A("python scripts/evaluate.py golden      # 期望：27/30，错例 A02、A11、A14，红色召回 6/6（返回码 0）")
    A("python scripts/evaluate.py agreement   # 一致率、κ，并重写 labels/arbitration.csv 草稿")
    A("python scripts/evaluate.py report      # 重新生成本报告")
    A("```")
    A("")
    A("- 等 #6 交付 `labels/round1_gefrdrfygu2026.csv`、`labels/round2_gefrdrfygu2026.csv` 并合入后，重跑 `agreement` 与 `report`，三对双标合计 300 条，一致性数字才是满口径。")
    A("- 仲裁结论（`labels/arbitration.csv` 后三列）由 Healer926 在仲裁会拍板后回填；本脚本不会覆盖已填写的仲裁列。")
    A("- 规则 v1.1 若由 #8 合入，本脚本自动并列 v1.1 指标；口径与 v1.0 完全一致。")
    A("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def cmd_report(args) -> int:
    report_path = render_report(Path(args.labels_dir), Path(args.golden), Path(args.report))
    print(f"已生成 {report_path.as_posix()}")
    # 摘要打印
    g = golden_eval(Path(args.golden), "1.0")
    print(f"  golden v1.0: {g['ok']}/{g['n']} · 红色召回 {g['red_hit']}/{g['red_total']} · 错例 {sorted(b['id'] for b in g['bad'])}")
    pairs, merged, all_items = collect_agreement(Path(args.labels_dir))
    for p in pairs:
        if p["status"] == "ok":
            s = p["summary"]
            print(f"  {p['r2']} ↔ {p['r1']}: N={s['n']} 一致率={pct(s['agree_rate'])} κ严重度={fmt(s['kappa_sev'])} κ主类别={fmt(s['kappa_cat'])}")
        else:
            print(f"  {p['r2']} ↔ {p['r1']}: {p['status']}")
    if merged:
        print(f"  合计 N={merged['n']} 一致率={pct(merged['agree_rate'])} κ严重度={fmt(merged['kappa_sev'])} κ主类别={fmt(merged['kappa_cat'])}")
    for v in available_rule_versions():
        r = rule_vs_human(Path(args.labels_dir), v)
        if r:
            print(f"  规则 v{v} vs 人工({r['n']} 条): acc={fmt(r['cat']['accuracy'])} macro-F1={fmt(r['cat']['macro']['f1'])} 红色召回={r['red_hit']}/{r['red_total']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="招聘舆情分诊台 · 离线评估脚本（Issue #7）")
    ap.add_argument("--labels-dir", default=str(ROOT / "labels"), help="标注文件目录（默认 labels/）")
    ap.add_argument("--golden", default=str(ROOT / "data" / "golden_30.csv"), help="golden_30.csv 路径")
    ap.add_argument("--report", default=str(Path(__file__).resolve().parent / "eval_pilot_local.md"), help="报告输出路径")
    ap.add_argument("--arbitration", default=str(Path(__file__).resolve().parent / "arbitration_draft.csv"), help="仲裁草稿输出路径")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("golden", help="规则引擎 v1.0 跑 golden_30 回归")
    sub.add_parser("agreement", help="双标一致率 / κ，写 arbitration.csv 草稿")
    sub.add_parser("report", help="生成 reports/eval_pilot.md")
    args = ap.parse_args(argv)
    if args.cmd == "golden":
        return cmd_golden(args)
    if args.cmd == "agreement":
        return cmd_agreement(args)
    if args.cmd == "report":
        return cmd_report(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
