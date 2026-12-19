"""为「江岸听街」README 生成封面横幅（日/夜两版）、主预览卡和两张截图拼图卡。

用法（在仓库根目录）：
    python3 docs/readme/make_art.py . --fonts <字体目录>

字体目录里要有 MaShanZheng.ttf（马善政楷书）和 NotoSansSC-VF.ttf（思源黑体可变字重），
两者都是 SIL OFL 1.1，不随仓库分发。需要 Pillow。

素材只用本仓库已跟踪的图片：
- frontend/public/art/bagong-hero.jpg：产品里巴公房子的 AI 示意图（界面上标「AI 建筑示意」）；
- evidence/volc/*.png：2026-12-19 接豆包语音合成后的真实应用截图（问答由 SAIG 组织措辞）；
- evidence/saig/*.png：2026-12-19 接 SAIG 网关（qwen4-max）后的真实应用截图；
- evidence/screenshots/*.png：2026-12-19 09:32 的真实应用截图，早于 SAIG 接入和第二轮资料补充。
配色取自 frontend/src/styles.css 的 :root 变量。
"""
import argparse
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument('root')
ap.add_argument('--fonts', required=True)
args = ap.parse_args()

ROOT = args.root
OUT = os.path.join(ROOT, 'docs', 'readme')
os.makedirs(OUT, exist_ok=True)
BRUSH = os.path.join(args.fonts, 'MaShanZheng.ttf')
SANS = os.path.join(args.fonts, 'NotoSansSC-VF.ttf')


def P(*parts):
    return os.path.join(ROOT, *parts)


def brush(size):
    return ImageFont.truetype(BRUSH, size)


def sans(size, weight=400):
    f = ImageFont.truetype(SANS, size)
    f.set_variation_by_axes([weight])
    return f


# styles.css :root
BG = (248, 243, 237)        # --bg
PAPER = (255, 250, 245)     # --paper
SOFT2 = (248, 226, 208)     # --soft2
LINE = (234, 223, 211)      # --line
INK = (50, 37, 29)          # --ink
INK2 = (92, 74, 62)         # --ink2
MUTED = (143, 125, 112)     # --muted
ACCENT = (150, 61, 34)      # --accent
TERRA = (200, 82, 43)       # --terra
TERRA2 = (221, 106, 58)     # --terra2
NIGHT = (38, 27, 21)        # 夜版底色：--ink 再压暗

WARN = []


def check_fit(d, xy, text, font, right):
    w = d.textlength(text, font=font)
    if xy[0] + w > right:
        WARN.append(f'文字超出 {right}px：{text}（右端 {xy[0] + w:.0f}）')
    return w


def spaced(d, xy, text, font, fill, gap):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        x += d.textlength(ch, font=font) + gap
    return x


def save(im, name, limit_kb):
    path = os.path.join(OUT, name)
    q = 86
    while True:
        im.convert('RGB').save(path, quality=q, optimize=True, progressive=True)
        kb = os.path.getsize(path) / 1024
        if kb <= limit_kb or q <= 70:
            break
        q -= 3
    print(f'{name}: {im.size[0]}×{im.size[1]}, {kb:.0f} KB, quality {q}')


def underline(d, x, y, w, color, width=5):
    # 一条略带弧度的短笔触，和界面里的赭红强调色一致
    pts = [(x + i, y + 3 * ((i / w) - 0.5) ** 2 * 4) for i in range(0, int(w) + 1, 4)]
    d.line(pts, fill=color, width=width, joint='curve')


def wave(d, x, y, color, n=7, step=9, h=(10, 22, 14, 30, 18, 26, 12)):
    # 界面里「同步讲解」前的声波竖条
    for i in range(n):
        hh = h[i % len(h)]
        d.rounded_rectangle((x + i * step, y - hh / 2, x + i * step + 4, y + hh / 2), radius=2, fill=color)


# ---------- 封面横幅 1252×370 ----------
BW, BH = 1252, 370


def banner(dst, night):
    bg = NIGHT if night else BG
    canvas = Image.new('RGB', (BW, BH), bg)
    art = Image.open(P('frontend/public/art/bagong-hero.jpg')).convert('RGB')
    AW = 700                         # 巴公房子示意图贴右侧，左缘渐隐进底色
    art = art.resize((AW, round(art.size[1] * AW / art.size[0])), Image.LANCZOS)
    art = art.crop((0, 40, AW, 40 + BH))
    if night:
        art = Image.blend(art, Image.new('RGB', art.size, (20, 12, 8)), 0.38)
    ax = BW - AW
    fx = 240
    mask = Image.new('L', art.size, 0)
    px = mask.load()
    sm = lambda t: t * t * (3 - 2 * t)
    for i in range(AW):
        a = round(255 * sm(min(1, i / fx)))
        for j in range(BH):
            px[i, j] = a
    canvas.paste(art, (ax, 0), mask)
    d = ImageDraw.Draw(canvas)

    title_c = SOFT2 if night else INK
    sub_c = (240, 228, 214) if night else INK2
    note_c = (196, 176, 160) if night else MUTED
    accent = TERRA2 if night else TERRA

    limit = ax + 150
    x0 = 66
    wave(d, x0 + 4, 74, accent)
    tf = brush(96)
    d.text((x0 + 82, 26), '江岸听街', font=tf, fill=title_c)
    check_fit(d, (x0 + 82, 26), '江岸听街', tf, limit)
    underline(d, x0 + 4, 148, 150, accent)
    end = spaced(d, (x0 + 2, 172), '江岸老街故事讲解智能体', sans(31, 600), sub_c, 4)
    if end > limit:
        WARN.append('横幅副标题过长')
    end = spaced(d, (x0 + 2, 230), '选一栋楼 · 听讲解 · 中英追问 · 点回原文', sans(21, 400), note_c, 2)
    if end > limit:
        WARN.append('横幅第三行过长')
    sf = sans(15, 400)
    line = 'SAIG 黑客松 · 赛题 #23　｜　建筑图为 AI 生成示意，史实摘自公开资料并逐字核验'
    check_fit(d, (x0 + 2, 302), line, sf, ax + 170)
    d.text((x0 + 2, 302), line, font=sf, fill=note_c)
    save(canvas, dst, 350)


banner('banner-light.jpg', night=False)
banner('banner-dark.jpg', night=True)


# ---------- 预览卡通用 ----------
CW, CH = 1600, 900


def rounded(im, r):
    m = Image.new('L', im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.size[0] - 1, im.size[1] - 1), radius=r, fill=255)
    out = Image.new('RGBA', im.size)
    out.paste(im.convert('RGBA'), (0, 0), m)
    return out, m


def shot(path, crop=None):
    im = Image.open(P(path)).convert('RGB')
    return im.crop(crop) if crop else im


def place(card, im, xy, w=None, h=None, r=16, border=0):
    """等比缩放后放到 xy（不变形），带圆角和投影；border>0 时加深色手机边框。"""
    if w:
        im = im.resize((w, round(im.size[1] * w / im.size[0])), Image.LANCZOS)
    else:
        im = im.resize((round(im.size[0] * h / im.size[1]), h), Image.LANCZOS)
    if border:
        frame = Image.new('RGB', (im.size[0] + border * 2, im.size[1] + border * 2), (44, 33, 26))
        inner, m = rounded(im, r)
        frame.paste(inner, (border, border), m)
        im, r = frame, r + border
    img, m = rounded(im, r)
    sh = Image.new('RGBA', (img.size[0] + 80, img.size[1] + 80), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((40, 50, 40 + img.size[0], 50 + img.size[1]), radius=r, fill=(80, 45, 20, 60))
    sh = sh.filter(ImageFilter.GaussianBlur(16))
    card.alpha_composite(sh, (xy[0] - 40, xy[1] - 40))
    card.paste(img, xy, m)
    return img.size


def base_card():
    card = Image.new('RGBA', (CW, CH), BG + (255,))
    art = Image.open(P('frontend/public/art/bagong-hero.jpg')).convert('RGBA')
    art = art.resize((CW, round(art.size[1] * CW / art.size[0])), Image.LANCZOS)
    art.putalpha(Image.new('L', art.size, 20))
    card.alpha_composite(art, (0, CH - art.size[1] + 120))
    return card


def chip_no(d, x, y, label):
    d.rounded_rectangle((x, y, x + 92, y + 42), radius=21, fill=TERRA)
    f = sans(26, 700)
    w = d.textlength('#23', font=f)
    d.text((x + (92 - w) / 2, y + 3), '#23', font=f, fill='white')
    d.text((x + 108, y + 6), label, font=sans(22, 500), fill=MUTED)


def saig_chip(d, x, y, text):
    cf = sans(20, 600)
    cw = d.textlength(text, font=cf)
    d.rounded_rectangle((x, y, x + cw + 52, y + 42), radius=21, fill=SOFT2, outline=(232, 180, 150))
    d.ellipse((x + 18, y + 16, x + 28, y + 26), fill=TERRA)
    d.text((x + 38, y + 8), text, font=cf, fill=ACCENT)
    return cw + 52


def caption(d, x, y, no, text, right):
    f = sans(19, 500)
    d.ellipse((x, y + 2, x + 26, y + 28), fill=TERRA)
    nf = sans(16, 700)
    nw = d.textlength(no, font=nf)
    d.text((x + 13 - nw / 2, y + 4), no, font=nf, fill='white')
    check_fit(d, (x + 36, y), text, f, right)
    d.text((x + 36, y), text, font=f, fill=INK)


# ---------- 主预览卡 preview-23.jpg ----------
card = base_card()
d = ImageDraw.Draw(card)
x = 72
chip_no(d, x, 84, '江岸老街故事讲解智能体')
d.text((x - 4, 150), '江岸听街', font=brush(104), fill=INK)
underline(d, x + 2, 270, 150, TERRA)
sub = '站在老房子前，听一段有出处的讲解'
check_fit(d, (x, 296), sub, sans(27, 600), 600)
d.text((x, 296), sub, font=sans(27, 600), fill=INK)
y = 362
for b in ['SAIG 理解问题、组织措辞，逐句对照证据',
          '豆包合成中英讲解，本机 Whisper 听提问',
          '资料里没有就答「暂无确切资料」，不编造']:
    d.ellipse((x + 2, y + 13, x + 12, y + 23), fill=TERRA)
    check_fit(d, (x + 26, y), b, sans(22, 400), 620)
    d.text((x + 26, y), b, font=sans(22, 400), fill=INK2)
    y += 50
saig_chip(d, x, 546, 'SAIG · qwen4-max 本地实时作答')
d.text((x, CH - 80), '截图来自本仓库 evidence/volc（2026-12-19 本地真实运行）', font=sans(15, 400), fill=MUTED)
d.text((x, CH - 56), '建筑图为 AI 生成示意 · 史实摘自公开资料，逐字核验', font=sans(15, 400), fill=MUTED)
# 右侧：豆包朗读的中文讲解 + SAIG 措辞、豆包朗读的英文回答
pa = shot('evidence/volc/narration-zh-doubao.png')
pb = shot('evidence/volc/answer-en-doubao.png')
wa = round(pa.size[0] * 682 / pa.size[1]) + 18
wb = round(pb.size[0] * 722 / pb.size[1]) + 18
x1 = 660 + (CW - 40 - 660 - (wa + 44 + wb)) // 2
place(card, pa, (x1, 146), h=682, r=30, border=9)
place(card, pb, (x1 + wa + 44, 86), h=722, r=30, border=9)
save(card, 'preview-23.jpg', 450)


# ---------- 拼图卡 1：问答、出处、拒答 preview-23-flow.jpg ----------
card = base_card()
d = ImageDraw.Draw(card)
chip_no(d, 64, 56, '问答 · 出处 · 拒答')
d.text((62, 108), '每句史实都能点回原文', font=brush(62), fill=INK)
H = 540
top = 200
shots = [shot('evidence/screenshots/03-ask-zh-en.png'), shot('evidence/screenshots/04-source.png'),
         shot('evidence/screenshots/05-unknown.png'), shot('evidence/saig/product-saig-answer.png')]
ws = [round(s.size[0] * H / s.size[1]) + 16 for s in shots]
gap = (CW - 128 - sum(ws)) // 3
xs = []
xx = 64
for s, w in zip(shots, ws):
    place(card, s, (xx, top), h=H, r=24, border=8)
    xs.append(xx)
    xx += w + gap
if xs[-1] + ws[-1] > CW - 40:
    WARN.append(f'拼图卡 1 右侧超出：{xs[-1] + ws[-1]}')
cy = top + H + 16 + 18
caps = ['中文问年份，英文追问层数', '点 [1] 看原文摘录和核验时间', '问谁铺的第一块砖：暂无确切资料', 'SAIG 组织措辞，每句核对出处']
for i, (cx, t) in enumerate(zip(xs, caps)):
    caption(d, cx, cy, str(i + 1), t, (xs[i + 1] - 12) if i < 3 else CW - 20)
d.text((64, CH - 66), '1–3 来自 evidence/screenshots，2026-12-19 09:32 拍摄，早于 SAIG 接入和第二轮资料补充，当时走规则路径',
       font=sans(15, 400), fill=MUTED)
d.text((64, CH - 42), '4 来自 evidence/saig，同日 11 时接入 SAIG 后拍摄 · 建筑图为 AI 生成示意',
       font=sans(15, 400), fill=MUTED)
save(card, 'preview-23-flow.jpg', 450)


# ---------- 拼图卡 2：评委页 preview-23-judge.jpg ----------
card = base_card()
d = ImageDraw.Draw(card)
chip_no(d, 64, 56, '评委专页 · 与游客产品分开')
d.text((62, 108), '批量实测与模型连通', font=brush(62), fill=INK)
top = 196
lh = 580
left = shot('evidence/screenshots/07-judge-batch-run.png', (110, 300, 2770, 1800))
probe = shot('evidence/saig/judge-saig-probe.png')
total = round(left.size[0] * lh / left.size[1]) + 56 + round(probe.size[0] * lh / probe.size[1])
lx = 64 + max(0, (CW - 128 - total) // 2)
lw = place(card, left, (lx, top), h=lh, r=14)[0]
caption(d, lx, top + lh + 18, '1', '批量 20 题：先冻结回答，再由独立程序评分，20/20', lx + lw)
rx = lx + lw + 56
pw = place(card, probe, (rx, top), h=lh, r=14)[0]
if rx + pw > CW - 40:
    WARN.append(f'拼图卡 2 右侧超出：{rx + pw}')
caption(d, rx, top + lh + 18, '2', '实测连通：回复 SAIG OK', CW - 20)
d.text((lx, CH - 62), '左图来自 evidence/screenshots，2026-12-19 09:32 拍摄，早于 SAIG 接入：这一批走规则路径，朗读用本机 say',
       font=sans(15, 400), fill=MUTED)
d.text((lx, CH - 38), '右图来自 evidence/saig，同日 11 时实测；状态表里的 161 条事实、33 个来源是当时的知识库，现在是 191 条、40 个',
       font=sans(15, 400), fill=MUTED)
save(card, 'preview-23-judge.jpg', 450)

for w in WARN:
    print('WARN', w)
print(sorted(f for f in os.listdir(OUT)))
