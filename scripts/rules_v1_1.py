#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""招聘舆情分诊台 · 规则引擎参考实现（v1.0 与 v1.1 并排，可回归对比）。

一句话用途：把线上页面 v1.0 里写死的 classify() 规则原样搬成可离线运行的 Python 版本，
            并实现 v1.1 的 3 条定向修复（A02 岗位名实不符对比句式 / A11 性别指向岗位邀约 /
            A14 招聘者付费效果争议），方便跑 30 条金标准回归和 900 条误伤扫描。

运行命令：
    python scripts/rules_v1_1.py --golden data/golden_30.csv            # 30 条回归（v1.0 vs v1.1）
    python scripts/rules_v1_1.py --scan data/batch_A.csv data/batch_B.csv data/batch_C.csv
                                                                        # 900 条误伤扫描（新增命中明细）

输入输出：
    只读 data/*.csv；结果打印到终端，不写任何文件。
    若需把结果落到 reports/，自行重定向：python scripts/rules_v1_1.py --golden ... > reports/xxx.txt

依赖：仅 Python 3 标准库（csv / re / argparse / pathlib）。

与页面的对应关系：
    CATS / ORDER / RED_E1 / ZH / QZ / classify() / pack() 一一对应
    web/招聘舆情分诊台_v1.0.html 第 268–346 行；改动只增不改，便于逐条比对。
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- 词表（与 v1.0 一致）
CATS = {
    "E2": {"name": "招转培与收费", "kw": ["培训费", "培训贷", "培训协议", "押金", "保证金", "先交钱", "交钱", "要交", "扫码支付", "分期贷款", "贷款", "分期", "办证", "办理证件", "证件费", "体检费", "服装费", "入职费", "车费", "报销", "招转培"]},
    "E4": {"name": "隐私与安全", "kw": ["泄露", "屏蔽", "前公司", "被看到", "还能看到", "骚扰", "隐私"]},
    "E1": {"name": "虚假招聘与岗位不实", "kw": ["虚假", "假招聘", "挂羊头", "名不副实", "不招人", "僵尸岗", "僵尸", "幌子", "中介", "人机", "刷kpi", "与实际不符", "虚拟招聘", "跑十几公里", "转厂", "原厂区", "水分", "骗人"]},
    "E3": {"name": "平台规则与付费争议", "kw": ["涨价", "乱涨", "乱收费", "退款", "退费", "封号", "封禁", "封了", "会员", "套餐", "道具", "沟通钥匙", "曝光", "算法", "推荐", "充值", "续费", "购买", "缴费", "缴纳", "下架", "拉黑"]},
    "E5": {"name": "服务体验与沟通", "kw": ["已读不回", "不回复", "没回复", "没有任何回复", "没人看", "没人回", "石沉大海", "无视", "不理", "态度", "不回消息", "杳无音讯"]},
    "E0": {"name": "正面 / 中性 / 建议", "kw": ["最好", "很好", "不错", "好评", "喜欢", "方便", "点赞", "谢谢", "祝", "建议", "希望", "能不能", "给力", "爱上", "客气"]},
    "E9": {"name": "噪声", "kw": []},
}
ORDER = ["E2", "E4", "E1", "E3", "E5"]
RED_E1 = re.compile(r"受骗|上当|被骗|骗钱|诈骗|骗了")
PRICE_RE = re.compile(r"(\d{2,4})\D{0,14}(\d{2,4})")
PRICE_CTX = re.compile(r"岗位|套餐|会员|元|块")
IRONY_RE = re.compile(r"五星好评")
IRONY_INSTALLMENT_RE = re.compile(r"(分|共)\s*[0-9一二三四五六七八九十]+\s*期")
ZH = ["续费", "套餐", "沟通钥匙", "封号", "封禁", "我司", "我们公司", "发布职位", "企业", "招聘者", "账号", "充钱", "购买", "本店", "店里", "招聘包月", "道具"]
QZ = ["应聘", "面试", "投递", "简历", "求职", "找工作", "入职", "让我", "通知我", "寻找职位", "招聘信息"]

# ---------------------------------------------------------------- v1.1 新增：3 条定向修复
# R1（错例 A02）：岗位名实不符的对比句式，如「写的前台……让我干助教」「说的是 A 去了让干 B」
#     只在「写/说/讲/问/聊/约 …… 让/叫/结果 …… 干/做/当/去」同时出现时命中 E1。
E1_COMPARE_RE = re.compile(
    r"(写|说|讲|问|聊|约)[^，。！？\n]{0,30}(让|叫|结果)[^，。！？\n]{0,10}(干|做|当|去)"
)
# R2（错例 A11）：性别指向的岗位邀约（只给/只招女生 + 主播等岗位），命中 E1。
E1_GENDER_RE = re.compile(
    r"(因为我是女生|就因为是女生|只招女生|只限女生|限女生|仅限女生|只要女生|只给女生)"
    r"[^。！？\n]{0,30}(主播|直播|模特|前台|文员|客服|销售)"
    r"|(主播|直播)[^。！？\n]{0,20}(只招女生|只限女生|限女生|只要女生)"
)
# R3（错例 A14）：招聘者付费效果争议（口语数字 + 没招到/没照到），命中 E3。
E3_PAID_EFFECT_RE = re.compile(
    r"花(了)?[^。！？\n]{0,10}(千|百|万|块|元)[^。！？\n]{0,12}(没|不)(有)?(招到|照到)"
)

RULES_V11 = {
    "E1": [("岗位对比句式", E1_COMPARE_RE), ("性别指向邀约", E1_GENDER_RE)],
    "E3": [("付费效果争议", E3_PAID_EFFECT_RE)],
}


def _hit_words(t: str):
    low = t.lower()
    hits = {}
    hit_words = []
    for c, spec in CATS.items():
        h = [k for k in spec["kw"] if k in low]
        hits[c] = h
        hit_words.extend(h)
    return hits, hit_words


def _match_rule(name: str, regex: re.Pattern, t: str) -> bool:
    """返回是否命中该正则（供 v1.1 规则使用）。"""
    return bool(regex.search(t))


def classify(raw: str, version: str = "1.1"):
    """与页面 classify() 同构。version='1.0' 复现页面现状，version='1.1' 追加 3 条修复。"""
    t = (raw or "").strip()
    if not t:
        return None
    hits, hit_words = _hit_words(t)
    # 价格变体：形如“398三个岗位……518两个岗位”
    if PRICE_RE.search(t) and PRICE_CTX.search(t):
        hits["E3"].append("价格数字变化")

    # v1.1 定向规则：追加命中词
    if version == "1.1":
        for cat, rules in RULES_V11.items():
            for label, regex in rules:
                if _match_rule(label, regex, t):
                    hits[cat].append(label)
                    hit_words.append(label)

    pos = len(hits["E0"])
    if any(k in t for k in ZH):
        persp = "招聘者"
    elif any(k in t for k in QZ):
        persp = "求职者"
    else:
        persp = "不确定"

    # 反讽特判
    if IRONY_RE.search(t) and IRONY_INSTALLMENT_RE.search(t):
        return pack("归档", "E9", t, ["五星好评 + 分期"], persp, "反讽式“好评”，字面是夸、实际是骂，不能按字面判正面。", 0.62, "E9")
    if len(t) < 5:
        return pack("归档", "E9", t, hit_words, persp, "文本过短，没有可判断的信息量。", 0.4, "E9")

    cat = None
    for c in ORDER:
        if hits.get(c):
            cat = c
            break

    if not cat:
        if pos >= 1:
            return pack("归档", "E0", t, hits["E0"], persp, "没有命中任何风险词，且有正面/建议类表达，按正面归档。", 0.6 + 0.04 * pos, "E0")
        return pack("归档", "E9", t, [], persp, "没有命中任何风险词，按“无风险线索”归档，建议进入 10% 抽检池。", 0.35, "E9")
    if cat == "E5" and pos >= 2:
        return pack("归档", "E0", t, hits["E0"], persp, "既有吐槽也有多处正面评价，主导情绪是正面，按 E0 归档。", 0.55 + 0.04 * pos, "E0")

    note2 = ""
    hh = hits[cat][:5]
    if cat == "E2":
        level = "红"
        reason = "出现“" + "、".join(hh) + "”，指向向求职者收费 / 培训贷，是求职者资金安全类线索，优先级最高。"
    elif cat == "E4":
        level = "红"
        reason = "出现“" + "、".join(hh) + "”，落在隐私与安全：简历被不该看到的人看到 / 被骚扰。"
    elif cat == "E1":
        if RED_E1.search(t):
            level = "红"
            reason = "命中 E1 虚假招聘，且出现“受骗 / 上当 / 被骗”类表述，存在已发生损失，升红。"
        else:
            level = "黄"
            reason = "命中 E1 虚假招聘相关词“" + "、".join(hh) + "”，但未见已受骗的表述，按黄级进日报。"
        if hits.get("E5"):
            note2 = "同一条里也有 E5 服务吐槽（" + hits["E5"][0] + "），按优先级让位给 E1，记作次标签。"
    elif cat == "E3":
        level = "黄"
        reason = "出现“" + "、".join(hh) + "”，属于平台规则 / 付费争议，进日报并转客户商务或产品，不升红。"
    else:
        level = "黄"
        reason = "命中 E5 服务体验词“" + "、".join(hh) + "”，未出现更重的风险指向，按黄级进日报。"
    if cat == "E2" and hits.get("E1"):
        note2 = "同时出现 E1 词（" + hits["E1"][0] + "），按优先级取 E2，记作次标签。"

    conf = min(0.95, 0.55 + 0.045 * len(hit_words) + (0.03 if level == "红" else 0))
    return pack(level, cat, t, hit_words, persp, reason, conf, cat, note2)


def pack(level, cat, t, hit_words, persp, reason, conf, cat_code, extra=""):
    if level == "红":
        route = "值班主管（立即）→ 同步平台风控线索"
    elif level == "黄":
        route = {"E3": "舆情日报 → 客户商务 / 产品", "E5": "舆情日报 → 产品 / 客服"}.get(cat_code, "舆情日报 → 平台风控 / 审核队列")
    else:
        route = "不进队列 · 归档（抽检池）"
    return {"level": level, "cat": cat_code, "name": CATS[cat_code]["name"], "route": route, "persp": persp,
            "hitWords": list(dict.fromkeys(hit_words)), "reason": reason, "conf": round(conf, 2), "extra": extra or ""}


# ---------------------------------------------------------------- 命令行：回归 / 误伤扫描
def read_csv(path: Path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def cmd_golden(args):
    rows = read_csv(Path(args.golden))
    for ver in ("1.0", "1.1"):
        ok, red_tot, red_hit, bad = 0, 0, 0, []
        for r in rows:
            res = classify(r["text_masked"], ver)
            exp_lv, exp_cat = r["严重度"], r["主类别"]
            if res["level"] == exp_lv and res["cat"] == exp_cat:
                ok += 1
            else:
                bad.append((r["id"], res["level"], res["cat"], exp_lv, exp_cat, res["hitWords"]))
            if exp_lv == "红":
                red_tot += 1
                red_hit += int(res["level"] == "红")
        print(f"[v{ver}] {ok}/{len(rows)} 一致 · 红色召回 {red_hit}/{red_tot} · 不一致: {[(b[0], b[1] + '/' + b[2], '应为 ' + b[3] + '/' + b[4]) for b in bad]}")
    return 0


def cmd_scan(args):
    """900 条：找出 v1.1 新规则命中、而 v1.0 没命中的条目（用于人工误伤抽查）。"""
    rows = []
    for p in args.scan:
        rows.extend(read_csv(Path(p)))
    pattern_hits = {label for rules in RULES_V11.values() for label, _ in rules}
    new_hits = []
    changed = []
    for r in rows:
        a = classify(r["text_masked"], "1.0")
        b = classify(r["text_masked"], "1.1")
        assert a is not None and b is not None
        added = [w for w in b["hitWords"] if w not in a["hitWords"]]
        if added:
            new_hits.append((r["id"], r["text_masked"], added, a["level"] + "/" + a["cat"], b["level"] + "/" + b["cat"]))
        if (a["level"], a["cat"]) != (b["level"], b["cat"]):
            changed.append((r["id"], a["level"] + "/" + a["cat"], b["level"] + "/" + b["cat"], r["text_masked"]))
    print(f"总条数 {len(rows)} · 新增命中 {len(new_hits)} 条 · 主判定变化 {len(changed)} 条")
    print("\n== 新增命中明细（id | v1.0 判定 → v1.1 判定 | 新增命中词 | 文本） ==")
    for rid, txt, added, old, new in new_hits:
        print(f"{rid} | {old} → {new} | {'、'.join(added)} | {txt[:90]}")
    print("\n== 主判定变化明细 ==")
    for rid, old, new, txt in changed:
        print(f"{rid} | {old} → {new} | {txt[:90]}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="招聘舆情分诊台规则引擎 v1.0/v1.1 参考实现")
    ap.add_argument("--golden", default=str(ROOT / "data" / "golden_30.csv"), help="30 条金标准 CSV")
    ap.add_argument("--scan", nargs="+", default=None, help="若干批 CSV，做 900 条误伤扫描")
    args = ap.parse_args()
    if args.scan:
        return cmd_scan(args)
    return cmd_golden(args)


if __name__ == "__main__":
    raise SystemExit(main())
