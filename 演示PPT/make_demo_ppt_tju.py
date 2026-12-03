# -*- coding: utf-8 -*-
"""
天津大学专题版演示 PPT —— 北洋蓝 × 北洋金
配色依据: 天津大学视觉形象识别系统(TU VI) 2012 版
  北洋蓝 #00468C (C100 M60 Y0 K30) · 北洋金 #FFC800
  辅助色: 深绿 #005A1E · 紫红 #962800 · 土棕 #7D5014
输出: CSI项目演示_天大版.pptx (同目录)
"""
import json, os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from PIL import Image

# ── 天大配色 ──
BLUE   = "00468C"   # 北洋蓝 (主色)
BLUE_D = "00305F"   # 深北洋蓝 (文字/底)
BLUE_L = "1A5E9E"   # 亮蓝 (装饰)
TINT   = "E8F1F9"   # 蓝底浅色调
GOLD   = "FFC800"   # 北洋金 (强调)
GOLD_T = "FFF6D9"   # 金浅色调
GREEN  = "005A1E"   # 深绿 (完成/正确)
GREEN_T= "EAF5EE"
RED    = "962800"   # 紫红 (问题/漏检)
RED_T  = "F9EEE9"
GRAY   = "8A9AB0"   # 中性灰蓝
GRAY_T = "F1F4F7"
INK    = "1A2733"   # 正文墨色
MUTED  = "64748B"   # 次级文字
LINEC  = "D9E2EC"   # 描边/分隔线
WHITE  = "FFFFFF"

CN   = "微软雅黑"
MONO = "Consolas"

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(ROOT, "..", ".."))
if not os.path.isdir(os.path.join(PROJ, "csi_analysis")):
    PROJ = os.path.abspath(os.path.join(ROOT, ".."))
FIGS = os.path.join(PROJ, "csi_analysis", "figs")
DATA = os.path.join(PROJ, "采集数据")
TMP  = os.path.join(ROOT, "_tmp")
os.makedirs(TMP, exist_ok=True)

W, H = 13.333, 7.5
M = 0.55

try:
    with open(os.path.join(PROJ, "csi_analysis", "summary.json"), encoding="utf-8") as f:
        PKTS = sum(s["packets"] for s in json.load(f))
except Exception:
    PKTS = 36117

prs = Presentation()
prs.slide_width  = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]

def C(hexs): return RGBColor.from_string(hexs)

def new_slide(bg=WHITE):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = C(bg)
    return s

def _set_ea(run, name):
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {})
        rPr.append(ea)
    ea.set("typeface", name)

def style(run, text, size, color, bold=False, font=CN, spacing=None):
    run.text = text
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.color.rgb = C(color)
    f.name = font
    _set_ea(run, CN)
    if spacing is not None:
        run._r.get_or_add_rPr().set("spc", str(int(spacing * 100)))

def tb(slide, x, y, w, h, paras, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, wrap=True):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, runs in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        for r in runs:
            style(p.add_run(), *r)
    return box

def P(text, size, color=INK, bold=False, font=CN, spacing=None):
    return (text, size, color, bold, font, spacing)

def rect(slide, x, y, w, h, fill=WHITE, line=LINEC, radius=0.05, lw=0.75):
    shp = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h))
    if radius:
        shp.adjustments[0] = radius
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid(); shp.fill.fore_color.rgb = C(fill)
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = C(line); shp.line.width = Pt(lw)
    shp.shadow.inherit = False
    return shp

def line(slide, x1, y1, x2, y2, color=LINEC, w=0.75):
    ln = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    ln.line.color.rgb = C(color); ln.line.width = Pt(w)
    ln.shadow.inherit = False
    return ln

def chip(slide, x, y, text, color=BLUE, size=10.5, w=None, fill=None, bold=False, font=MONO):
    if w is None:
        w = 0.28 + sum(0.095 if ord(ch) < 128 else 0.155 for ch in text)
    rect(slide, x, y, w, 0.34, fill=fill or WHITE, line=color, radius=0.5, lw=1.0)
    tb(slide, x, y + 0.015, w, 0.3, [[P(text, size, color, bold, font)]],
       align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, wrap=False)
    return w

def shield(slide, x, y, w, h, fill=WHITE, line_c=GOLD, lw=1.8, char=None, char_color=WHITE, char_size=26):
    """盾形徽记 (风格化校徽替身, 可换成官方 logo 图片)"""
    xs = [0, 1, 1, 0.82, 0.5, 0.18, 0]
    ys = [0.12, 0.12, 0.55, 0.68, 1.0, 0.68, 0.55]
    fb = slide.shapes.build_freeform(Emu(int(x * 914400)), Emu(int(y * 914400)), scale=1.0)
    pts = [(int((x + px * w) * 914400), int((y + py * h) * 914400)) for px, py in zip(xs, ys)]
    fb.add_line_segments(pts, close=True)
    sp = fb.convert_to_shape()
    if fill is None:
        sp.fill.background()
    else:
        sp.fill.solid(); sp.fill.fore_color.rgb = C(fill)
    sp.line.color.rgb = C(line_c); sp.line.width = Pt(lw)
    sp.shadow.inherit = False
    if char:
        tb(slide, x, y + 0.06 * h, w, 0.55 * h, [[P(char, char_size, char_color, True)]],
           align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    return sp

def wave(slide, x, y, w, h, color, n=5, amp=None, lw=1.4):
    amp = amp or h / 2
    fb = slide.shapes.build_freeform(Emu(int(x * 914400)), Emu(int((y + h / 2) * 914400)), scale=1.0)
    pts = []
    seg = w / (n * 2)
    for i in range(n * 2 + 1):
        px = x + i * seg
        py = y + h / 2 + (amp if i % 2 == 0 else -amp)
        pts.append((int(px * 914400), int(py * 914400)))
    fb.add_line_segments(pts, close=False)
    sp = fb.convert_to_shape()
    sp.fill.background()
    sp.line.color.rgb = C(color); sp.line.width = Pt(lw)
    sp.shadow.inherit = False
    return sp

def header(slide, idx, tag, title, sub=None):
    """标准页眉: 金方块 + 北洋蓝标题 + 页码"""
    rect(slide, M, 0.47, 0.14, 0.14, GOLD, None, 0.0)
    tb(slide, M + 0.3, 0.36, 10.5, 0.55, [[P(title, 25, BLUE, True)]])
    tb(slide, W - M - 1.6, 0.47, 1.6, 0.3, [[P(f"{idx:02d} / 11  {tag}", 10, GRAY, False, MONO)]],
       align=PP_ALIGN.RIGHT)
    if sub:
        tb(slide, M + 0.3, 0.95, W - 2 * M, 0.35, [[P(sub, 12.5, MUTED)]])
    line(slide, M, 1.48, W - M, 1.48, LINEC, 1.0)

def footer(slide):
    """页脚: 天大身份条 (官方标识小图)"""
    line(slide, M, 7.06, W - M, 7.06, LINEC, 1.0)
    fw = 2.3
    slide.shapes.add_picture(LOGO, Inches(M), Inches(7.15), Inches(fw), Inches(fw * 444 / 6594))
    tb(slide, M + fw + 0.2, 7.13, 5.5, 0.28, [[P("Wi-Fi CSI 项目演示", 9, GRAY)]])
    tb(slide, W - M - 3.5, 7.15, 3.5, 0.28, [[P("预录演示 · 真机数据", 9, GRAY)]],
       align=PP_ALIGN.RIGHT)

def img_card(slide, x, y, w, src, h=None, border=LINEC):
    im = Image.open(src)
    if h is None:
        h = w * im.size[1] / im.size[0]
    tgt = w / h
    src_a = im.size[0] / im.size[1]
    if src_a > tgt:
        nw = int(im.size[1] * tgt)
        im = im.crop(((im.size[0] - nw) // 2, 0, (im.size[0] + nw) // 2, im.size[1]))
    else:
        nh = int(im.size[0] / tgt)
        im = im.crop((0, (im.size[1] - nh) // 2, im.size[0], (im.size[1] + nh) // 2))
    tmp = os.path.join(TMP, os.path.basename(src))
    im.save(tmp)
    rect(slide, x - 0.04, y - 0.04, w + 0.08, h + 0.08, WHITE, border, 0.0, lw=1.0)
    slide.shapes.add_picture(tmp, Inches(x), Inches(y), Inches(w), Inches(h))
    return h

def stat_tile(slide, x, y, w, num, label, h=1.15):
    rect(slide, x, y, w, h, TINT, LINEC, 0.07)
    tb(slide, x + 0.12, y + 0.13, w - 0.24, 0.52, [[P(num, 29, BLUE, True, MONO)]])
    tb(slide, x + 0.12, y + 0.7, w - 0.24, 0.32, [[P(label, 10.5, MUTED)]])

def num_circle(slide, x, y, d, n, color=BLUE, fill=BLUE, tc=WHITE, size=12):
    c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    c.fill.solid(); c.fill.fore_color.rgb = C(fill)
    c.line.color.rgb = C(color); c.line.width = Pt(1.0)
    c.shadow.inherit = False
    tb(slide, x, y + d / 2 - 0.11, d, 0.24, [[P(str(n), size, tc, True, MONO)]],
       align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

def footer_note(slide, text, y=6.72, color=MUTED, size=10.5):
    tb(slide, M, y, W - 2 * M, 0.3, [[P(text, size, color)]], align=PP_ALIGN.CENTER)

# ════════════════════════════════════════════════════════
# S1 封面 (北洋蓝满版 + 顶部白色校名条)
# ════════════════════════════════════════════════════════
s = new_slide(BLUE)
# 顶部白色校名条: 官方横版标识
LOGO = os.path.join(ROOT, "assets", "tju_logo.jpg")
rect(s, 0, 0, W, 0.8, WHITE, None, 0.0)
rect(s, 0, 0.8, W, 0.035, GOLD, None, 0.0)
lw_logo = 5.2
s.shapes.add_picture(LOGO, Inches(0.55), Inches((0.8 - lw_logo * 444 / 6594) / 2),
                     Inches(lw_logo), Inches(lw_logo * 444 / 6594))
# 校名条右侧标签
chip(s, 8.5, 0.24, "DEMO · 2026.12", GOLD, 10.5, fill=None, bold=True)
chip(s, 10.15, 0.24, "预录演示 · 现场不接设备", BLUE, 10.5, w=2.15, fill=None)
# 右上同心圆
for i, d in enumerate([1.1, 2.1, 3.1]):
    c = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(11.95 - d / 2), Inches(1.6 - d / 2), Inches(d), Inches(d))
    c.fill.background(); c.line.color.rgb = C(BLUE_L); c.line.width = Pt(1.2)
    c.shadow.inherit = False
# 底部波形
wave(s, 4.6, 6.35, 8.7, 0.8, BLUE_L, n=4, lw=1.6)
wave(s, 0.4, 6.75, 6.2, 0.6, "3D7BC0", n=5, lw=1.3)
# 标题区
rect(s, 0.72, 2.3, 1.1, 0.055, GOLD, None, 0.0)
tb(s, 0.7, 2.6, 12, 1.0, [[P("用 Wi-Fi 看见人", 52, WHITE, True)]])
tb(s, 0.72, 3.7, 11.5, 0.45, [[P("基于信道状态信息的室内人体感知 · 软件工程项目演示", 17, "D6E4F5")]])
tb(s, 0.72, 4.5, 11.5, 0.4,
   [[P(f"ESP32-C6 · ESPectre 3.0.0 · 64 子载波 · 100 pps · {PKTS:,} 包", 13.5, GOLD, False, MONO)]])
tb(s, 0.72, 5.02, 11.5, 0.35,
   [[P("数据采集于教室 6B514（2026.10–12）· 二分类 + 三动作分类已完成", 11.5, "B8CFE8")]])
tb(s, 0.72, 5.56, 11.5, 0.4,
   [[P("倪世豫 · 颜子程 · 王悦为 · 何储安 · 刘羽萱", 13.5, WHITE, True)]])

# ════════════════════════════════════════════════════════
# S2 进度总览
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 2, "STATUS", "做到哪了：模型全部完成，剩独立盲测",
       "二分类 + 三动作分类 + v10 实验台 —— 按真实进度汇报")
cards = [
    ("已完成", GREEN, GREEN_T, "二分类 + 三动作分类", "92.4%",
     ["有人/无人：78%（基线 51%）", "动 / 静：84.3% · 误报 5%",
      "动作分类 group-CV 92.4%", "v10 实验台：在场计时 / 历史 / CSV"]),
    ("收尾中", GOLD, GOLD_T, "独立盲测验证", "29 段",
     ["12-02 补采四类 29 段（含空屋基线）", "作动作模型的盲测数据",
      "盲测后出完整评测报告", "演示只展示已验证结果"]),
    ("已交付", GRAY, GRAY_T, "真机链路 + 全流程工具链", "100pps",
     ["采集 100 pps · 0 丢包", "Web 控制台 + 浏览器推理",
      "29 段动作 + 20 段占据录制", "GitHub 仓库完整归档"]),
]
x = M
for tag, color, tint, t, hero, items in cards:
    rect(s, x, 1.95, 3.9, 4.25, tint, LINEC, 0.05)
    rect(s, x, 1.95, 0.09, 4.25, color, None, 0.0)   # 左色条
    chip(s, x + 0.24, 2.2, tag, color, 10.5, w=1.05, fill=WHITE)
    tb(s, x + 0.24, 2.72, 3.5, 0.4, [[P(t, 15.5, INK, True)]])
    tb(s, x + 0.24, 3.28, 3.5, 0.7, [[P(hero, 30, color, True, MONO)]])
    for i, it in enumerate(items):
        tb(s, x + 0.24, 4.22 + i * 0.44, 3.55, 0.42,
           [[P("· ", 12, color, False, MONO), P(it, 11.5, INK)]])
    x += 3.9 + 0.26
footer(s)
footer_note(s, "演示范围：两大分类模型 + v10 实验台，全程真机数据（预录视频）", y=6.45)

# ════════════════════════════════════════════════════════
# S3 为什么 CSI
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 3, "WHY", "不装摄像头：用房间里已有的 Wi-Fi",
       "人一动，反射路径就变，64 个子载波的振幅相位跟着变")
reasons = [
    ("1", "不拍画面", "只有数值，没有图像 —— 卧室、浴室、老人房间都能放"),
    ("2", "不挑光线", "夜里、遮挡、烟雾都不影响无线电链路"),
    ("3", "零穿戴", "人不需要佩戴任何设备，也不需要配合"),
]
y = 1.85
for n, t, d in reasons:
    rect(s, M, y, 4.0, 1.12, WHITE, LINEC, 0.06)
    num_circle(s, M + 0.18, y + 0.3, 0.5, n, size=15)
    tb(s, M + 0.85, y + 0.18, 3.0, 0.4, [[P(t, 15, INK, True)]])
    tb(s, M + 0.85, y + 0.62, 3.05, 0.45, [[P(d, 10.5, MUTED)]])
    y += 1.3
tb(s, M + 0.85, y + 0.02, 4.2, 0.35, [[P("成本：一块 ESP32-C6 板 + 普通 2.4G 路由器", 11, BLUE, False, MONO)]])
img_card(s, 4.95, 1.85, 7.85, os.path.join(FIGS, "fig3_subcarrier.png"))
tb(s, 4.95, 5.95, 7.85, 0.3,
   [[P("真实数据 · 同一条链路：走动时子载波曲线剧烈起伏，空场时近乎平直", 10.5, MUTED)]])
footer(s)

# ════════════════════════════════════════════════════════
# S4 系统架构
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 4, "SYSTEM", "一条链路的四个环节",
       "从原始 CSI 到判定输出，全程真机数据")
steps = [
    ("ESP32-C6", "抓取 CSI", "ESPectre 固件 · ht20"),
    ("CSI 流", "100 pps", "HTTP 流 · 局域网"),
    ("滑动窗口", "特征", "偏差 RMS · 相关性 · 频域峰"),
    ("RF 模型", "每窗口一判", "浏览器推理 · v9 + 动作"),
    ("输出", "motion / idle", "控制台实时显示"),
]
bw, gap = 2.28, 0.17
x = M
for i, (t1, t2, t3) in enumerate(steps):
    rect(s, x, 1.95, bw, 1.35, TINT, BLUE, 0.07, lw=1.2)
    tb(s, x + 0.15, 2.1, bw - 0.3, 0.35, [[P(t1, 13.5, BLUE, True)]])
    tb(s, x + 0.15, 2.5, bw - 0.3, 0.4, [[P(t2, 12.5, INK)]])
    tb(s, x + 0.15, 2.92, bw - 0.3, 0.3, [[P(t3, 9.5, MUTED, False, MONO)]])
    if i < 4:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + bw + 0.015), Inches(2.45), Inches(0.14), Inches(0.32))
        a.fill.solid(); a.fill.fore_color.rgb = C(GOLD); a.line.fill.background()
        a.shadow.inherit = False
    x += bw + gap
notes = [
    ("路由器", "2.4 GHz · WPA2 · 信道 11", "AP 不变，数据才可比"),
    ("Web 控制台", "曲线 / 带标签采集 / 实时检测", "一个页面完成全流程"),
    ("数据纪律", "按文件划分训练 / 测试", "同段数据不跨两边，防泄漏"),
]
x = M
for t1, t2, t3 in notes:
    rect(s, x, 3.95, 3.9, 1.2, WHITE, LINEC, 0.06)
    rect(s, x, 3.95, 3.9, 0.07, GOLD, None, 0.0)   # 顶部金色条
    tb(s, x + 0.2, 4.12, 3.5, 0.35, [[P(t1, 13.5, BLUE, True)]])
    tb(s, x + 0.2, 4.52, 3.5, 0.35, [[P(t2, 11.5, INK)]])
    tb(s, x + 0.2, 4.87, 3.5, 0.3, [[P(t3, 9.5, MUTED)]])
    x += 3.9 + 0.26
tb(s, M, 5.5, W - 2 * M, 0.3,
   [[P("tools: find_device · webui · record · train · run_detector", 10.5, GRAY, False, MONO)]],
   align=PP_ALIGN.CENTER)
footer(s)

# ════════════════════════════════════════════════════════
# S5 数据采集
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 5, "DATA", "7 类场景 × 15 段，100 pps 零丢包",
       "第一次正式采集（2026-10-21 · 教室 6B514）")
stats = [(f"{15}", "采集段数"), (f"{PKTS:,}", "CSI 包"), ("100", "pps 速率"),
         ("0", "丢包"), ("24~28", "秒 / 段")]
tw = 2.26
x = M
for n, l in stats:
    stat_tile(s, x, 1.9, tw, n, l)
    x += tw + 0.17
scenes = ["空场无人", "风扇无人", "玩电脑", "走动", "设备旁挥手", "起身出教室", "门口走"]
x = M
for sc in scenes:
    w_ = 0.1 + len(sc) * 0.185
    chip(s, x, 3.42, sc, BLUE, 10.5, w=w_ + 0.25, fill=TINT)
    x += w_ + 0.25 + 0.22
photos = ["走动1.png", "设备旁挥手1.png", "风扇无人1.png"]
pw = 3.9
x = M
for p in photos:
    img_card(s, x, 4.0, pw, os.path.join(DATA, p))
    x += pw + 0.26
tb(s, M, 6.28, W - 2 * M, 0.3,
   [[P("每段采集都同步记录：现场照片 + 场景标签 + 实时检测预测日志", 10.5, MUTED)]])
footer(s)

# ════════════════════════════════════════════════════════
# S6 信号长什么样
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 6, "SIGNAL", "为什么能分类：动与静的差别肉眼可见",
       "15 段数据全量对比 —— 不是模型玄学，信号本身就在说话")
img_card(s, M, 1.85, 7.55, os.path.join(FIGS, "fig1_motion.png"))
tb(s, M, 5.85, 7.55, 0.3,
   [[P("动态强度（子载波偏差 RMS）· 每段一个柱", 10.5, MUTED)]])
fx = 8.55
finds = [
    (GREEN, "走动 = 基线的 3~4 倍", "动态强度 2.4~3.2 vs 空场 0.82"),
    (GOLD, "风扇有固定指纹", "只在 6.6 Hz 留一个稳定峰，与人体 2~4 Hz 分离 → 可滤除"),
    (RED, "感知范围有边界", "门口走动 ≈ 空场基线 —— 覆盖盲区是下一阶段要补的变量"),
]
y = 1.8
for c, t, d in finds:
    rect(s, fx, y, 4.2, 0.98, WHITE, LINEC, 0.06)
    rect(s, fx, y, 0.08, 0.98, c, None, 0.0)
    tb(s, fx + 0.22, y + 0.12, 3.85, 0.38, [[P(t, 13, INK, True)]])
    tb(s, fx + 0.22, y + 0.5, 3.85, 0.45, [[P(d, 10, MUTED)]])
    y += 1.1
img_card(s, fx, y + 0.08, 3.2, os.path.join(FIGS, "fig4_spectrum.png"))
tb(s, fx, y + 0.08 + 1.59 + 0.05, 3.2, 0.3,
   [[P("频谱 · 风扇 6.6 Hz vs 人体 2~4 Hz", 10, MUTED)]])
footer(s)

# ════════════════════════════════════════════════════════
# S7 二分类结果
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 7, "MODEL", "二分类：两个任务，两套指标",
       "按文件划分训练 / 测试 —— 同段数据不会同时出现在两边")
# 左卡: 有人/无人
rect(s, M, 1.9, 5.9, 3.75, TINT, LINEC, 0.05)
rect(s, M, 1.9, 5.9, 0.07, BLUE, None, 0.0)
chip(s, M + 0.25, 2.15, "Model_v2 · 有人 / 无人", BLUE, 10.5, w=2.55, fill=WHITE)
tb(s, M + 0.25, 2.72, 2.6, 0.75, [[P("78%", 40, BLUE, True, MONO)]])
tb(s, M + 0.25, 3.5, 5.4, 0.3, [[P("准确率 · 多数类基线 51% · 平衡准确率 77%", 11, MUTED)]])
tb(s, M + 0.25, 4.0, 5.4, 0.4,
   [[P("漏检 ", 12.5, INK), P("1", 12.5, RED, True, MONO),
     P(" 例 · 误报 ", 12.5, INK), P("14", 12.5, GOLD, True, MONO),
     P(" 例（主要误差来源）", 12.5, INK)]])
tb(s, M + 0.25, 4.5, 5.4, 0.55,
   [[P("误报集中在风扇场景 —— 把周期性机械运动当成了人，是下一阶段的明确优化目标", 10.5, MUTED)]])
tb(s, M + 0.25, 5.15, 5.4, 0.3, [[P("82 训练窗口 / 68 测试窗口", 10.5, MUTED, False, MONO)]])
# 右卡: 动/静
rect(s, 6.85, 1.9, 5.95, 3.75, GOLD_T, LINEC, 0.05)
rect(s, 6.85, 1.9, 5.95, 0.07, GOLD, None, 0.0)
chip(s, 7.1, 2.15, "detector_v1 · 动 / 静 · MLP", BLUE, 10.5, w=2.85, fill=WHITE)
tb(s, 7.1, 2.72, 2.8, 0.75, [[P("84.3%", 40, BLUE, True, MONO)]])
tb(s, 7.1, 3.5, 5.5, 0.3, [[P("测试准确率 · 误报率 5% · 漏检率 18.5%", 11, MUTED)]])
# 混淆矩阵
mx, my, cell = 7.35, 3.95, 0.78
cm = [[("38", GREEN, "静 → 静"), ("2", GOLD, "静 → 动")],
      [("28", RED, "动 → 静"), ("123", GREEN, "动 → 动")]]
for r, row in enumerate(cm):
    for c_, (n, col, lab) in enumerate(row):
        rect(s, mx + c_ * (cell + 0.1), my + r * (cell + 0.1), cell, cell,
             WHITE, col, 0.1, lw=1.4)
        tb(s, mx + c_ * (cell + 0.1), my + r * (cell + 0.1) + 0.08, cell, 0.42,
           [[P(n, 18, col, True, MONO)]], align=PP_ALIGN.CENTER)
        tb(s, mx + c_ * (cell + 0.1), my + r * (cell + 0.1) + 0.48, cell, 0.28,
           [[P(lab, 8, MUTED)]], align=PP_ALIGN.CENTER)
tb(s, 10.35, 3.95, 2.4, 1.1,
   [[P("静 / 动", 10, MUTED)],
    [P("行 = 实际 · 列 = 预测", 9.5, MUTED)],
    [P("672 窗口 · 15 段真机数据", 10, MUTED, False, MONO)]])
tb(s, 10.35, 5.15, 2.4, 0.3, [[P("RF / SVM 在验证集远不如 MLP", 9.5, MUTED)]])
# 底部提示
rect(s, M, 5.95, W - 2 * M, 0.62, GOLD_T, GOLD, 0.08, lw=1.0)
tb(s, M + 0.3, 6.12, W - 2 * M - 0.6, 0.35,
   [[P("注意：有人/无人 与 动/静 是两个不同任务，标签体系不能混用", 11.5, "7A5B00")]],
   align=PP_ALIGN.CENTER)
footer(s)

# ════════════════════════════════════════════════════════
# S8 演示视频
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 8, "DEMO", "现场演示（预录）",
       "现场环境不可控：信道拥挤、AP 配置、网络权限都是变数 —— 改为播放真机实录")
vw, vh = 8.2, 4.2
vx, vy = (W - vw) / 2, 1.9
rect(s, vx, vy, vw, vh, TINT, BLUE, 0.03, lw=1.5)
cy = vy + vh / 2
circ = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(vx + vw / 2 - 0.55), Inches(cy - 0.55), Inches(1.1), Inches(1.1))
circ.fill.solid(); circ.fill.fore_color.rgb = C(BLUE)
circ.line.color.rgb = C(BLUE); circ.line.width = Pt(1.5)
circ.shadow.inherit = False
tri = s.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, Inches(vx + vw / 2 - 0.16), Inches(cy - 0.22), Inches(0.44), Inches(0.44))
tri.rotation = 90
tri.fill.solid(); tri.fill.fore_color.rgb = C(WHITE); tri.line.fill.background()
tri.shadow.inherit = False
tb(s, vx, vy + vh / 2 + 0.72, vw, 0.35,
   [[P("预录演示视频（真机实录 · 正式演示前完成录制）", 13, BLUE, False, MONO)]],
   align=PP_ALIGN.CENTER)
tb(s, vx, vy + vh / 2 + 1.12, vw, 0.3,
   [[P("视频完成后用 PowerPoint「插入 → 视频 → 此设备」替换本占位说明", 9.5, MUTED)]],
   align=PP_ALIGN.CENTER)
watch = ["① 实时 CSI 波形随动作起伏", "② 有人/无人 + 鼓掌/挥手/打字 判定切换", "③ 全程 100 pps 真机数据"]
x = M
for w_ in watch:
    tb(s, x, 6.42, 3.9, 0.35, [[P(w_, 11.5, BLUE)]], align=PP_ALIGN.CENTER)
    line(s, x + 1.2, 6.86, x + 2.7, 6.86, GOLD, 2.0)
    x += 3.9 + 0.26
footer(s)

# ════════════════════════════════════════════════════════
# S9 踩过的坑
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 9, "ENGINEERING", "真机适配踩的 5 个坑",
       "每一条都是被真实设备打回来的 —— 官方工具链并不开箱即用")
rows = [
    ("403",  "固件 3.0.0 所有接口要求 Origin: https://espectre.dev，否则直接拒绝"),
    ("断流",  "CSI 流说断就断 → 增加自动重连，实时曲线不再崩"),
    ("state", "3.0.0 响应里没有 state 字段 → 兼容处理，就绪等待从 45s 压到 5s"),
    ("NaN",   "恒定子载波使相关性除零 → 只对非常数列求相关，警告刷屏消失"),
    ("409",   "幽灵检测线程占着流不放 → 停止时 join 全部线程并释放"),
]
y = 1.9
for i, (code, desc) in enumerate(rows, 1):
    rect(s, M, y, W - 2 * M, 0.72, WHITE, LINEC, 0.08)
    tb(s, M + 0.22, y + 0.16, 0.5, 0.4, [[P(f"{i:02d}", 15, BLUE, True, MONO)]])
    rect(s, M + 0.78, y + 0.17, 1.35, 0.38, TINT, BLUE, 0.5, lw=1.0)
    tb(s, M + 0.78, y + 0.19, 1.35, 0.34, [[P(code, 12, BLUE, True, MONO)]],
       align=PP_ALIGN.CENTER)
    tb(s, M + 2.4, y + 0.2, W - 2 * M - 2.7, 0.4, [[P(desc, 12.5, INK)]])
    y += 0.86
rect(s, M, y + 0.1, W - 2 * M, 0.55, GOLD_T, GOLD, 0.08, lw=1.0)
tb(s, M, y + 0.2, W - 2 * M, 0.35,
   [[P("教训：真机是唯一的验收标准。模拟器上全绿的流水线，上真机第一天就碎了五次", 11.5, "7A5B00")]],
   align=PP_ALIGN.CENTER)
footer(s)

# ════════════════════════════════════════════════════════
# S10 动作分类 (已完成)
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 10, "ACTION", "最后一块拼图：有人之后，判断在做什么",
       "三动作分类已完成 —— 鼓掌 / 挥手 / 打字，group-CV 92.4%（非独立盲测）")
# 级联流程
flow = [("有人", BLUE, WHITE, 1.35), ("鼓掌", GREEN, INK, 2.28),
        ("挥手", GREEN, INK, 2.28), ("打字", GREEN, INK, 2.28),
        ("动作未知", GRAY, MUTED, 2.28)]
fx = M
for i, (t, c, tc, fw) in enumerate(flow):
    if i == 0:
        rect(s, fx, 1.85, fw, 0.95, BLUE, None, 0.08)
        tb(s, fx, 2.12, fw, 0.4, [[P(t, 14, tc, True)]], align=PP_ALIGN.CENTER)
    else:
        rect(s, fx, 1.85, fw, 0.95, WHITE, c, 0.08, lw=1.2)
        tb(s, fx, 2.12, fw, 0.4, [[P(t, 13.5, tc, True)]], align=PP_ALIGN.CENTER)
    fx += fw
    if i < 4:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(fx + 0.04), Inches(2.17), Inches(0.2), Inches(0.3))
        a.fill.solid(); a.fill.fore_color.rgb = C(GOLD); a.line.fill.background()
        a.shadow.inherit = False
        fx += 0.28
tb(s, M, 3.02, W - 2 * M, 0.35,
   [[P("级联结构：先判「有人」，再分动作 —— 低置信度窗口显示「动作未知」，不伪造第四类", 11, MUTED)]])
# 左: 指标卡
rect(s, M, 3.42, 5.9, 3.15, TINT, LINEC, 0.05)
rect(s, M, 3.42, 5.9, 0.07, BLUE, None, 0.0)
chip(s, M + 0.25, 3.66, "csi-action-rf-v1 · 三动作分类", BLUE, 10.5, w=2.9, fill=WHITE)
tb(s, M + 0.25, 4.14, 2.8, 0.75, [[P("92.4%", 40, BLUE, True, MONO)]])
tb(s, M + 0.25, 4.94, 5.4, 0.3, [[P("group-CV 分组交叉验证（非独立盲测）", 11, MUTED)]])
tb(s, M + 0.25, 5.34, 5.4, 0.3, [[P("29 段录制：鼓掌 10 / 挥手 10 / 打字 9", 11, INK, False, MONO)]])
tb(s, M + 0.25, 5.72, 5.4, 0.3, [[P("343 窗口 · 256 维特征 · 300 棵树 · 2 s 窗", 10.5, MUTED, False, MONO)]])
tb(s, M + 0.25, 6.1, 5.4, 0.3, [[P("随机森林 · 浏览器内推理（与 v10 实验台同款）", 10.5, MUTED)]])
# 右: 混淆矩阵
mx, my, cell, gap = 7.15, 3.6, 0.85, 0.12
cm = [[("111", GREEN), ("6", GOLD), ("2", GOLD)],
      [("3", GOLD), ("99", GREEN), ("10", GOLD)],
      [("3", GOLD), ("2", GOLD), ("107", GREEN)]]
for r, row in enumerate(cm):
    for c_, (n, col) in enumerate(row):
        rect(s, mx + c_ * (cell + gap), my + r * (cell + gap), cell, cell, WHITE, col, 0.1, lw=1.4)
        tb(s, mx + c_ * (cell + gap), my + r * (cell + gap) + 0.14, cell, 0.42,
           [[P(n, 17, col, True, MONO)]], align=PP_ALIGN.CENTER)
tb(s, mx, my - 0.32, cell * 3 + gap * 2, 0.28,
   [[P("列 = 预测（鼓掌 / 挥手 / 打字）", 9.5, MUTED)]], align=PP_ALIGN.CENTER)
tb(s, mx + cell * 3 + gap * 2 + 0.18, my + 0.05, 2.5, 1.4,
   [[P("行 = 实际 · 各类准确率", 9.5, MUTED)],
    [P("鼓掌 93.3%", 11, GREEN, False, MONO)],
    [P("挥手 88.4%", 11, GOLD, False, MONO)],
    [P("打字 95.5%", 11, GREEN, False, MONO)]])
# 底部如实口径
rect(s, M, 6.62, W - 2 * M, 0.42, GOLD_T, GOLD, 0.08, lw=1.0)
tb(s, M, 6.7, W - 2 * M, 0.3,
   [[P("如实口径：92.4% 为 group-CV，非独立盲测 —— 12-02 已补采四类 29 段（含空屋基线）作盲测数据", 10.5, "7A5B00")]],
   align=PP_ALIGN.CENTER)
footer(s)

# ════════════════════════════════════════════════════════
# S11 前景与展望 (最后)
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 11, "OUTLOOK", "做完以后，它可以变成什么",
       "同一个技术内核，换一个安装场景就是另一个产品")
apps = [
    ("独居老人监护", "长时间无活动或异常跌倒时报警", "不拍画面，老人不抵触安装"),
    ("无摄像头安防", "夜间异常移动检测", "适合卧室、更衣区等摄像头禁区"),
    ("智能家居存在感应", "人来开灯、人走关空调", "覆盖范围比红外大，不挑光线"),
    ("教室 / 自习室占用", "空座检测、会议室释放提醒", "一套 AP 覆盖整层楼"),
]
for i, (t, d1, d2) in enumerate(apps):
    cx, cy = M + (i % 2) * 6.24, 1.9 + (i // 2) * 1.85
    rect(s, cx, cy, 5.9, 1.62, WHITE, LINEC, 0.06)
    num_circle(s, cx + 0.22, cy + 0.2, 0.5, i + 1, size=15)
    tb(s, cx + 0.95, cy + 0.22, 4.8, 0.4, [[P(t, 15.5, BLUE, True)]])
    tb(s, cx + 0.95, cy + 0.66, 4.8, 0.4, [[P(d1, 11.5, INK)]])
    tb(s, cx + 0.95, cy + 1.06, 4.8, 0.35, [[P(d2, 10, MUTED)]])
tb(s, M, 6.1, W - 2 * M, 0.35,
   [[P("repo: https://github.com/shiyudev/wifi-csi-presence-detection", 11, GRAY, False, MONO)]], align=PP_ALIGN.CENTER)
tb(s, M, 6.45, W - 2 * M, 0.35, [[P("谢谢 · 欢迎提问", 12, MUTED)]], align=PP_ALIGN.CENTER)
footer(s)

import sys
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "CSI项目演示_天大版.pptx")
prs.save(OUT)
print("saved:", OUT)
