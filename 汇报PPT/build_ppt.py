# -*- coding: utf-8 -*-
"""
生成《WiFi 之眼 · CSI 无感存在检测》项目汇报 PPT（16:9）
设计语言：亮场纸墨 × 暗场测控台（与演示站一致）
"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

# ---------------- 配色 ----------------
PAPER = RGBColor(0xF5, 0xF2, 0xEA)
INK   = RGBColor(0x23, 0x24, 0x2B)
INK2  = RGBColor(0x5B, 0x5D, 0x68)
INK3  = RGBColor(0x8F, 0x8F, 0x96)
LINE  = RGBColor(0xD6, 0xD0, 0xC0)
RED   = RGBColor(0xC3, 0x42, 0x2C)
GREEN = RGBColor(0x1E, 0x73, 0x56)
GOLD  = RGBColor(0xA6, 0x78, 0x2C)
GTINT = RGBColor(0xF3, 0xE2, 0xDE)   # 红底浅色
GTINT2= RGBColor(0xE2, 0xEF, 0xE8)   # 绿底浅色
DARK  = RGBColor(0x0C, 0x0E, 0x13)
DPANEL= RGBColor(0x18, 0x1B, 0x22)
DLINE = RGBColor(0x2B, 0x2F, 0x3A)
DTXT  = RGBColor(0xE8, 0xE6, 0xDF)
DSUB  = RGBColor(0x9A, 0xA0, 0xAE)
AMBER = RGBColor(0xFF, 0xB0, 0x00)
SGRN  = RGBColor(0x3D, 0xDC, 0x84)
SRED  = RGBColor(0xE5, 0x48, 0x4D)

SERIF = "宋体"
SANS  = "微软雅黑"
MONO  = "Consolas"

EMU_IN = 914400
W, H = 13.333, 7.5
ML = 0.6   # 左边距

prs = Presentation()
prs.slide_width  = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]

# ---------------- 基础工具 ----------------
def set_run(r, text, size=12, bold=False, color=INK, font=SANS, italic=False, spacing=None):
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    r.font.name = font
    rPr = r._r.get_or_add_rPr()
    ea = rPr.find(qn('a:ea'))
    if ea is None:
        ea = rPr.makeelement(qn('a:ea'), {})
        rPr.append(ea)
    ea.set('typeface', font)
    if spacing is not None:
        rPr.set('spc', str(int(spacing * 100)))

def tb(slide, x, y, w, h, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    return box, tf

def para(tf, runs, align=PP_ALIGN.LEFT, first=False, space_after=4, line=1.12, **style):
    """runs: str 或 [(text, kwargs), ...]；str 形式可带 style 透传"""
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment = align
    p.space_after = Pt(space_after)
    p.line_spacing = line
    if isinstance(runs, str):
        runs = [(runs, style)]
    for t, kw in runs:
        set_run(p.add_run(), t, **kw)
    return p

def rect(slide, x, y, w, h, fill=None, line_c=None, line_w=0.75, shape=MSO_SHAPE.RECTANGLE, radius=None):
    sp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    sp.shadow.inherit = False
    if fill is None:
        sp.fill.background()
    else:
        sp.fill.solid()
        sp.fill.fore_color.rgb = fill
    if line_c is None:
        sp.line.fill.background()
    else:
        sp.line.color.rgb = line_c
        sp.line.width = Pt(line_w)
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            sp.adjustments[0] = radius
        except Exception:
            pass
    return sp

def text_in_shape(sp, runs, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, line=1.1):
    tf = sp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    if isinstance(runs, str):
        runs = [(runs, {})]
    first = True
    for t, kw in runs:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        p.line_spacing = line
        set_run(p.add_run(), t, **kw)

def slide_new(dark=False):
    s = prs.slides.add_slide(BLANK)
    rect(s, 0, 0, W, H, fill=DARK if dark else PAPER)
    return s

def footer(s, n, dark=False):
    c1, c2 = (DSUB, DSUB) if dark else (INK3, INK3)
    _, tf = tb(s, ML, 7.12, 6, 0.3)
    para(tf, "WiFi 之眼 · CSI 无感存在感知", size=9, color=c1, font=MONO, first=True, space_after=0)
    _, tf2 = tb(s, W - ML - 1.2, 7.12, 1.2, 0.3)
    para(tf2, "%02d / 13" % n, size=9, color=c2, font=MONO, align=PP_ALIGN.RIGHT, first=True, space_after=0)

def header(s, no, kicker, title, dark=False, sub=None):
    ink, ink2, red = (DTXT, DSUB, AMBER) if dark else (INK, INK2, RED)
    _, tf = tb(s, ML, 0.42, 8, 0.3)
    para(tf, [(no + " · " + kicker, dict(size=10, color=red, font=MONO, bold=True))], first=True, space_after=0)
    rect(s, ML, 0.52, 0.16, 0.16, fill=red)
    _, tf = tb(s, ML + 0.28, 0.80, 11.5, 0.75)
    para(tf, title, size=30, bold=True, color=ink, font=SERIF, first=True, space_after=0)
    if sub:
        _, tf = tb(s, ML, 1.42, 11.5, 0.3)
        para(tf, sub, size=11.5, color=ink2, first=True, space_after=0)

def wave(s, x, y, w, n=40, dark=False, hmax=0.5):
    """信号波装饰：一排小竖条"""
    bw = w / n
    import math
    for i in range(n):
        hh = hmax * (0.35 + 0.65 * abs(math.sin(i * 0.55)))
        c = AMBER if (dark and i % 7 == 3) else (RED if i % 9 == 4 else (DLINE if dark else LINE))
        rect(s, x + i * bw, y - hh / 2, bw * 0.55, hh, fill=c)

# ================================================================
# S1 封面
# ================================================================
s = slide_new()
rect(s, ML, 0.6, 0.3, 0.3, fill=RED)
_, tf = tb(s, ML + 0.42, 0.66, 10, 0.3)
para(tf, "WI-FI EYE · CSI OCCUPANCY SENSING · 6B514 实验组", size=11, color=INK2, font=MONO, first=True, space_after=0)
_, tf = tb(s, ML, 1.25, 12, 1.9)
para(tf, "WiFi 之眼", size=58, bold=True, color=INK, font=SERIF, first=True, space_after=6)
para(tf, "基于信道状态信息的无感存在检测 —— 项目阶段性汇报", size=22, color=INK2, font=SERIF)
rect(s, ML, 3.55, 0.3, 0.3, fill=RED)
_, tf = tb(s, ML + 0.45, 3.52, 11.5, 0.6)
para(tf, "不装摄像头，WiFi 信号也能知道房间里有没有人。", size=19, bold=True, color=INK, first=True, space_after=0)
chips = ["零图像 · 隐私友好", "无感被动 · 无需穿戴", "单节点成本 ≈ ¥30"]
cx = ML
for c in chips:
    wchip = 0.42 + 0.145 * len(c)
    sp = rect(s, cx, 4.45, wchip, 0.44, fill=None, line_c=INK2, line_w=1)
    text_in_shape(sp, c, anchor=MSO_ANCHOR.MIDDLE)
    sp.text_frame.paragraphs[0].runs[0].font.size = Pt(11.5)
    sp.text_frame.paragraphs[0].runs[0].font.color.rgb = INK2
    cx += wchip + 0.25
wave(s, ML, 6.55, 12.13, n=60, hmax=0.55)
_, tf = tb(s, ML, 7.0, 12, 0.3)
para(tf, "CSI Occupancy Lab · 5 人小组 · 2026-11-17", size=10.5, color=INK3, font=MONO, first=True, space_after=0)

# ================================================================
# S2 问题与答案
# ================================================================
s = slide_new()
header(s, "SEC. 01", "PROBLEM", "房间里有没有人？", sub="一个高频需求，两种技术路线")
scenes = [
    ("自习座位", "是否被占用，学生找座不扑空"),
    ("独居老人", "是否在家、活动是否规律"),
    ("会议室 / 办公室", "无人时空调照明是否该关"),
]
yy = 1.85
_, tf = tb(s, ML, yy, 5.2, 1.6)
para(tf, "三个真实需求场景", size=13, bold=True, color=INK, first=True, space_after=8)
for name, d in scenes:
    para(tf, [("▪ ", dict(size=12, color=RED, bold=True)),
              (name + "　", dict(size=12.5, color=INK, bold=True)),
              (d, dict(size=11.5, color=INK2))], space_after=6)
# 中间箭头
sp = rect(s, 6.0, 2.4, 1.2, 0.5, fill=INK)
text_in_shape(sp, "答案 →", anchor=MSO_ANCHOR.MIDDLE)
sp.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
sp.text_frame.paragraphs[0].runs[0].font.color.rgb = PAPER
_, tf = tb(s, 7.35, 1.85, 5.4, 1.7)
para(tf, "WiFi CSI 方案", size=13, bold=True, color=RED, first=True, space_after=8)
para(tf, "人在空间中活动会扰动 WiFi 信号的多径传播。用 ESP32 节点以 100 Hz 采集信道状态信息，判断「有效检测区域内是否有人」。", size=11.5, color=INK2, line=1.3)
# 对比表
rows = [
    ("隐私", "记录画面，泄露即事故", "零图像，只输出「有人 / 无人」"),
    ("身份", "看得见是谁", "不知道是谁——天然不存在"),
    ("穿戴", "无需穿戴", "无感被动，不打扰生活"),
    ("环境", "黑暗 / 遮挡下识别率下降", "不受光照、遮挡、烟雾影响"),
    ("成本", "摄像头 + 算力 + 存储", "单节点 ≈ ¥30 · 模型 149 KB 端侧推理"),
]
ty = 4.05
rect(s, ML, ty, 12.13, 0.4, fill=INK)
for j, t in enumerate(["维度", "摄像头方案", "我们的 CSI 方案"]):
    _, tf = tb(s, ML + (0 if j == 0 else 1.6) + (j * 4.04 if j else 0), ty + 0.06, 4.0, 0.3)
    para(tf, t, size=12, bold=True, color=PAPER, first=True, space_after=0, align=PP_ALIGN.LEFT if j == 0 else PP_ALIGN.LEFT)
row_h = 0.5
for i, (k, a, b) in enumerate(rows):
    ry = ty + 0.4 + i * row_h
    if i % 2 == 0:
        rect(s, ML, ry, 12.13, row_h, fill=RGBColor(0xEF, 0xEA, 0xDD))
    rect(s, ML, ry, 12.13, row_h, fill=None, line_c=LINE, line_w=0.5)
    _, tf = tb(s, ML + 0.15, ry + 0.13, 1.6, 0.3)
    para(tf, k, size=12, bold=True, color=INK, first=True, space_after=0)
    _, tf = tb(s, ML + 1.7, ry + 0.11, 4.1, 0.34)
    para(tf, [("✕ ", dict(size=12, color=RED, bold=True)), (a, dict(size=11, color=INK2))], first=True, space_after=0)
    _, tf = tb(s, ML + 6.0, ry + 0.11, 6.0, 0.34)
    para(tf, [("✓ ", dict(size=12, color=GREEN, bold=True)), (b, dict(size=11, color=INK, bold=(i == 0)))], first=True, space_after=0)
footer(s, 2)

# ================================================================
# S3 技术路线
# ================================================================
s = slide_new()
header(s, "SEC. 02", "PIPELINE", "从信号波动到「有人」", sub="ESP32 以 100 Hz 记录信号扰动，五步完成一次判定")
steps = [
    ("1", "采集 CSI", "ESP32 · 100 Hz", "接收端持续采集信道状态信息，取 64 条子载波振幅序列", "64 SUBCARRIERS"),
    ("2", "滑窗切分", "Sliding Window", "每 2 秒一个判定窗口，首尾各裁 1 秒，避开进出瞬间抖动", "2S · ~200 帧"),
    ("3", "特征提取", "Feature Engineering", "相对振幅的 std、平均绝对差分、极差、差分 std", "64 × 4 = 256 维"),
    ("4", "随机森林", "Random Forest", "200 棵决策树投票，输出 0–1 存在概率分数", "200 TREES · 4,190 NODES"),
    ("5", "判定输出", "Decision", "分数 ≥ 0.5 判「有人」，驱动设备控制与告警", "149 KB · 端侧推理"),
]
bx = 0.55
bw = 2.28
gap = 0.17
for i, (no, t, en, d, num) in enumerate(steps):
    x = bx + i * (bw + gap)
    rect(s, x, 1.9, bw, 3.4, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE, line_w=1)
    rect(s, x, 1.9, bw, 0.08, fill=RED if i == 4 else INK)
    _, tf = tb(s, x + 0.15, 2.12, bw - 0.3, 0.4)
    para(tf, [("STEP " + no, dict(size=11, color=RED, font=MONO, bold=True))], first=True, space_after=0)
    _, tf = tb(s, x + 0.15, 2.5, bw - 0.3, 0.45)
    para(tf, t, size=17, bold=True, color=INK, font=SERIF, first=True, space_after=0)
    _, tf = tb(s, x + 0.15, 2.92, bw - 0.3, 0.3)
    para(tf, en, size=9.5, color=INK3, font=MONO, first=True, space_after=0)
    _, tf = tb(s, x + 0.15, 3.3, bw - 0.3, 1.25)
    para(tf, d, size=10.5, color=INK2, first=True, space_after=0, line=1.25)
    rect(s, x + 0.15, 4.75, bw - 0.3, 0.02, fill=LINE)
    _, tf = tb(s, x + 0.15, 4.83, bw - 0.3, 0.35)
    para(tf, num, size=10.5, color=RGBColor(0x31, 0x54, 0x7A), font=MONO, bold=True, first=True, space_after=0)
    if i < 4:
        _, tf = tb(s, x + bw - 0.02, 3.4, gap + 0.04, 0.4)
        para(tf, "→", size=16, color=INK3, first=True, space_after=0, align=PP_ALIGN.CENTER)
rect(s, ML, 5.7, 12.13, 0.72, fill=INK)
_, tf = tb(s, ML + 0.3, 5.88, 11.6, 0.4)
para(tf, "模型以 149 KB JSON 导出 —— 浏览器 / 嵌入式端直接推理，零后端、零云依赖", size=13, bold=True, color=PAPER, first=True, space_after=0)
wave(s, ML, 6.75, 12.13, n=60, hmax=0.3)
footer(s, 3)

# ================================================================
# S4 成果总览（时间线）
# ================================================================
s = slide_new()
header(s, "SEC. 03", "MILESTONES", "八周冲刺：一条完整链路", sub="从第一轮空场数据到应用演示站")
ms = [
    ("10-17", "首轮采集", "30s 空场，链路打通", True),
    ("10-21", "七场景", "6B514 场景探索", False),
    ("10-29", "跨场景", "图书馆 3F 探索", False),
    ("11-03", "正式数据集", "20 段录制冻结", True),
    ("11-03", "模型 v9", "200 树随机森林", True),
    ("11-04", "材料上库", "GitHub 全部交付", False),
    ("11-12", "模型导出", "149 KB 浏览器端", False),
    ("11-16", "应用演示站", "四场景演示", True),
]
rect(s, ML + 0.4, 3.35, 11.5, 0.03, fill=INK)
n = len(ms)
for i, (date, t, d, key) in enumerate(ms):
    x = ML + 0.55 + i * (11.4 / (n - 1))
    rect(s, x - 0.03, 3.28, 0.12, 0.17, fill=RED if key else INK)
    _, tf = tb(s, x - 0.75, 2.6, 1.5, 0.3)
    para(tf, date, size=12, bold=True, color=RED if key else INK, font=MONO, first=True, space_after=0, align=PP_ALIGN.CENTER)
    _, tf = tb(s, x - 0.75, 2.86, 1.5, 0.3)
    para(tf, t, size=11, bold=True, color=INK, first=True, space_after=0, align=PP_ALIGN.CENTER)
    _, tf = tb(s, x - 1.0, 3.62, 2.0, 0.55)
    para(tf, d, size=9.5, color=INK3, first=True, space_after=0, align=PP_ALIGN.CENTER)
# 底部三块总结
cards = [
    ("真机数据", "四轮采集 · 20 段正式录制"),
    ("模型", "78% → 84.3% → v9"),
    ("交付", "实验台 + 演示站 + 仓库"),
]
cx = ML
for t, d in cards:
    rect(s, cx, 4.9, 3.9, 1.25, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
    _, tf = tb(s, cx + 0.25, 5.1, 3.4, 0.4)
    para(tf, t, size=16, bold=True, color=RED, font=SERIF, first=True, space_after=2)
    _, tf = tb(s, cx + 0.25, 5.55, 3.4, 0.4)
    para(tf, d, size=12, color=INK2, first=True, space_after=0)
    cx += 4.15
footer(s, 4)

# ================================================================
# S5 数据采集
# ================================================================
s = slide_new()
header(s, "SEC. 04", "DATA", "四轮真机采集", sub="ESP32-C6 + ESPectre Native 3.0.0 · 路由器 NovaLab-Test（2.4 GHz · 信道 11）")
rounds = [
    ("10-17", "链路打通", "30 秒空场数据，采集-导出-分析全流程跑通"),
    ("10-21", "6B514 七场景", "教室内多活动场景探索"),
    ("10-29", "图书馆 3F", "跨场景探索（未入训练集）"),
    ("11-03", "正式数据集", "无人 / 玩电脑 / 走动 / 门外走动 × 5 段 = 20 段，含视频与照片"),
]
yy = 1.95
for i, (d, t, desc) in enumerate(rounds):
    rect(s, ML, yy, 6.2, 1.0, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
    _, tf = tb(s, ML + 0.2, yy + 0.12, 1.5, 0.35)
    para(tf, d, size=12, bold=True, color=RED, font=MONO, first=True, space_after=0)
    _, tf = tb(s, ML + 0.2, yy + 0.42, 5.8, 0.5)
    para(tf, [(t + "　", dict(size=12.5, bold=True, color=INK)), (desc, dict(size=10.5, color=INK2))], first=True, space_after=0, line=1.15)
    yy += 1.18
# 右侧大数字带
stats = [("20", "段", "正式录制"), ("82,980", "帧", "原始 CSI 帧"), ("13.8", "分钟", "有效时长"), ("6", "类", "活动类型")]
sx, sy = 7.3, 1.95
rect(s, sx, sy, 5.4, 0.6, fill=INK)
_, tf = tb(s, sx + 0.2, sy + 0.14, 5, 0.3)
para(tf, "正式数据集（第 9 版）", size=12.5, bold=True, color=PAPER, first=True, space_after=0)
for i, (num, unit, lab) in enumerate(stats):
    bx = sx + i * 1.35
    _, tf = tb(s, bx + 0.05, sy + 0.85, 1.3, 0.8)
    para(tf, [(num, dict(size=30, bold=True, color=RED if i != 3 else INK, font=MONO)),
              (" " + unit, dict(size=13, color=INK3, font=MONO))], first=True, space_after=2)
    _, tf = tb(s, bx + 0.05, sy + 1.75, 1.3, 0.3)
    para(tf, lab, size=10, color=INK3, first=True, space_after=0)
rect(s, sx, sy + 2.35, 5.4, 0.9, fill=GTINT2, line_c=GREEN, line_w=1)
_, tf = tb(s, sx + 0.2, sy + 2.5, 5.0, 0.6)
para(tf, [("标签质量：", dict(size=12, bold=True, color=GREEN)),
          ("画线标注 + 视频对齐逐窗核对", dict(size=12, color=INK))], first=True, space_after=0)
_, tf = tb(s, sx + 0.2, sy + 2.82, 5.0, 0.3)
para(tf, "每个 2 秒窗口的标签真实可信，训练 / 验证严格防泄漏", size=10, color=INK2, first=True, space_after=0)
rect(s, ML, 6.0, 12.13, 0.72, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
_, tf = tb(s, ML + 0.25, 6.18, 11.6, 0.4)
para(tf, [("自研采集工具链：", dict(size=12, bold=True, color=INK)),
          ("Web 控制台下发采集参数 · 真机链路 5 处补丁 · 数据导出与协议调试", dict(size=11.5, color=INK2))], first=True, space_after=0)
footer(s, 5)

# ================================================================
# S6 模型与指标
# ================================================================
s = slide_new()
header(s, "SEC. 05", "MODEL", "模型演进与当前指标", sub="随机森林 200 棵树 · 深度 5 · 256 维特征 · 2 秒窗口")
# 版本演进
_, tf = tb(s, ML, 1.95, 5.6, 0.35)
para(tf, "版本演进", size=13, bold=True, color=INK, first=True, space_after=0)
vers = [("Model_v2", "78%", "可行性验证"), ("detector_v1", "84.3%", "特征与流程成型"), ("Model_v9（当前）", "—", "20 段全量 · 200 树 · 类别平衡")]
vy = 2.32
for i, (v, acc, d) in enumerate(vers):
    rect(s, ML, vy, 5.6, 0.62, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
    _, tf = tb(s, ML + 0.18, vy + 0.14, 2.6, 0.35)
    para(tf, v, size=12, bold=True, color=INK if i < 2 else RED, first=True, space_after=0)
    _, tf = tb(s, ML + 2.9, vy + 0.14, 1.1, 0.35)
    para(tf, acc, size=12, bold=True, color=INK, font=MONO, first=True, space_after=0)
    _, tf = tb(s, ML + 4.0, vy + 0.14, 1.55, 0.35)
    para(tf, d, size=9.5, color=INK3, first=True, space_after=0)
    vy += 0.74
# 右侧大数字
big = [("98.6%", "准确率 Accuracy"), ("98.8%", "平衡准确率 Balanced"), ("0 例", "无人误报有人 FP"), ("5 例", "有人漏报无人 FN")]
bx0, by0 = 7.2, 1.95
for i, (num, lab) in enumerate(big):
    bx = bx0 + (i % 2) * 3.05
    by = by0 + (i // 2) * 1.5
    rect(s, bx, by, 2.9, 1.35, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
    rect(s, bx, by, 0.07, 1.35, fill=RED if i < 2 else GREEN)
    _, tf = tb(s, bx + 0.22, by + 0.18, 2.6, 0.7)
    para(tf, num, size=32, bold=True, color=RED if i < 2 else GREEN, font=MONO, first=True, space_after=2)
    _, tf = tb(s, bx + 0.22, by + 0.92, 2.6, 0.3)
    para(tf, lab, size=10.5, color=INK2, first=True, space_after=0)
# 混淆矩阵
_, tf = tb(s, ML, 4.7, 5.6, 0.35)
para(tf, "混淆矩阵（绿 = 正确 · 红 = 错误）", size=13, bold=True, color=INK, first=True, space_after=0)
cmx, cmy = ML, 5.05
cw = 1.35
def cm_cell(x, y, t, fill):
    rect(s, x, y, cw, 0.6, fill=fill, line_c=LINE)
    _, tf = tb(s, x, y + 0.13, cw, 0.35)
    para(tf, t, size=15, bold=True, color=INK, font=MONO, first=True, space_after=0, align=PP_ALIGN.CENTER)
def cm_lab(x, y, t):
    _, tf = tb(s, x, y + 0.18, cw, 0.3)
    para(tf, t, size=9.5, color=INK3, first=True, space_after=0, align=PP_ALIGN.CENTER)
cm_lab(ML + cw, 4.72, "预测 · 有人")
cm_lab(ML + cw * 2, 4.72, "预测 · 无人")
cm_lab(ML - 0.15, 5.05, "实际 · 有人")
cm_lab(ML - 0.15, 5.65, "实际 · 无人")
cm_cell(ML + cw, 5.05, "198", GTINT2)
cm_cell(ML + cw * 2, 5.05, "5", GTINT)
cm_cell(ML + cw, 5.65, "0", GTINT)
cm_cell(ML + cw * 2, 5.65, "142", GTINT2)
# 右下方：工程说明
rect(s, 7.2, 4.7, 5.45, 1.6, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
_, tf = tb(s, 7.45, 4.88, 5.0, 1.3)
para(tf, "工程要点", size=12.5, bold=True, color=INK, first=True, space_after=5)
for t in ["▪ 训练 / 验证严格隔离，防数据泄漏", "▪ 模型 149 KB JSON 导出，浏览器端推理", "▪ 自检对拍：浏览器推理与 Python 侧逐位一致"]:
    para(tf, t, size=11, color=INK2, space_after=3)
footer(s, 6)

# ================================================================
# S7 口径声明（诚实页）
# ================================================================
s = slide_new()
header(s, "SEC. 06", "HONESTY", "关于指标，我们如实说明")
rect(s, ML, 2.0, 12.13, 3.6, fill=RGBColor(0xFB, 0xF6, 0xE8), line_c=GOLD, line_w=1.5)
rect(s, ML, 2.0, 12.13, 0.09, fill=GOLD)
_, tf = tb(s, ML + 0.5, 2.35, 11.1, 0.6)
para(tf, "诚实声明", size=24, bold=True, color=GOLD, font=SERIF, first=True, space_after=0)
_, tf = tb(s, ML + 0.5, 3.05, 11.1, 2.4)
para(tf, "v9 将全部 20 段录制用于训练，没有独立留出测试集。", size=16, bold=True, color=INK, first=True, space_after=10)
para(tf, "因此 98.6% 等指标为训练集内拟合数字，不代表盲测泛化性能——我们不把它当作泛化准确率来宣传。", size=13.5, color=INK2, space_after=10)
para(tf, "该口径已同步写入实验台、演示站与仓库 README，所有展示材料未做夸大处理；独立测试集（跨天 / 跨房间盲测）已列入下一阶段计划。", size=13.5, color=INK2, space_after=0, line=1.3)
_, tf = tb(s, ML, 6.1, 12.13, 0.5)
para(tf, "评审提示：本项目最大的已知短板 = 泛化验证缺失，最大亮点 = 对短板的诚实披露。", size=12.5, bold=True, color=GOLD, first=True, space_after=0, align=PP_ALIGN.CENTER)
footer(s, 7)

# ================================================================
# S8 应用演示站（暗场）
# ================================================================
s = slide_new(dark=True)
header(s, "SEC. 07", "DEMO", "应用价值演示站", dark=True,
       sub="单文件零依赖 · 亮场白皮书 × 暗场测控台 · 一屏装下无需滚动")
sc = [
    ("01", "独居老人守护", "守护状态 / 活动记录 / 家属端通知"),
    ("02", "智慧教室自习座", "座位状态 / 楼层大屏 / 占座规则"),
    ("03", "楼宇节能", "设备控制 / 能耗对比 / 碳减排累计"),
    ("04", "夜间安防", "门磁联动 / 告警升级链 / 夜间报告"),
]
for i, (no, t, d) in enumerate(sc):
    bx = ML + (i % 2) * 6.16
    by = 1.95 + (i // 2) * 1.55
    rect(s, bx, by, 6.0, 1.4, fill=DPANEL, line_c=DLINE)
    rect(s, bx, by, 0.08, 1.4, fill=AMBER)
    _, tf = tb(s, bx + 0.3, by + 0.2, 5.5, 0.5)
    para(tf, [(no + "  ", dict(size=15, bold=True, color=AMBER, font=MONO)),
              (t, dict(size=17, bold=True, color=DTXT, font=SERIF))], first=True, space_after=2)
    _, tf = tb(s, bx + 0.3, by + 0.78, 5.5, 0.45)
    para(tf, d, size=11.5, color=DSUB, first=True, space_after=0)
pts = [
    "判定数字 100% 真实：v9 模型对 6B514 真实录制的 345 个窗口输出，按剧情回放",
    "核心亮点：「门外有人经过 → 判定仍为无人」，直观演示有效区域感知不误报",
    "演示节奏：每场景约 40 秒一轮 · 状态切换果断 · 跳段 / 倍速 · 滚动吸附翻页",
]
yy = 5.2
for p in pts:
    _, tf = tb(s, ML + 0.2, yy, 12, 0.35)
    para(tf, [("▪ ", dict(size=12, color=AMBER, bold=True)), (p, dict(size=12.5, color=DTXT))], first=True, space_after=0)
    yy += 0.42
footer(s, 8, dark=True)

# ================================================================
# S9 四场景功能（暗场）
# ================================================================
s = slide_new(dark=True)
header(s, "SEC. 08", "SCENARIOS", "四个场景，一套感知", dark=True,
       sub="同一套「有效区域占据检测」接入不同业务逻辑，即成为不同产品")
feat = [
    ("独居老人守护", "屋内状态 / 离家计时 / 连续静坐 / 门口经过计数", "家属端通知流 · 异常逐级提醒"),
    ("智慧教室自习座", "座位实时状态 / 楼层大屏联动 / 时段使用率", "预约未到自动释放 · 暂离限时保留"),
    ("楼宇节能", "空调 / 照明 / 新风随判定自动控制", "能耗对比柱图 · 省电与碳减排折算"),
    ("夜间安防", "设防状态 / 门磁联动 / 事件审计", "告警升级链：店主 → 保安室 → 现场"),
]
yy = 1.95
for i, (t, a, b) in enumerate(feat):
    rect(s, ML, yy, 12.13, 0.95, fill=DPANEL, line_c=DLINE)
    _, tf = tb(s, ML + 0.25, yy + 0.12, 2.6, 0.7)
    para(tf, t, size=15, bold=True, color=DTXT, font=SERIF, first=True, space_after=0)
    _, tf = tb(s, ML + 3.0, yy + 0.12, 5.4, 0.7)
    para(tf, a, size=11.5, color=DSUB, first=True, space_after=0)
    _, tf = tb(s, ML + 8.5, yy + 0.12, 3.6, 0.7)
    para(tf, [("→ ", dict(size=11, color=AMBER, bold=True)), (b, dict(size=11, color=AMBER))], first=True, space_after=0)
    yy += 1.08
rect(s, ML, yy + 0.05, 12.13, 0.85, fill=DPANEL, line_c=AMBER, line_w=1.2)
_, tf = tb(s, ML + 0.3, yy + 0.2, 11.5, 0.55)
para(tf, [("核心亮点　", dict(size=14, bold=True, color=AMBER)),
          ("门外有人经过 → 判定仍「无人」—— 感知的是区域，不是边界", dict(size=14, bold=True, color=DTXT))], first=True, space_after=0)
footer(s, 9, dark=True)

# ================================================================
# S10 项目亮点
# ================================================================
s = slide_new()
header(s, "SEC. 09", "HIGHLIGHTS", "五个亮点")
hls = [
    ("产品化立场", "从需求出发选择「只感知存在、不记录画面」的技术路线，而非单纯算法竞赛"),
    ("端到端完整链路", "自研采集 → 真机四轮数据 → 训练 → 149 KB 端侧模型 → 实验台 → 演示站"),
    ("低成本可落地", "单节点约 30 元、零云依赖，成本结构真实可部署"),
    ("区域级判定", "不是边界触发而是区域占据——门外经过不误报，演示中反复强调"),
    ("工程规范", "防泄漏、标签核对、数据口径诚实披露、GitHub 全程留痕、分工署名清晰"),
]
yy = 1.95
for i, (t, d) in enumerate(hls):
    rect(s, ML, yy, 12.13, 0.88, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
    _, tf = tb(s, ML + 0.25, yy + 0.14, 1.1, 0.6)
    para(tf, "0%d" % (i + 1), size=26, bold=True, color=RED, font=MONO, first=True, space_after=0)
    _, tf = tb(s, ML + 1.4, yy + 0.13, 2.6, 0.6)
    para(tf, t, size=15, bold=True, color=INK, font=SERIF, first=True, space_after=0)
    _, tf = tb(s, ML + 4.1, yy + 0.16, 8.0, 0.6)
    para(tf, d, size=12, color=INK2, first=True, space_after=0, line=1.2)
    yy += 1.0
footer(s, 10)

# ================================================================
# S11 不足与计划
# ================================================================
s = slide_new()
header(s, "SEC. 10", "NEXT", "不足与下一步计划")
rect(s, ML, 1.95, 5.9, 3.4, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
rect(s, ML, 1.95, 5.9, 0.08, fill=RED)
_, tf = tb(s, ML + 0.3, 2.15, 5.3, 0.5)
para(tf, "当前不足", size=16, bold=True, color=RED, font=SERIF, first=True, space_after=6)
for t in ["无独立测试集——泛化能力尚未验证（唯一且最重要的缺口）",
          "跨房间、跨天、跨人群的鲁棒性未知",
          "多区域定位、人数估计、跌倒检测等延伸能力尚未开展"]:
    para(tf, "✕　" + t, size=12, color=INK2, space_after=8, line=1.2)
rect(s, 6.85, 1.95, 5.9, 3.4, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
rect(s, 6.85, 1.95, 5.9, 0.08, fill=GREEN)
_, tf = tb(s, 7.15, 2.15, 5.3, 0.5)
para(tf, "下一步计划", size=16, bold=True, color=GREEN, font=SERIF, first=True, space_after=6)
plans = [("独立测试集采集（第一优先）", "跨天 / 跨房间盲测，发布真实泛化指标"),
         ("答辩准备", "演示站细节打磨 · 答辩脚本演练"),
         ("探索方向", "跌倒检测（CSI 姿态特征）· 与门磁等多传感融合")]
for t, d in plans:
    para(tf, [("✓　" + t, dict(size=12, bold=True, color=INK)), ("", dict())], space_after=2)
    para(tf, "　　" + d, size=10.5, color=INK3, space_after=7)
_, tf = tb(s, ML, 5.75, 12.13, 0.6)
para(tf, "时间安排：独立采集 + 泛化指标发布，计划在最终答辩前完成。", size=12.5, bold=True, color=GOLD, first=True, space_after=0, align=PP_ALIGN.CENTER)
footer(s, 11)

# ================================================================
# S12 团队分工
# ================================================================
s = slide_new()
header(s, "SEC. 11", "TEAM", "团队分工", sub="四轮数据采集与数据分析为全组共同完成")
team = [
    ("倪世豫", "shiyudev", "工具链开发（espectre_csi/scripts/tests）· 真机链路打通与检测试运行 · 真机补丁 · PRD/提案合写 · 实验计划 · 周会工作分解 · 场地记录 · 仓库维护"),
    ("颜子程", "elmetaph", "全部模型训练（v2 / detector_v1 / v8 / v9）· 防泄漏 · 画线标注与逐窗核对 · 官方工具适配 · PRD/提案合写"),
    ("王悦为", "wil749", "实验台 UI"),
    ("何储安", "Serena-Hca", "成果展示 PPT · 数据分析报告 · Web 控制台开发与协议资料整理参与"),
    ("刘羽萱", "Emily-liu00", "成果展示 PPT · 数据分析报告 · Web 控制台开发与协议资料整理参与"),
]
yy = 1.95
for i, (n, gh, d) in enumerate(team):
    rect(s, ML, yy, 12.13, 0.82, fill=RGBColor(0xFA, 0xF8, 0xF2), line_c=LINE)
    _, tf = tb(s, ML + 0.25, yy + 0.1, 1.5, 0.55)
    para(tf, n, size=15, bold=True, color=INK, font=SERIF, first=True, space_after=0)
    _, tf = tb(s, ML + 0.25, yy + 0.52, 1.5, 0.25)
    para(tf, gh, size=9, color=INK3, font=MONO, first=True, space_after=0)
    _, tf = tb(s, ML + 2.0, yy + 0.14, 10.0, 0.55)
    para(tf, d, size=11, color=INK2, first=True, space_after=0, line=1.15)
    yy += 0.93
footer(s, 12)

# ================================================================
# S13 结尾
# ================================================================
s = slide_new()
_, tf = tb(s, ML, 2.2, 12, 1.4)
para(tf, "谢谢 · 请评审指正", size=44, bold=True, color=INK, font=SERIF, first=True, space_after=8, align=PP_ALIGN.CENTER)
_, tf = tb(s, ML, 3.6, 12, 0.4)
para(tf, "THANKS · Q&A", size=13, color=INK3, font=MONO, first=True, space_after=0, align=PP_ALIGN.CENTER)
rect(s, 4.4, 4.35, 4.5, 0.55, fill=INK)
_, tf = tb(s, 4.4, 4.46, 4.5, 0.35)
para(tf, "github.com/shiyudev/wifi-csi-presence-detection", size=12, color=PAPER, font=MONO, first=True, space_after=0, align=PP_ALIGN.CENTER)
_, tf = tb(s, ML, 5.25, 12, 0.4)
para(tf, "倪世豫 · 颜子程 · 王悦为 · 何储安 · 刘羽萱", size=13, color=INK2, first=True, space_after=0, align=PP_ALIGN.CENTER)
wave(s, ML, 6.3, 12.13, n=60, hmax=0.5)

OUT = r"C:\Users\倪世豫\Desktop\CSI汇报PPT\CSI项目汇报.pptx"
prs.save(OUT)
print("saved ->", OUT, "| slides:", len(prs.slides._sldIdLst))
