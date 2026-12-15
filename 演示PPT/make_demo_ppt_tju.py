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
FIGS_DEMO = os.path.join(ROOT, "assets", "figs")   # 图书馆玻璃房数据重画的三张图
os.makedirs(TMP, exist_ok=True)

W, H = 13.333, 7.5
M = 0.55

try:
    import glob as _glob
    PKTS = sum(sum(1 for _ in open(f, encoding="utf-8"))
               for f in _glob.glob(os.path.join(PROJ, "采集数据*", "**", "*.jsonl"), recursive=True))
except Exception:
    PKTS = 371049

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
    tb(slide, W - M - 1.6, 0.47, 1.6, 0.3, [[P(f"{idx:02d} / 16  {tag}", 10, GRAY, False, MONO)]],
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
tb(s, 0.7, 2.6, 12, 1.0, [[P("WiFi CSI 存在检测", 52, WHITE, True)]])
tb(s, 0.72, 3.7, 11.5, 0.45, [[P("用 Wi-Fi 看见人 · 软件工程项目演示", 17, "D6E4F5")]])
tb(s, 0.72, 4.5, 11.5, 0.4,
   [[P(f"ESP32-C6 · ESPectre 3.0.0 · 64 子载波 · 100 pps · {PKTS:,} 包", 13.5, GOLD, False, MONO)]])
tb(s, 0.72, 5.02, 11.5, 0.35,
   [[P("有人/无人 · 鼓掌/挥手 · 在场计时 —— 数据采集：6B514 教室 → 图书馆玻璃房（2026.10–12）", 11.5, "B8CFE8")]])
tb(s, 0.72, 5.56, 11.5, 0.4,
   [[P("倪世豫 · 颜子程 · 王悦为 · 何储安 · 刘羽萱", 13.5, WHITE, True)]])

# ════════════════════════════════════════════════════════
# S2 成果一览
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 2, "CAPABILITY", "这套系统能做什么",
       "一块几十块钱的小板子 + 教室已有的路由器 = 无摄像头的人体感知")
cards = [
    ("有人在吗", GREEN, GREEN_T, "有人 / 无人 · 动 / 静", "96.8%",
     ["有人/无人 96.8%（留出测试 60/62 窗）", "动/静 84.3% · 误报 5%",
      "不拍画面 · 零穿戴", "夜间 / 遮挡一样工作"]),
    ("在做什么", GOLD, GOLD_T, "鼓掌 / 挥手", "90.4%",
     ["目标手势检测 90.4%", "级联：先有人，再检手势",
      "打字 → 无目标手势", "实时看板 · 每 2 秒一判"]),
    ("待了多久", BLUE, TINT, "在场计时 · 历史记录", "24/7",
     ["进门计时，出门归档", "历史记录 + 事件日志",
      "一键导出 CSV", "v10 实验台全流程"]),
]
x = M
for tag, color, tint, t, hero, items in cards:
    rect(s, x, 1.95, 3.9, 4.25, tint, LINEC, 0.05)
    rect(s, x, 1.95, 0.09, 4.25, color, None, 0.0)   # 左色条
    chip(s, x + 0.24, 2.2, tag, color, 10.5, w=1.15, fill=WHITE)
    tb(s, x + 0.24, 2.72, 3.5, 0.4, [[P(t, 15.5, INK, True)]])
    tb(s, x + 0.24, 3.28, 3.5, 0.7, [[P(hero, 30, color, True, MONO)]])
    for i, it in enumerate(items):
        tb(s, x + 0.24, 4.22 + i * 0.44, 3.55, 0.42,
           [[P("· ", 12, color, False, MONO), P(it, 11.5, INK)]])
    x += 3.9 + 0.26
footer(s)
footer_note(s, "三个能力 · 全程真机数据 · 预录演示 —— 后面逐页展开", y=6.45)

# ════════════════════════════════════════════════════════
# S3 为什么 CSI
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 3, "WHY", "不装摄像头：用房间里已有的 Wi-Fi",
       "CSI 是 Wi-Fi 信号在房间里留下的「指纹」——人一动，指纹就跟着变")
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
img_card(s, 4.95, 1.85, 7.85, os.path.join(FIGS_DEMO, "fig3_subcarrier.png"))
tb(s, 4.95, 5.95, 7.85, 0.3,
   [[P("真实数据 · 同一条链路：有人走动时曲线剧烈起伏，空场时近乎平直", 10.5, MUTED)]])
footer(s)

# ════════════════════════════════════════════════════════
# S4 系统架构
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 4, "SYSTEM", "一条链路的四个环节",
       "从原始 CSI 到判定输出，全程真机数据")
steps = [
    ("小板子 ESP32-C6", "读 Wi-Fi 信号", "ESPectre 固件 · ht20"),
    ("CSI 流", "每秒 100 次", "局域网传输"),
    ("每 2 秒一个窗口", "算变化特征", "信号变了多少 · 怎么变"),
    ("RF 模型", "每个窗口一判", "本机推理 · V10 + 手势 V11"),
    ("输出", "有人/无人 + 动作", "实验台实时显示"),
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
header(s, 5, "DATA", "六轮采集 · 106 段真机录制",
       "2026.10–12 · 6B514 教室 + 图书馆玻璃房 · 100 pps 链路零丢包")
stats = [("6", "采集轮次"), ("106", "录制段数"), (f"{PKTS / 10000:.1f}万", "CSI 包"),
         ("0", "丢包"), ("~25", "秒 / 段")]
tw = 2.26
x = M
for n, l in stats:
    stat_tile(s, x, 1.9, tw, n, l)
    x += tw + 0.17
scenes = ["空场无人", "玩电脑", "走动", "设备旁挥手", "起身出教室", "门口走"]
x = M
for sc in scenes:
    w_ = 0.1 + len(sc) * 0.185
    chip(s, x, 3.42, sc, BLUE, 10.5, w=w_ + 0.25, fill=TINT)
    x += w_ + 0.25 + 0.22
photos = ["走动1.png", "设备旁挥手1.png", "起身出教室.png"]
pw = 3.9
x = M
for p in photos:
    img_card(s, x, 4.0, pw, os.path.join(DATA, p))
    x += pw + 0.26
tb(s, M, 6.28, W - 2 * M, 0.3,
   [[P("每段采集都同步记录：现场照片 + 场景标签 + 实时检测预测日志", 10.5, MUTED)]])
footer(s)

# ════════════════════════════════════════════════════════
# S6 现场：房间与设备
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 6, "SITE", "现场：图书馆玻璃房与我们的设备",
       "场地演进：教室 6B514（10–11 月采集）→ 图书馆玻璃房（当前场地）—— 固定摆位，数据才可比")
RP = os.path.join(PROJ, "Model_v9", "room_photos")
photos = [("room_01.jpg", "房间全景 · 红圈 = ESP32"),
          ("room_04.jpg", "玩电脑座位 · 红圈 = ESP32"),
          ("room_05.jpg", "路由器 · 绿圈"),
          ("room_02.jpg", "门外相邻区域（门口场景）")]
pw = 2.9
x = M
for name, lab in photos:
    img_card(s, x, 2.0, pw, os.path.join(RP, name))
    tb(s, x, 4.32, pw, 0.55, [[P(lab, 10.5, MUTED)]], align=PP_ALIGN.CENTER)
    x += pw + 0.16
rect(s, M, 5.15, W - 2 * M, 1.2, TINT, LINEC, 0.06)
tb(s, M + 0.3, 5.42, W - 2 * M - 0.6, 0.4, [[P("一块小板子 + 一台路由器，就是全部硬件", 14, INK, True)]],
   align=PP_ALIGN.CENTER)
tb(s, M + 0.3, 5.88, W - 2 * M - 0.6, 0.4,
   [[P("纪律：同一场地固定摆位 · 数据按文件划分训练/测试 · 换场地需重新评估", 11, MUTED)]], align=PP_ALIGN.CENTER)
footer(s)

# ════════════════════════════════════════════════════════
# S7 信号长什么样
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 7, "SIGNAL", "为什么能分类：动与静的差别肉眼可见",
       "15 段数据全量对比 —— 不是模型玄学，信号本身就在说话")
img_card(s, M, 1.85, 7.55, os.path.join(FIGS_DEMO, "fig1_motion.png"))
tb(s, M, 5.85, 7.55, 0.3,
   [[P("动态强度（子载波偏差 RMS）· 每段一个柱", 10.5, MUTED)]])
fx = 8.55
finds = [
    (GREEN, "走动 = 基线的 3~4 倍", "动态强度 2.4~3.2 vs 空场 0.82"),
    (GOLD, "挥手介于走动与空场之间", "设备旁挥手 1.7~2.8 · 频谱峰 2.4 Hz —— 动作分类需要更细的特征"),
    (RED, "感知范围有边界", "门口走动 ≈ 空场基线 —— 覆盖盲区是下一阶段要补的变量"),
]
y = 1.8
for c, t, d in finds:
    rect(s, fx, y, 4.2, 0.98, WHITE, LINEC, 0.06)
    rect(s, fx, y, 0.08, 0.98, c, None, 0.0)
    tb(s, fx + 0.22, y + 0.12, 3.85, 0.38, [[P(t, 13, INK, True)]])
    tb(s, fx + 0.22, y + 0.5, 3.85, 0.45, [[P(d, 10, MUTED)]])
    y += 1.1
img_card(s, fx, y + 0.08, 3.2, os.path.join(FIGS_DEMO, "fig4_spectrum.png"))
tb(s, fx, y + 0.08 + 1.59 + 0.05, 3.2, 0.3,
   [[P("频谱 · 走动与挥手 2~4 Hz · 空场/门口走近乎平直", 10, MUTED)]])
footer(s)

# ════════════════════════════════════════════════════════
# S7 二分类结果
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 8, "MODEL", "有人/无人：62 个留出窗口，60 个判对",
       "怎么测的：把 4 份录制的 5 号段整段留出 —— 训练时完全没见过，再拿给模型判")
# 左卡: 大数字
rect(s, M, 1.9, 5.3, 3.75, TINT, LINEC, 0.05)
rect(s, M, 1.9, 5.3, 0.07, BLUE, None, 0.0)
chip(s, M + 0.25, 2.15, "Model_v8 留出测试", BLUE, 10.5, w=2.2, fill=WHITE)
tb(s, M + 0.25, 2.72, 2.6, 0.75, [[P("96.8%", 42, BLUE, True, MONO)]])
tb(s, M + 0.25, 3.52, 4.9, 0.3, [[P("留出测试准确率 60/62 窗 · 训练内拟合 98.5%", 11, MUTED)]])
rows8 = [
    ("漏检", "0 例", GREEN, "屋里有人却没报 —— 一个都没有"),
    ("误报", "2 例", GOLD, "都在门口走廊：门外走动被判成屋内有人"),
]
y8 = 4.0
for t, n, col, d in rows8:
    tb(s, M + 0.25, y8, 0.95, 0.4, [[P(t, 13, INK, True)]])
    tb(s, M + 1.25, y8, 0.95, 0.4, [[P(n, 15, col, True, MONO)]])
    tb(s, M + 2.2, y8, 2.95, 0.55, [[P(d, 9.5, MUTED)]], wrap=True)
    y8 += 0.62
tb(s, M + 0.25, 5.28, 4.9, 0.3, [[P("随机森林 · 2 秒窗口 · 阈值 0.5 冻结", 10.5, MUTED, False, MONO)]])
# 右: 62 格点阵
gx0, gy0, cell, gap = 7.78, 1.98, 0.34, 0.13
cnt = 0
for r in range(8):
    for c_ in range(8):
        if cnt >= 62:
            break
        col = GOLD if cnt >= 60 else GREEN
        rect(s, gx0 + c_ * (cell + gap), gy0 + r * (cell + gap), cell, cell, col, None, 0.08)
        cnt += 1
tb(s, gx0, 5.72, 6.38, 0.3,
   [[P("绿色 = 判对（60 窗）· 金色 = 误报（2 窗，都在门口走廊）", 11, MUTED)]],
   align=PP_ALIGN.CENTER)
# 底部提示
rect(s, M, 6.05, W - 2 * M, 0.6, GOLD_T, GOLD, 0.08, lw=1.0)
tb(s, M + 0.3, 6.2, W - 2 * M - 0.6, 0.35,
   [[P("早期模型还验证过「动/静」任务：84.3%（detector_v1）—— 当前系统只做「有人/无人」一个任务", 11.5, "7A5B00")]],
   align=PP_ALIGN.CENTER)
footer(s)

# ════════════════════════════════════════════════════════
# S8 动作分类 (已完成)
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 9, "ACTION", "人在做什么：鼓掌 / 挥手，也能认出来",
       "级联：先判「有人」，再细分动作 —— 打字与静止归「无目标手势」")
# 级联流程：有人 → 四个并列结果
rect(s, M, 1.85, 1.35, 0.95, BLUE, None, 0.08)
tb(s, M, 2.12, 1.35, 0.4, [[P("有人", 14, WHITE, True)]], align=PP_ALIGN.CENTER)
fx = M + 1.35
a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(fx + 0.04), Inches(2.17), Inches(0.2), Inches(0.3))
a.fill.solid(); a.fill.fore_color.rgb = C(GOLD); a.line.fill.background()
a.shadow.inherit = False
fx += 0.32
gx = fx
gw = W - M - gx
rect(s, gx, 1.85, gw, 0.95, GRAY_T, LINEC, 0.06, lw=1.0)
tb(s, gx, 1.6, gw, 0.22, [[P("三个结果并列（三选一）", 9.5, MUTED)]], align=PP_ALIGN.CENTER)
outcomes = [("鼓掌", GREEN), ("挥手", GREEN), ("无目标手势", GOLD)]
cw = gw / 3
for i, (t, col) in enumerate(outcomes):
    cx = gx + i * cw
    tb(s, cx, 2.12, cw, 0.4, [[P(t, 13.5, col, True)]], align=PP_ALIGN.CENTER)
    if i < 2:
        line(s, cx + cw, 1.94, cx + cw, 2.72, LINEC, 0.75)
tb(s, M, 3.02, W - 2 * M, 0.35,
   [[P("级联：先判「有人」，再给动作三选一 —— 未检出鼓掌/挥手即「无目标手势」", 11, MUTED)]])
# 左: 指标卡
rect(s, M, 3.42, 5.9, 2.85, TINT, LINEC, 0.05)
rect(s, M, 3.42, 5.9, 0.07, BLUE, None, 0.0)
chip(s, M + 0.25, 3.66, "gesture_pair_v11", BLUE, 10.5, w=2.6, fill=WHITE)
tb(s, M + 0.25, 4.1, 2.8, 0.75, [[P("90.4%", 42, BLUE, True, MONO)]])
tb(s, M + 0.25, 4.9, 5.4, 0.3, [[P("36 段录制挨个留出测试", 11.5, INK, True)]])
tb(s, M + 0.25, 5.26, 5.4, 0.3, [[P("439 个窗口，判对 397 个", 11, MUTED)]])
tb(s, M + 0.25, 5.66, 5.4, 0.3, [[P("2 秒窗 · 随机森林 + 节奏/子载波复核", 10.5, MUTED, False, MONO)]])
# 右: 三条水平条
bx = 6.95
tb(s, bx, 3.6, 5.8, 0.3, [[P("每类手势的判对率（挨个留出测试）", 11.5, MUTED)]])
bars = [("鼓掌", 0.920, "126 / 137 窗", GREEN),
        ("无目标手势", 0.908, "148 / 163 窗", BLUE),
        ("挥手", 0.885, "123 / 139 窗", GOLD)]
by = 4.04
for t, v, n, col in bars:
    tb(s, bx, by + 0.02, 1.3, 0.35, [[P(t, 12.5, INK, True)]])
    rect(s, bx + 1.45, by + 0.05, 3.4, 0.28, GRAY_T, None, 0.5)
    rect(s, bx + 1.45, by + 0.05, 3.4 * v, 0.28, col, None, 0.5)
    tb(s, bx + 1.45 + 3.4 * v + 0.08, by + 0.02, 0.9, 0.32, [[P(f"{v * 100:.1f}%", 12, col, True, MONO)]])
    tb(s, bx + 1.45, by + 0.42, 2.5, 0.28, [[P(n, 9.5, MUTED, False, MONO)]])
    by += 0.82
# 底部口径注
rect(s, M, 6.42, W - 2 * M, 0.5, GOLD_T, GOLD, 0.08, lw=1.0)
tb(s, M, 6.5, W - 2 * M, 0.3,
   [[P("最严格确认（16 段整组留出）80.9%：鼓掌 56.2% / 挥手 91.1% · 打字 98.7% 归「无目标手势」", 10.5, "7A5B00")]],
   align=PP_ALIGN.CENTER)
footer(s)

# ════════════════════════════════════════════════════════
# S9 演示视频（整页铺满 + 放映全屏播放属性）
# ════════════════════════════════════════════════════════
s = new_slide()
video_path = os.path.join(ROOT, "assets", "demo_video.mp4")
poster_path = os.path.join(ROOT, "assets", "demo_poster.jpg")
if os.path.isfile(video_path):
    movie = s.shapes.add_movie(video_path, Inches(0), Inches(0), Inches(W), Inches(H),
                               poster_frame_image=poster_path, mime_type="video/mp4")
    # 放映时点击视频 = 全屏播放（p15 media fullScreen，兼容性最好的附加属性）
    try:
        from pptx.oxml.ns import qn
        from lxml import etree
        nvPr = movie._element.find(qn("p:nvPicPr")).find(qn("p:nvPr"))
        extLst = nvPr.find(qn("p:extLst"))
        embed = extLst.find(qn("p:ext")).find(
            "{http://schemas.microsoft.com/office/powerpoint/2010/main}media").get(qn("r:embed"))
        ext = extLst.makeelement(qn("p:ext"), {"uri": "{8F5D91A5-64C2-481F-A65F-0E32DBB3E655}"})
        p15 = etree.SubElement(ext, "{http://schemas.microsoft.com/office/powerpoint/2012/main}media")
        p15.set(qn("r:embed"), embed)
        p15.set("fullScreen", "1")
        extLst.append(ext)
    except Exception as e:
        print("  [warn] fullScreen 属性添加失败:", e)
    notes = s.notes_slide
    notes.notes_text_frame.text = (
        "预录演示视频（真机实录 · 放映时点击画面播放，已设全屏播放）\n"
        "① 实时 CSI 波形随动作起伏\n"
        "② 有人/无人 + 鼓掌/挥手 判定切换\n"
        "③ 全程 100 pps 真机数据"
    )
else:
    tb(s, M, 3.0, W - 2 * M, 0.5, [[P("缺少 assets/demo_video.mp4 —— 放回视频后重新生成", 14, RED, True)]],
       align=PP_ALIGN.CENTER)

# ════════════════════════════════════════════════════════
# S10 后台监测 · 反思与改进（四张实测复盘截图）
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 11, "MONITOR", "后台监测：每一次判定都能被复盘",
       "正确率只回答「多准」—— 后台监测回答「哪里错了、为什么、怎么改」")
# 左: 2×2 截图格
mon = [
    ("monitor_1.png", "① 实时判定流 · 原始分数全程留痕"),
    ("monitor_2.png", "② 模型评估 · 混淆矩阵与阈值灵敏度"),
    ("monitor_3.png", "③ 数据对账 · 分文件逐窗定位错误"),
    ("monitor_4.png", "④ 历史归档 · 在场记录与 CSV 导出"),
]
cw, ch, gap = 3.9, 2.0, 0.18
gx, gy = M, 1.72
for i, (png, lab) in enumerate(mon):
    r, c_ = divmod(i, 2)
    x = gx + c_ * (cw + gap)
    y = gy + r * (ch + 0.62)
    img_card(s, x, y, cw, os.path.join(ROOT, "assets", png), h=ch)
    tb(s, x, y + ch + 0.06, cw, 0.3, [[P(lab, 10, MUTED)]], align=PP_ALIGN.CENTER)
# 右: 反思方法
rx = gx + 2 * (cw + gap) + 0.2
rw = W - M - rx
chip(s, rx, 1.72, "复盘方法 · 四步", GOLD, 10.5, w=1.6, fill=GOLD_T)
methods = [
    ("1", "逐窗对账", "每个 2 秒窗口都留分数与真值，错误定位到秒（如 V8 留出 2 例误报全在门口段）"),
    ("2", "冻结阈值", "阈值 0.5 训练后即冻结 —— 事后拖阈值刷分等于自欺，灵敏度曲线公开摆着"),
    ("3", "空房对照组", "手势模型单独跑空房误触发 78/196 → 级联先判「有人」再检手势，全部拦截"),
    ("4", "独立盲测纪律", "同一批数据只用一次：V9 全量重训后暂无盲测，下一批采集只做测试"),
]
my = 2.22
for n, t, d in methods:
    num_circle(s, rx, my + 0.04, 0.3, n, color=BLUE, fill=BLUE, size=10)
    tb(s, rx + 0.42, my, rw - 0.42, 0.28, [[P(t, 12, INK, True)]])
    tb(s, rx + 0.42, my + 0.3, rw - 0.42, 0.55, [[P(d, 9.5, MUTED)]], wrap=True)
    my += 0.94
rect(s, rx, my + 0.08, rw, 0.95, GOLD_T, GOLD, 0.08, lw=1.0)
tb(s, rx + 0.15, my + 0.22, rw - 0.3, 0.7,
   [[P("改进闭环：采集 → 训练 → 后台对账 → 定位失效模式 → 下一轮采集", 10.5, "7A5B00", True)]],
   wrap=True)
tb(s, M, 6.78, 2 * (cw + gap) - gap, 0.26,
   [[P("* 截图自后台监测与复盘过程（实时看板 · 模型评估 · 数据对账 · 历史归档）", 9.5, MUTED)]],
   align=PP_ALIGN.CENTER)
footer(s)

# ════════════════════════════════════════════════════════
# S11 踩过的坑
# ════════════════════════════════════════════════════════
s = new_slide()
header(s, 12, "ENGINEERING", "真机适配踩的 5 个坑",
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
# S13-S16 前景与展望：四个场景各一页（演示站实景截图）
# ════════════════════════════════════════════════════════
outlook = [
    ("独居老人监护", "无活动 / 跌倒异常自动报警，不拍画面，老人不抵触", "scene_elder.png"),
    ("教室 / 自习室占用", "空座检测、占座释放，一套 AP 覆盖整层楼", "scene_classroom.png"),
    ("智能家居存在感应", "人来开灯、人走关空调，覆盖比红外大，不挑光线", "scene_energy.png"),
    ("无摄像头安防", "夜间异常移动检测，摄像头禁区的补位方案", "scene_security.png"),
]
for n, (t, d, png) in enumerate(outlook, 1):
    s = new_slide()
    header(s, 12 + n, f"OUTLOOK · {n}/4", "做完以后，它可以变成什么",
           f"场景 {n}/4 · {t}：{d}（演示站「WiFi 之眼」实景截图）")
    p = os.path.join(TMP, "screens", png)
    with Image.open(p) as im:
        iw, ih = im.size
    bh = 4.4
    bw = bh * iw / ih
    px, py = (W - bw) / 2, 1.58
    rect(s, px - 0.05, py - 0.05, bw + 0.1, bh + 0.1, WHITE, LINEC, 0.0, lw=1.0)
    s.shapes.add_picture(p, Inches(px), Inches(py), Inches(bw), Inches(bh))
    if n < 4:
        footer_note(s, "* 截图自配套演示站「WiFi 之眼」：判定数字 = v9 模型对真实采集录制回放，动画与联动为演示效果",
                    y=6.15)
        tb(s, M, 6.5, W - 2 * M, 0.3, [[P("下一页 →", 10.5, MUTED)]], align=PP_ALIGN.CENTER)
    else:
        footer_note(s, "* 截图自配套演示站「WiFi 之眼」：判定数字 = v9 模型对真实采集录制回放，动画与联动为演示效果",
                    y=6.15)
        tb(s, M, 6.48, W - 2 * M, 0.3,
           [[P("repo: https://github.com/shiyudev/wifi-csi-presence-detection", 10.5, GRAY, False, MONO)]], align=PP_ALIGN.CENTER)
        tb(s, M, 6.76, W - 2 * M, 0.28, [[P("谢谢 · 欢迎提问", 12, MUTED)]], align=PP_ALIGN.CENTER)
    footer(s)

import sys
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "CSI项目演示_天大版.pptx")
prs.save(OUT)
print("saved:", OUT)
