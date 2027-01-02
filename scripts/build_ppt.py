#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 12-31 课堂汇报 PPT（8 页，python-pptx）。用系统 Python 运行。"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "汇报_12-31_电梯演讲.pptx"
FIG = ROOT / "results" / "figures"

BLUE = RGBColor(0x1F, 0x6F, 0xD0)
INK = RGBColor(0x1C, 0x25, 0x30)
SUB = RGBColor(0x5B, 0x66, 0x75)
RED = RGBColor(0xC6, 0x28, 0x28)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT = RGBColor(0xEE, 0xF3, 0xF9)

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
W, H = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]


def tb(slide, l, t, w, h, text, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT, font="Microsoft YaHei"):
    box = slide.shapes.add_textbox(l, t, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = ln
        r.font.size = Pt(size)
        r.font.color.rgb = color
        r.font.bold = bold
        r.font.name = font
    return box


def rect(slide, l, t, w, h, fill, line=None):
    from pptx.enum.shapes import MSO_SHAPE
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l, t, w, h)
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    return sh


def header(slide, kicker, title):
    rect(slide, 0, 0, W, Inches(0.12), BLUE)
    tb(slide, Inches(0.7), Inches(0.5), Inches(9), Inches(0.4), kicker, 13, BLUE, True)
    tb(slide, Inches(0.7), Inches(0.95), Inches(12), Inches(0.7), title, 30, INK, True)


def footer(slide, n):
    tb(slide, Inches(11.6), Inches(7.05), Inches(1.3), Inches(0.3), f"{n} / 8", 10, SUB, align=PP_ALIGN.RIGHT)
    tb(slide, Inches(0.7), Inches(7.05), Inches(7), Inches(0.3),
       "招聘舆情分诊台 · 对比数据卡 / 模型卡 / REFORMS 自查 · 第 3 组", 9, SUB)


# ---------- 1 封面
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, W, H, RGBColor(0xFB, 0xFC, 0xFE))
rect(s, 0, 0, Inches(0.18), H, BLUE)
tb(s, Inches(0.9), Inches(1.7), Inches(11), Inches(0.5), "《大数据与人工智能》· 分类器建模与严谨评测实操 · 课堂汇报", 14, SUB)
tb(s, Inches(0.9), Inches(2.3), Inches(11.5), Inches(1.2), "招聘舆情分诊台：一个知道边界的分类器", 40, INK, True)
tb(s, Inches(0.9), Inches(3.7), Inches(11.5), Inches(0.8),
   "900 条公开评论 · 三档分诊（红 / 黄 / 归档）· 无泄漏切分 · 三档阶梯对照 · 20 条盲测", 18, SUB)
rect(s, Inches(0.9), Inches(4.8), Inches(11.5), Inches(0.02), RGBColor(0xDD, 0xE3, 0xEA))
tb(s, Inches(0.9), Inches(5.0), Inches(11.5), Inches(0.5), "第 3 组：马旭英（组长）· 旦知吉 · 格松德西", 16, INK)
tb(s, Inches(0.9), Inches(5.5), Inches(11.5), Inches(0.5), "对标岗位：舆情分析师（BOSS 直聘）｜ 2026-12-31", 14, SUB)
footer(s, 1)

# ---------- 2 一句话结论 + 三个数
s = prs.slides.add_slide(BLANK)
header(s, "ONE-PAGE TAKEAWAY", "先说结论：模型能分诊，但不能替人拍板")
cards = [
    ("0.763", "Macro-F1：上下文+文本（基线 0.228）"),
    ("0.474", "仅上下文基线 Macro-F1（不看文本）"),
    ("0.488", "红类查全：43 条红漏 22 条（须人工复核）"),
    ("17 / 20", "盲测正确：看建议后 15→17，但存 1 例盲信"),
]
for i, (num, cap) in enumerate(cards):
    x = Inches(0.7 + i * 3.1)
    sh = rect(s, x, Inches(2.1), Inches(2.85), Inches(1.9), WHITE, None)
    sh.line.color.rgb = RGBColor(0xDD, 0xE3, 0xEA)
    sh.line.width = Pt(1)
    tb(s, x + Inches(0.2), Inches(2.3), Inches(2.5), Inches(0.8), num, 26, BLUE, True)
    tb(s, x + Inches(0.2), Inches(3.1), Inches(2.5), Inches(0.7), cap, 11.5, SUB)
tb(s, Inches(0.7), Inches(4.5), Inches(12), Inches(0.5), "汇报只答三类问题（老师现场抽问）：", 16, INK, True)
qs = [
    "① 指着 DATA_CARD 任一特征列：这一列在预测那一刻真的拿得到吗？",
    "② 指着 1 个误报或漏报样本：模型为什么判错、怎么定位到的？",
    "③ 指着 1 条 PR：为什么这么改、相比初版否决了什么？",
]
for i, q in enumerate(qs):
    tb(s, Inches(0.9), Inches(5.0 + i * 0.55), Inches(11.5), Inches(0.5), q, 15, SUB)
footer(s, 2)

# ---------- 3 数据卡一页
s = prs.slides.add_slide(BLANK)
header(s, "DATA CARD", "数据：一条评论就是一行，标签来自人工码本")
tb(s, Inches(0.7), Inches(1.75), Inches(6.2), Inches(3.8),
   "· 分析单元：1 条招聘平台公开评论（已脱敏）\n"
   "· 来源：BOSS 直聘 App 评论（App Store / 应用宝 / 黑猫投诉）\n"
   "· 样本：900 条，无重复正文；红 43 · 黄 388 · 归档 469\n"
   "· 采集：2026-12-17 试采 30 条 + 12-22 补采 870 条\n"
   "· 脱敏：用户名/ID/链接/点赞/机型全去；公司名用 [某市] 占位\n"
   "· 真实瑕疵：800 条是语义词表辅助代标（如实披露）", 14, INK)
rect(s, Inches(7.2), Inches(1.85), Inches(5.4), Inches(3.5), LIGHT)
tb(s, Inches(7.45), Inches(2.0), Inches(5), Inches(0.4), "防泄漏：入模 X 只有这两类", 14, BLUE, True)
tb(s, Inches(7.45), Inches(2.45), Inches(4.95), Inches(2.8),
   "文本 X：text_masked 正文\n"
   "上下文 X：来源渠道 · 主体视角 · 文本长度\n\n"
   "禁止入模：严重度 / 主类别 / 旧规则输出 / 备注\n"
   "本项目没有发布后结果类特征（点赞、转发等），\n"
   "不存在把结果塞进特征的目标泄漏。", 13, INK)
tb(s, Inches(0.7), Inches(5.75), Inches(12), Inches(0.5),
   "答辩防雷：问「这一列那一刻拿得到吗」→ 正文和上下文都是分诊时已见的；标签一个都不进 X。", 13, BLUE, True)
footer(s, 3)

# ---------- 4 切分与阶梯
s = prs.slides.add_slide(BLANK)
header(s, "EVALUATION LADDER", "切分：按（来源 id 前缀×批次）分组 5 折；三档阶梯同一把尺子")
rows = [
    ("方案", "Macro-F1", "准确率", "红查全"),
    ("最笨基线（全猜归档）", "0.228", "0.521", "0.000"),
    ("仅上下文基线", "0.474", "0.569", "0.512"),
    ("上下文 + 文本（最终）", "0.763", "0.832", "0.488"),
    ("规则 v1.1（参考线）", "0.743", "0.789", "0.605"),
]
tbl = s.shapes.add_table(5, 4, Inches(0.7), Inches(1.85), Inches(7.2), Inches(3.0)).table
for i, row in enumerate(rows):
    for j, v in enumerate(row):
        cell = tbl.cell(i, j)
        cell.text = v
        for p in cell.text_frame.paragraphs:
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            for r in p.runs:
                r.font.size = Pt(13 if i == 0 else 14)
                r.font.bold = (i == 0 or i == 3)
                r.font.color.rgb = WHITE if i == 0 else INK
                r.font.name = "Microsoft YaHei"
        cell.fill.solid()
        cell.fill.fore_color.rgb = BLUE if i == 0 else (LIGHT if i == 3 else WHITE)
s.shapes.add_picture(str(FIG / "fig1_ladder.png"), Inches(8.1), Inches(1.7), width=Inches(4.6))
tb(s, Inches(0.7), Inches(5.1), Inches(7.2), Inches(1.2),
   "· 5 折分组切分：同批同源不跨折；词表只在训练折拟合\n"
   "· 5 折稳定性：0.761 ± 0.041（不夸大小数点后的差异）", 13, SUB)
tb(s, Inches(0.7), Inches(6.05), Inches(12), Inches(0.6),
   "答辩防雷：问「有没有偷看测试集」→ 结构参数先定死、阈值分析只用 5 折 OOF 概率，不回头调模型。", 13, BLUE, True)
footer(s, 4)

# ---------- 5 代价与阈值
s = prs.slides.add_slide(BLANK)
header(s, "COST & THRESHOLD", "默认阈值不行：43 条红漏 22 条，所以把红门槛调低")
tb(s, Inches(0.7), Inches(1.8), Inches(6), Inches(4),
   "业务代价（按岗位设定）：\n"
   "  漏报红 = 5 分 · 漏报黄 = 2 分 · 归档误报成红/黄 = 1 分\n\n"
   "默认 argmax：红查全 0.488，误报 10 条，代价 253\n"
   "宽阈 0.30：红查全 0.628，误报 16 条，代价 256（Macro-F1 0.758，推荐）\n"
   "红阈值 0.40：红查全 0.512，误报 6 条，代价 263（Macro-F1 0.764）\n\n"
   "取舍：舆情岗位漏掉一条真「红」（招转培收费）\n"
   "远比多让分析师看一批误报严重 → 红阈值放低到 ~0.30，\n"
   "红级结果一律进人工复核。", 14, INK)
rect(s, Inches(7.1), Inches(1.85), Inches(5.5), Inches(3.3), LIGHT)
tb(s, Inches(7.35), Inches(2.0), Inches(5), Inches(0.5), "为什么不直接用 0.5？", 14, BLUE, True)
tb(s, Inches(7.35), Inches(2.5), Inches(5), Inches(2.5),
   "类别极不平衡：红只占 4.8%。\n"
   "模型概率 p(红) 很少超过 0.5，\n"
   "默认阈值几乎判不出红。\n"
   "把门槛降到 0.30–0.40 不是为了好看，\n"
   "是拿业务代价换召回。", 13, INK)
footer(s, 5)

# ---------- 6 分组审计
s = prs.slides.add_slide(BLANK)
header(s, "GROUP AUDIT", "分组审计：应用宝漏报率 0.246，长文误报率 0.667")
s.shapes.add_picture(str(FIG / "fig3_group_audit.png"), Inches(0.7), Inches(1.85), width=Inches(6.0))
tb(s, Inches(7.0), Inches(1.9), Inches(5.7), Inches(3.6),
   "按来源：\n"
   "  App Store 误报 0.213 / 漏报 0.073\n"
   "  黑猫投诉  误报 0.238 / 漏报 0.115\n"
   "  应用宝    误报 0.068 / 漏报 0.246（最差）\n\n"
   "按视角：求职者误报 0.365；招聘者 0.643（分母仅 14，不可靠）\n"
   "按长度：长文本≥50 字 误报 0.667，短文本<5 字 0 误报\n\n"
   "结论：系统性偏差，不是随机误差 → 按来源分层设阈值。", 13, INK)
footer(s, 6)

# ---------- 7 盲测
s = prs.slides.add_slide(BLANK)
header(s, "BLIND TEST", "20 条盲测：先人工独立判，再看模型建议")
for i, (lab, v) in enumerate([("纯人工独立判断", "15/20 · 108 秒"), ("只看模型建议", "14/20 · 10 秒级"), ("看建议后重判", "17/20 · 38 秒")]):
    x = Inches(0.7 + i * 4.1)
    rect(s, x, Inches(1.85), Inches(3.8), Inches(1.2), LIGHT if i < 2 else RGBColor(0xE6, 0xF2, 0xEA))
    tb(s, x + Inches(0.2), Inches(1.95), Inches(3.4), Inches(0.4), lab, 12, SUB)
    tb(s, x + Inches(0.2), Inches(2.35), Inches(3.4), Inches(0.6), v, 20, BLUE, True)
rect(s, Inches(0.7), Inches(3.35), Inches(12.2), Inches(2.2), RGBColor(0xFD, 0xEE, 0xEE))
tb(s, Inches(0.95), Inches(3.5), Inches(11.7), Inches(2.0),
   "盲信偏差 B09：「现在怎么新用户注册注册不了」真实=归档；纯人工判归档（对），模型建议「黄」→ 改判后错。\n"
   "人工纠偏 B03：「骗子太多…什么公司都让注册」真实=黄；纯人工和模型都判归档，人工读出语境改判黄，改对。\n"
   "人工纠偏 B06 / B11：模型分别给归档/红，人工坚持黄（真实黄），避免漏报与过度升级。", 13, INK)
tb(s, Inches(0.7), Inches(5.75), Inches(12), Inches(0.6),
   "诚实披露：盲测「纯人工」阶段由 AI 助手执行、CSV 已标注；人类手写凭证需同学用 audit/工具重做。", 12.5, RED, True)
footer(s, 7)

# ---------- 8 边界与底线
s = prs.slides.add_slide(BLANK)
header(s, "BOUNDARIES", "边界：它是「相似信号排序器」，不是「事实核查员」")
tb(s, Inches(0.7), Inches(1.75), Inches(6.2), Inches(3.8),
   "没采到的混杂变量：\n"
   "  投流/曝光 · 封面 · 账号权重 · 投诉是否属实 · 审核员处置\n\n"
   "错例归因（20 条抽查）：\n"
   "  红降黄 8 条（隐私/已受骗/招转培语义边界）\n"
   "  漏报 6 条（口语短句、谐音「boss直骗」）\n"
   "  误报 6 条（把评价词/建议当投诉词）\n\n"
   "Leakage 与偏差：来源不平衡、时间截面、单方陈述。", 13, INK)
rect(s, Inches(7.0), Inches(1.85), Inches(5.7), Inches(3.6), LIGHT)
tb(s, Inches(7.25), Inches(2.0), Inches(5.2), Inches(0.5), "人工把关底线（不可越过）", 14, RED, True)
tb(s, Inches(7.25), Inches(2.5), Inches(5.2), Inches(2.8),
   "1. 红级必须人工复核（查全只有 0.49）\n"
   "2. 事实核查 / 是否删稿 / 是否上报 → 人工拍板\n"
   "3. 模型只做排序与降噪，不做因果解释\n"
   "4. 外推到其它平台前必须重训\n"
   "5. 投诉是单方陈述，不能当结论", 13, INK)
tb(s, Inches(0.7), Inches(5.85), Inches(12), Inches(0.6),
   "问答准备：① 任何特征列 → text_masked / 来源 / 视角 / 长度，都是分诊时刻可见；② 任意错例 → 见 results/error_cases_20.csv 的错型说明；③ 任意 PR → 见 GitHub PR 记录。", 12, BLUE, True)
footer(s, 8)

OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(str(OUT))
print("saved", OUT, "slides", len(prs.slides.__iter__.__self__._sldIdLst))
