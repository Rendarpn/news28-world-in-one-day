#!/usr/bin/env python3
"""Render the NEWS-28 front page ("THE WORLD IN ONE DAY") for make.fun
competition news-image-20261128.

Build-time generator (uses Pillow). The submitted entrypoint main.py only
copies the pre-rendered entry.png, because the grader runs stdlib-only
Python 3.13. This generator is deterministic: fixed geometry, no random
numbers, no timestamps, no network.

Layout follows the NEWS-29 V6 master (~/workspace/makefun/news-master-v6/):
cream plate, navy masthead, crimson deck, 6-number strip, region chips,
lead story + 2 stacked stories, 3x2 grid, ALSO-ON list, dotted world map,
DATE CHECK, footer legend. Content is the verified news of Saturday
28 November 2026 (see PROGRESS.md).

Working render: 2048x2048. Final entry: 1024x1024 PNG, <= 1 MiB.
"""
import json
import math
import os
import sys
from PIL import Image, ImageDraw, ImageFont

W = 2048
H = 2048

# --- palette (measured from the V6 master file) ---
PAPER = (245, 241, 230)
PAPER2 = (246, 241, 233)
CREAM2 = (243, 237, 228)
NAVY = (16, 34, 60)
NAVY2 = (10, 36, 68)
INK = (33, 35, 50)
RED = (178, 32, 48)
RED2 = (198, 22, 44)
GOLD = (186, 140, 40)
GOLD2 = (232, 186, 92)
GREY = (70, 70, 64)
BORDER = (204, 202, 189)
TEAL = (44, 88, 98)
TAN = (241, 223, 193)
SAGE = (126, 148, 124)
SKY_PALE = (238, 242, 237)
NIGHT = (18, 32, 54)
NIGHT2 = (28, 48, 80)

F_DEJAVU_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
F_DEJAVU_SERIF_R = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
F_LIB_SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
F_LIB_SERIF_B = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
F_LIB_SERIF_I = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
F_LIB_SERIF_BI = "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf"
F_LIB_SANS = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
F_LIB_SANS_B = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

_font_cache = {}


def font(path, size):
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


def text_w(draw, s, fnt):
    return draw.textlength(s, font=fnt)


def wrap(draw, text, fnt, max_w):
    """Wrap text to max_w using the real font. Returns list of lines."""
    words = text.split(" ")
    lines = []
    cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_font(draw, text, path, size, max_w, min_size=10):
    """Largest font size <= size that fits text in max_w. Returns (font, size)."""
    s = size
    while s > min_size:
        fnt = font(path, s)
        if draw.textlength(text, font=fnt) <= max_w:
            return fnt, s
        s -= 1
    return font(path, min_size), min_size


def draw_lines(draw, lines, fnt, x, y, fill, leading=None, align="left", max_w=None):
    """Draw lines, return bottom y (exclusive)."""
    if leading is None:
        leading = int(fnt.size * 1.18)
    cy = y
    for ln in lines:
        if align == "center":
            lx = x + (max_w - draw.textlength(ln, font=fnt)) / 2 if max_w else x
        elif align == "right":
            lx = x + max_w - draw.textlength(ln, font=fnt) if max_w else x
        else:
            lx = x
        draw.text((lx, cy), ln, font=fnt, fill=fill)
        cy += leading
    return cy


def pill(draw, box, fill, outline=None):
    draw.rounded_rectangle(box, radius=(box[3] - box[1]) // 2, fill=fill,
                           outline=outline, width=2 if outline else 1)


def badge(draw, cx, cy, r, num, fnt):
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=RED2,
                 outline=(255, 255, 255), width=3)
    s = str(num)
    tw = draw.textlength(s, font=fnt)
    th = fnt.size
    draw.text((cx - tw / 2, cy - th / 2 - 2), s, font=fnt, fill=(255, 255, 255))


def status_pill(draw, x1, y, text, fnt):
    """Status pill anchored at top-right x1. Returns left x."""
    tw = draw.textlength(text, font=fnt)
    pad = 16
    h = fnt.size + 14
    x0 = x1 - tw - pad * 2
    fill = RED if text == "CLAIM" else NAVY
    draw.rounded_rectangle((x0, y, x1, y + h), radius=h // 2, fill=fill)
    draw.text((x0 + pad, y + 7), text, font=fnt, fill=(255, 255, 255))
    return x0


def sky_gradient(draw, box, top, bottom, steps=48):
    x0, y0, x1, y1 = box
    for i in range(steps):
        t = i / (steps - 1)
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        y = y0 + (y1 - y0) * i // steps
        y2 = y0 + (y1 - y0) * (i + 1) // steps
        draw.rectangle((x0, y, x1, y2), fill=c)


def building(draw, x, y, w, h, color, win_color=(245, 241, 230), lit=0.5):
    """Simple block building with a window grid. Deterministic."""
    draw.rectangle((x, y, x + w, y + h), fill=color)
    cols = max(1, w // 26)
    rows = max(1, h // 34)
    for r in range(rows):
        for c in range(cols):
            if ((r * 7 + c * 3) % 10) < int(lit * 10):
                wx = x + 6 + c * ((w - 12) // cols)
                wy = y + 8 + r * ((h - 14) // rows)
                draw.rectangle((wx, wy, wx + 9, wy + 12), fill=win_color)


def person(draw, x, y, s, shirt, pants, skin=(232, 190, 150)):
    """Tiny flat figure, s = height in px."""
    head_r = max(3, s // 7)
    draw.ellipse((x - head_r, y - s, x + head_r, y - s + 2 * head_r), fill=skin)
    bw = max(4, s // 4)
    draw.polygon([(x - bw, y - s + 2 * head_r + 2), (x + bw, y - s + 2 * head_r + 2),
                  (x + bw // 2, y - s // 3), (x - bw // 2, y - s // 3)], fill=shirt)
    lw = max(2, s // 10)
    draw.rectangle((x - lw - 1, y - s // 3, x - 1, y), fill=pants)
    draw.rectangle((x + 1, y - s // 3, x + lw + 1, y), fill=pants)


def pine(draw, x, y, s, color=(60, 94, 60)):
    draw.rectangle((x - 3, y - s // 5, x + 3, y), fill=(90, 60, 40))
    for i, w in enumerate((s // 2, s // 3, s // 5)):
        yy = y - s // 5 - i * s // 4
        draw.polygon([(x - w, yy), (x + w, yy), (x, yy - s // 3)], fill=color)


def cloud(draw, x, y, s, color=(255, 255, 255)):
    draw.ellipse((x, y, x + s, y + s // 2), fill=color)
    draw.ellipse((x + s // 4, y - s // 4, x + s * 3 // 4, y + s // 4), fill=color)
    draw.ellipse((x + s // 2, y, x + s, y + s // 2), fill=color)


# --- dotted world map: land as lon/lat boxes (equirectangular) ---
LAND = [
    (-168, 60, -140, 70), (-140, 60, -95, 69), (-95, 60, -60, 68),
    (-125, 49, -95, 32), (-95, 49, -67, 32), (-105, 32, -86, 15),
    (-92, 18, -77, 8), (-58, 83, -18, 60),
    (-80, 10, -50, 0), (-78, 0, -40, -20), (-72, -20, -53, -40),
    (-70, -40, -62, -55),
    (-17, 35, 32, 20), (-17, 20, 42, 0), (-17, 0, 40, -18),
    (10, -18, 35, -35), (43, -12, 50, -25),
    (-10, 70, 30, 36), (-6, 58, 2, 50), (35, 42, 63, 12),
    (30, 70, 180, 50), (40, 50, 135, 35), (75, 50, 135, 20),
    (68, 37, 89, 8), (90, 28, 105, 8), (95, 6, 141, -10),
    (129, 45, 146, 31),
    (113, -11, 154, -39), (166, -34, 178, -47),
]


def in_land(lon, lat):
    for (lo0, la0, lo1, la1) in LAND:
        if min(lo0, lo1) <= lon <= max(lo0, lo1) and \
                min(la0, la1) <= lat <= max(la0, la1):
            return True
    return False


# pins: (number, lon, lat) — Lusail + Tirana nudged so pins clear each other
PINS = [
    (1, -118.4, 34.0), (2, 98.0, 20.8), (3, 30.5, 50.4),
    (4, -2.2, 53.5), (5, 121.6, 25.0), (6, 17.0, 39.0),
    (7, 56.5, 26.6), (8, 44.0, 16.0), (9, 71.0, 34.9),
]


def draw_map(draw, box):
    x0, y0, x1, y1 = box
    lon0, lon1 = -180.0, 180.0
    lat0, lat1 = 78.0, -58.0
    step = 7
    for py in range(y0, y1, step):
        lat = lat0 + (lat1 - lat0) * (py - y0) / (y1 - y0)
        for px in range(x0, x1, step):
            lon = lon0 + (lon1 - lon0) * (px - x0) / (x1 - x0)
            if in_land(lon, lat):
                draw.ellipse((px - 2, py - 2, px + 2, py + 2), fill=SAGE)
    fnt = font(F_LIB_SANS_B, 15)
    for num, lon, lat in PINS:
        px = x0 + (lon - lon0) / (lon1 - lon0) * (x1 - x0)
        py = y0 + (lat - lat0) / (lat1 - lat0) * (y1 - y0)
        draw.ellipse((px - 8, py - 8, px + 8, py + 8), fill=RED2,
                     outline=(255, 255, 255), width=2)
        s = str(num)
        tw = draw.textlength(s, font=fnt)
        draw.text((px - tw / 2, py - 8), s, font=fnt, fill=(255, 255, 255))

# ---------------------------------------------------------------------------
# Illustrations (flat vector scenes, deterministic)
# ---------------------------------------------------------------------------

def illo_la(d, box):
    x0, y0, x1, y1 = box
    sky_gradient(d, box, (241, 223, 193), (246, 241, 233))
    # sun
    d.ellipse((x1 - 460, y0 + 30, x1 - 370, y0 + 120), fill=(224, 183, 104))
    # downtown skyline
    base = y1 - 46
    for i, (bx, bw, bh, col) in enumerate([
            (0, 120, 150, (60, 94, 101)), (130, 90, 180, NAVY),
            (230, 110, 170, (60, 94, 101)), (350, 80, 200, NAVY2),
            (440, 130, 180, (60, 94, 101)), (580, 90, 190, NAVY),
            (680, 120, 160, (60, 94, 101)), (810, 100, 170, NAVY2),
            (920, 110, 150, (60, 94, 101)), (1040, 90, 180, NAVY)]):
        building(d, x0 + bx, base - bh, bw, bh, col, lit=0.35)
    # LAX control tower (clear of the sun, the pill and the buildings)
    tx = x0 + 1000
    d.rectangle((tx - 8, base - 170, tx + 8, base), fill=(245, 241, 230))
    d.polygon([(tx - 42, base - 170), (tx + 42, base - 170),
               (tx + 26, base - 200), (tx - 26, base - 200)],
              fill=RED2, outline=(255, 255, 255))
    d.rectangle((tx - 26, base - 200, tx + 26, base - 186), fill=TEAL,
                outline=(255, 255, 255), width=2)
    # cracked ground
    gy = y1 - 46
    d.rectangle((x0, gy, x1, y1), fill=(210, 198, 170))
    crack = [(x0 + 60, gy), (x0 + 240, gy + 18), (x0 + 420, gy + 4),
             (x0 + 640, gy + 26), (x0 + 860, gy + 8), (x0 + 1080, gy + 22),
             (x1 - 40, gy + 6)]
    d.line(crack, fill=(90, 60, 40), width=6)
    d.line([(x0 + 300, gy), (x0 + 380, gy + 30), (x0 + 470, gy + 10)],
           fill=(90, 60, 40), width=4)
    person(d, x0 + 520, gy + 38, 34, RED2, NAVY)
    person(d, x0 + 580, gy + 38, 30, NAVY, (60, 60, 60))


def illo_myanmar(d, box):
    x0, y0, x1, y1 = box
    sky_gradient(d, box, (246, 241, 233), (241, 223, 193))
    # hills
    d.polygon([(x0, y1), (x0 + 180, y0 + 60), (x0 + 380, y1)], fill=(198, 172, 130))
    d.polygon([(x0 + 300, y1), (x0 + 520, y0 + 80), (x1, y1)], fill=(180, 152, 116))
    # warm ochre ground band (figures stand on soil, not a gradient)
    d.rectangle((x0, y1 - 26, x1, y1), fill=(216, 178, 128))
    # wedding tent
    tx0, ty0 = x0 + 220, y0 + 8
    d.polygon([(tx0, ty0 + 84), (tx0 + 150, ty0), (tx0 + 300, ty0 + 84)],
              fill=(250, 248, 240))
    d.polygon([(tx0, ty0 + 84), (tx0 + 150, ty0), (tx0 + 300, ty0 + 84)],
              outline=RED, width=3)
    d.rectangle((tx0 + 40, ty0 + 84, tx0 + 260, y1 - 6), fill=(232, 214, 178))
    # hanging cloth panels at the tent opening (left RED2, right GOLD2)
    d.rectangle((tx0 + 40, ty0 + 84, tx0 + 66, y1 - 6), fill=RED2)
    d.rectangle((tx0 + 234, ty0 + 84, tx0 + 260, y1 - 6), fill=GOLD2)
    # valance: 3 alternating stripes under the roof line (8px total)
    d.rectangle((tx0 + 40, ty0 + 84, tx0 + 260, ty0 + 86), fill=RED2)
    d.rectangle((tx0 + 40, ty0 + 87, tx0 + 260, ty0 + 89), fill=GOLD2)
    d.rectangle((tx0 + 40, ty0 + 90, tx0 + 260, ty0 + 92), fill=RED2)
    # flags
    for fx in (x0 + 120, x0 + 620):
        d.line((fx, y0 + 16, fx, y0 + 64), fill=(90, 60, 40), width=3)
        d.polygon([(fx, y0 + 16), (fx + 34, y0 + 26), (fx, y0 + 38)], fill=RED2)
    # bunting: 5 small flags from the left pole to the tent peak
    for i in range(5):
        t = 0.12 + i * 0.17
        bx = x0 + 120 + int(t * 250)
        by = y0 + 16 + int(t * -8)
        d.polygon([(bx, by), (bx + 14, by + 5), (bx, by + 14)],
                  fill=RED2 if i % 2 == 0 else GOLD2)
    # market details on the ground band
    d.rectangle((x0 + 150, y1 - 20, x0 + 174, y1 - 6), fill=(150, 110, 70))
    d.rectangle((x0 + 560, y1 - 22, x0 + 582, y1 - 6), fill=RED2)
    # people
    person(d, x0 + 230, y1 - 6, 30, NAVY, (60, 60, 60))
    person(d, x0 + 300, y1 - 6, 30, RED2, NAVY)
    person(d, x0 + 350, y1 - 6, 28, (255, 255, 255), NAVY)
    person(d, x0 + 420, y1 - 6, 30, GOLD, (60, 60, 60))
    person(d, x0 + 480, y1 - 6, 26, NAVY, (60, 60, 60))
    person(d, x0 + 540, y1 - 6, 28, RED2, NAVY)


def illo_kyiv(d, box):
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=NIGHT)
    # stars
    for sx, sy in [(60, 18), (150, 40), (260, 14), (360, 34), (470, 20),
                   (560, 44), (660, 16), (720, 38), (120, 60), (420, 58)]:
        d.ellipse((x0 + sx - 2, y0 + sy - 2, x0 + sx + 2, y0 + sy + 2),
                  fill=(255, 255, 255))
    # drone trails (dotted arcs, drones at the arc tops) + one blast glow
    for cx, cy, r in [(180, 62, 70), (420, 68, 80), (620, 60, 60)]:
        for a in range(0, 121, 12):
            px = cx + int(r * math.cos(math.radians(180 + a)))
            py = cy - int(r * 0.55 * math.sin(math.radians(a)))
            d.ellipse((x0 + px - 4, y0 + py - 4, x0 + px + 4, y0 + py + 4),
                      fill=(224, 183, 104))
        txp = cx
        typ = cy - int(r * 0.55)
        d.ellipse((x0 + txp - 6, y0 + typ - 6, x0 + txp + 6, y0 + typ + 6),
                  fill=(255, 120, 60))
    for rr, col in ((18, (255, 140, 60)), (11, (255, 180, 80)),
                    (6, (255, 220, 120))):
        d.ellipse((x0 + 560 - rr, y0 + 72 - rr, x0 + 560 + rr, y0 + 72 + rr),
                  fill=col)
    # city silhouette
    base = y1
    for bx, bw, bh in [(0, 90, 46), (100, 70, 66), (180, 110, 52),
                       (300, 80, 72), (390, 100, 48), (500, 90, 62),
                       (600, 110, 44), (700, 50, 58)]:
        d.rectangle((x0 + bx, base - bh, x0 + bx + bw, base), fill=(10, 18, 34))
        for wy in range(base - bh + 8, base - 6, 14):
            for wx in range(bx + 8, bx + bw - 8, 16):
                if (wx + wy) % 3 == 0:
                    d.rectangle((x0 + wx, wy, x0 + wx + 5, wy + 6),
                                fill=(224, 183, 104))


def illo_manchester(d, box):
    x0, y0, x1, y1 = box
    sky_gradient(d, box, (238, 242, 237), (246, 241, 233))
    # stands
    d.rectangle((x0, y0, x1, y0 + 40), fill=NAVY)
    for cx in range(x0 + 10, x1 - 10, 14):
        for cy in (y0 + 10, y0 + 24):
            if (cx + cy) % 5:
                d.ellipse((cx, cy, cx + 6, cy + 6),
                          fill=(224, 183, 104) if (cx // 14) % 3 == 0 else (255, 255, 255))
    # scoreboard (above the pitch, not behind it)
    sx0, sy0, sx1, sy1 = x0 + 130, y0 + 46, x1 - 130, y0 + 88
    d.rectangle((sx0, sy0, sx1, sy1), fill=(18, 32, 54), outline=GOLD, width=3)
    fnt = font(F_LIB_SANS_B, 22)
    txt = "MAN UTD  0 – 4  BRENTFORD"
    tw = d.textlength(txt, font=fnt)
    d.text(((sx0 + sx1 - tw) / 2, sy0 + 9), txt, font=fnt, fill=GOLD2)
    # pitch
    d.rectangle((x0, y1 - 28, x1, y1), fill=(46, 125, 70))
    d.line((x0, y1 - 28, x1, y1 - 28), fill=(255, 255, 255), width=2)
    d.ellipse((x0 + 60, y1 - 24, x0 + 74, y1 - 10), fill=(255, 255, 255))
    person(d, x0 + 500, y1 - 2, 26, RED2, (255, 255, 255))
    person(d, x0 + 560, y1 - 2, 26, (255, 255, 255), NAVY)


def illo_taipei(d, box):
    x0, y0, x1, y1 = box
    sky_gradient(d, box, (196, 222, 240), (232, 240, 238))
    cloud(d, x0 + 60, y0 + 18, 60)
    cloud(d, x0 + 460, y0 + 30, 44, color=(250, 244, 228))
    # tapered tower (Taipei 101-like), tier separators + flag on top
    tx = x0 + 430
    for i in range(5):
        w = 84 - i * 10
        yy = y0 + 16 + i * 18
        d.rectangle((tx - w // 2, yy, tx + w // 2, yy + 18), fill=TEAL)
        for dx in (-15, -3, 9):
            d.ellipse((tx + dx, yy + 6, tx + dx + 6, yy + 12), fill=GOLD2)
        d.line((tx - w // 2, yy + 18, tx + w // 2, yy + 18),
               fill=(16, 52, 66), width=3)
    d.rectangle((tx - 6, y0 + 2, tx + 6, y0 + 16), fill=NAVY)
    d.polygon([(tx + 6, y0 + 2), (tx + 26, y0 + 7), (tx + 6, y0 + 12)],
              fill=RED2)
    # low buildings + sea
    d.rectangle((x0, y1 - 34, x1, y1), fill=(56, 132, 154))
    d.line((x0 + 10, y1 - 20, x1 - 10, y1 - 20), fill=(255, 255, 255), width=3)
    d.line((x0 + 10, y1 - 12, x1 - 10, y1 - 12), fill=(255, 255, 255), width=3)
    for bx, bw, bh in [(20, 90, 40), (130, 70, 56), (540, 80, 44)]:
        building(d, x0 + bx, y1 - 34 - bh, bw, bh, NAVY, lit=0.4)
    # ballot box
    d.rectangle((x0 + 240, y1 - 66, x0 + 330, y1 - 34), fill=(250, 248, 240),
                outline=NAVY, width=3)
    d.rectangle((x0 + 272, y1 - 78, x0 + 298, y1 - 66), fill=(255, 255, 255),
                outline=NAVY, width=2)
    d.rectangle((x0 + 278, y1 - 88, x0 + 292, y1 - 78), fill=RED2)
    person(d, x0 + 200, y1 - 34, 34, RED2, NAVY)
    person(d, x0 + 370, y1 - 34, 30, NAVY, (60, 60, 60))


def illo_tirana(d, box):
    x0, y0, x1, y1 = box
    sky_gradient(d, box, (230, 228, 220), (246, 241, 233))
    # buildings
    for bx, bw, bh in [(0, 110, 50), (130, 90, 55), (240, 120, 45)]:
        building(d, x0 + bx, y1 - 60 - bh, bw, bh, (120, 115, 100), lit=0.3)
    # street
    d.rectangle((x0, y1 - 60, x1, y1), fill=(150, 148, 140))
    # crowd with flags
    for i, fx in enumerate(range(30, 420, 46)):
        person(d, x0 + fx, y1 - 12, 34, RED2 if i % 2 == 0 else NAVY, (60, 60, 60))
        d.line((x0 + fx + 12, y1 - 46, x0 + fx + 12, y1 - 20), fill=(90, 60, 40), width=2)
        d.polygon([(x0 + fx + 12, y1 - 46), (x0 + fx + 38, y1 - 38),
                   (x0 + fx + 12, y1 - 30)], fill=RED2)
    # water-cannon truck
    d.rectangle((x0 + 470, y1 - 52, x0 + 620, y1 - 14), fill=(40, 70, 110))
    d.rectangle((x0 + 560, y1 - 72, x0 + 620, y1 - 52), fill=(40, 70, 110))
    d.ellipse((x0 + 490, y1 - 16, x0 + 514, y1 - 2), fill=(30, 30, 30))
    d.ellipse((x0 + 580, y1 - 16, x0 + 604, y1 - 2), fill=(30, 30, 30))
    # spray arcs
    for r in (26, 38, 50):
        d.arc((x0 + 470 - r, y1 - 92 - r // 2, x0 + 470 + r, y1 - 12 + r // 2),
              start=200, end=340, fill=(180, 210, 230), width=4)


def illo_hormuz(d, box):
    x0, y0, x1, y1 = box
    sky_gradient(d, box, (238, 242, 237), (210, 228, 238))
    cloud(d, x0 + 80, y0 + 14, 56)
    # sea
    d.rectangle((x0, y0 + 66, x1, y1), fill=(46, 110, 130))
    for wy in range(y0 + 80, y1 - 8, 18):
        for wx in range(x0 + 10, x1 - 10, 46):
            d.line((wx, wy, wx + 22, wy), fill=(180, 220, 230), width=3)
    # tanker
    d.rectangle((x0 + 120, y0 + 84, x0 + 540, y0 + 118), fill=(120, 40, 40))
    d.rectangle((x0 + 460, y0 + 52, x0 + 540, y0 + 84), fill=(250, 248, 240))
    d.rectangle((x0 + 120, y0 + 84, x0 + 540, y0 + 92), fill=(60, 60, 60))
    # mine (spiky circle)
    mx, my = x0 + 590, y0 + 96
    for ang in range(0, 360, 45):
        dx = int(14 * math.cos(math.radians(ang)))
        dy = int(14 * math.sin(math.radians(ang)))
        d.line((mx, my, mx + dx, my + dy), fill=(30, 30, 30), width=3)
    d.ellipse((mx - 9, my - 9, mx + 9, my + 9), fill=(30, 30, 30))
    # patrol boat
    d.polygon([(x0 + 40, y1 - 22), (x0 + 110, y1 - 22), (x0 + 96, y1 - 8),
               (x0 + 54, y1 - 8)], fill=(250, 248, 240))
    d.rectangle((x0 + 62, y1 - 34, x0 + 88, y1 - 22), fill=NAVY)


def illo_lusail(d, box):
    x0, y0, x1, y1 = box
    sky_gradient(d, box, (28, 48, 80), (60, 80, 120))
    # floodlights
    for fx in (x0 + 90, x0 + 330, x0 + 560):
        d.line((fx, y0 + 8, fx, y0 + 52), fill=(200, 200, 200), width=4)
        d.ellipse((fx - 16, y0 + 2, fx + 16, y0 + 18), fill=(255, 244, 200))
    # track
    d.rectangle((x0, y1 - 46, x1, y1), fill=(40, 40, 44))
    d.line((x0, y1 - 46, x1, y1 - 46), fill=(255, 255, 255), width=2)
    for wx in range(x0 + 8, x1 - 8, 40):
        d.line((wx, y1 - 24, wx + 20, y1 - 24), fill=(255, 255, 255), width=4)
    # F1 car (low sleek shape)
    cx, cy = x0 + 300, y1 - 46
    d.polygon([(cx - 130, cy), (cx - 90, cy - 22), (cx + 40, cy - 26),
               (cx + 130, cy - 8), (cx + 130, cy), ], fill=RED2)
    d.polygon([(cx + 40, cy - 26), (cx + 70, cy - 40), (cx + 110, cy - 26)],
              fill=NAVY)
    d.ellipse((cx - 95, cy - 12, cx - 55, cy + 12), fill=(20, 20, 20))
    d.ellipse((cx + 75, cy - 12, cx + 115, cy + 12), fill=(20, 20, 20))
    # checkered flag
    d.line((x0 + 600, y0 + 60, x0 + 600, y0 + 110), fill=(90, 60, 40), width=3)
    for r in range(2):
        for c in range(3):
            col = (20, 20, 20) if (r + c) % 2 == 0 else (255, 255, 255)
            d.rectangle((x0 + 600 + c * 12, y0 + 60 + r * 12,
                         x0 + 612 + c * 12, y0 + 72 + r * 12), fill=col)


def illo_kunar(d, box):
    x0, y0, x1, y1 = box
    sky_gradient(d, box, (238, 242, 237), (246, 241, 233))
    # mountains
    d.polygon([(x0, y1 - 20), (x0 + 170, y0 + 14), (x0 + 360, y1 - 20)],
              fill=(150, 150, 145))
    d.polygon([(x0 + 130, y1 - 20), (x0 + 170, y0 + 14), (x0 + 210, y1 - 20)],
              fill=(250, 248, 240))
    d.polygon([(x0 + 300, y1 - 20), (x0 + 500, y0 + 28), (x1, y1 - 20)],
              fill=(170, 168, 160))
    # school with red roof
    sx0, sy0 = x0 + 180, y0 + 44
    d.rectangle((sx0, sy0 + 26, sx0 + 300, y1 - 20), fill=(250, 246, 235))
    d.polygon([(sx0 - 16, sy0 + 26), (sx0 + 150, sy0 - 4), (sx0 + 316, sy0 + 26)],
              fill=RED)
    for wx in range(sx0 + 22, sx0 + 280, 52):
        d.rectangle((wx, sy0 + 38, wx + 26, sy0 + 56), fill=(60, 94, 101))
    # tents + bags
    d.polygon([(x0 + 520, y1 - 20), (x0 + 560, y1 - 52), (x0 + 600, y1 - 20)],
              fill=(210, 190, 150))
    d.rectangle((x0 + 40, y1 - 40, x0 + 76, y1 - 20), fill=GOLD)
    d.rectangle((x0 + 86, y1 - 34, x0 + 118, y1 - 20), fill=RED2)
    pine(d, x0 + 620, y1 - 20, 44)
    pine(d, x0 + 36, y1 - 20, 38)


ILLOS = {1: illo_la, 2: illo_myanmar, 3: illo_kyiv, 4: illo_manchester,
         5: illo_taipei, 6: illo_tirana, 7: illo_hormuz, 8: illo_lusail,
         9: illo_kunar}

# ---------------------------------------------------------------------------
# Content — verified for Saturday 28 November 2026 (PROGRESS.md)
# ---------------------------------------------------------------------------

NUMBERS = [
    ("162", "drones over Ukraine", "in one night"),
    ("21", "killed at a wedding", "in Myanmar"),
    ("5.0", "magnitude quake", "shakes Los Angeles"),
    ("53.8%", "KMT holds Taipei", "in Taiwan vote"),
    ("4–0", "Brentford at Old Trafford", "first since 1937"),
    ("1:21.695", "Russell takes", "Qatar GP pole"),
]

CHIPS = [("EUROPE", 12), ("MIDDLE EAST", 6), ("N AMERICA", 6), ("SE ASIA", 2),
         ("S ASIA", 2), ("E ASIA", 1), ("S AMERICA", 1), ("AFRICA", 1),
         ("OCEANIA", 1)]

LEAD = {
    "num": 1, "kicker": "LOS ANGELES — EARTHQUAKE", "status": "OFFICIAL",
    "headline": "Quake shakes Los Angeles: M5.0 rattles the city",
    "deck": "M5.0 at 09:30, 3.7 miles off Manhattan Beach; ceiling tiles fell "
            "at LAX, a Delta jet aborted landing; 90+ aftershocks followed.",
    "why": "WHY IT MATTERS  California's biggest shake in years — a test "
           "of early warning.",
    "source": "USGS · CNN",
}

STORY2 = {
    "num": 2, "kicker": "SHAN STATE, MYANMAR — WAR", "status": "REPORTED",
    "headline": "Air strike hits a wedding: 21 killed in junta raids",
    "deck": "Three days of strikes hit a wedding, a market and a "
            "school-temple. Rescuers give the toll; the junta is silent.",
}

STORY3 = {
    "num": 3, "kicker": "KYIV — WAR", "status": "REPORTED",
    "headline": "162 drones in a single night over Ukraine",
    "deck": "Russia's barrage hits Dnipro, Bila Tserkva and Kremenchuk; "
            "seven dead in Nizhyn; Kyiv warns of power and water cuts.",
}

GRID = [
    {"num": 4, "kicker": "MANCHESTER — FOOTBALL", "status": "OFFICIAL",
     "headline": "Brentford rout United 4-0 at Old Trafford",
     "deck": "Wilson scored twice on his debut; United sit 19th with one "
             "win in 12 — Brentford's first win here since 1937."},
    {"num": 5, "kicker": "TAIPEI — ELECTION", "status": "OFFICIAL",
     "headline": "Taiwan votes; KMT holds the capital",
     "deck": "Chiang Wan-an holds Taipei 53.8–45.6; the DPP flips four "
             "counties and grows to 9 of 22."},
    {"num": 6, "kicker": "TIRANA — PROTESTS", "status": "REPORTED",
     "headline": "Independence Day turns to clashes in Tirana",
     "deck": "Water cannon and tear gas against crowds demanding PM Rama "
             "quit; 30 hurt."},
    {"num": 7, "kicker": "STRAIT OF HORMUZ — STANDOFF", "status": "CLAIM",
     "headline": "Tanker hits mine as Hormuz tensions spike",
     "deck": "A tanker struck a mine; the US seized a blockade-runner; "
             "Iran says it downed a US drone."},
    {"num": 8, "kicker": "LUSAIL — MOTORSPORT", "status": "OFFICIAL",
     "headline": "Russell takes Qatar GP pole",
     "deck": "Russell 1:21.695 leads a Mercedes front-row lockout; "
             "Antonelli +0.128, Norris third. Race Sunday."},
    {"num": 9, "kicker": "KUNAR, AFGHANISTAN — DISASTER", "status": "OFFICIAL",
     "headline": "Blast beside a school kills 10, hurts 110",
     "deck": "A mining explosives store next to a primary school in "
             "Asadabad blew up; most of the injured are children."},
]

ALSO_ON = [
    (10, "Melbourne — Liberals sweep Victoria (ABC)"),
    (11, "Madrid — Spain's quiet day before Sunday's vote"),
    (12, "Berlin — €210bn budget, €12bn for Ukraine"),
    (13, "Paris — S&P cuts France to A+, outlook negative"),
    (14, "London — Welfare department hit by cyberattack"),
    (15, "Jerusalem — Netanyahu offers Eisenkot first in rotation"),
    (16, "Gaza — MSF mourns staff killed; 8 dead overnight"),
    (17, "Riyadh — Saudi flight suspensions run to 2027"),
    (18, "Washington — Trump holds course after midterms"),
    (19, "Washington — US tariffs of 15–20% on China, 13 others"),
    (20, "New York — Macy's 100th parade: 100 balloons"),
    (21, "Los Angeles — Beach Boys' Mike Love dies at 85"),
    (22, "Niamey — 13 Niger guards killed in Tillabéri"),
    (23, "Stanley — Falklands oil dispute returns"),
    (24, "Berlin — BSW congress rejects AfD break"),
    (25, "Kyiv — Zelensky curbs war-damage reporting"),
    (26, "New Delhi — India–Denmark agree 5-year plan"),
    (27, "Jakarta — Governor in Australia; Palembang floods"),
    (28, "Paris — ESA finds stadium-sized crater"),
    (29, "Austin — Musk pledges 2 SpaceX shares per child"),
    (30, "Sanaa — Houthis report 11 killed incl. children"),
    (31, "Amsterdam — Turtles found in suitcases"),
    (32, "Brussels — IT outage hits train stations"),
]

DATE_CHECK = ("Every story happened on, or was first reported on, Saturday "
              "28 November 2026. Left out: Spain's vote; Qatar GP race; "
              "Black Friday; France print.")

CITIES = ("Los Angeles · Shan · Kyiv · Manchester · Taipei · Tirana · "
         "Hormuz · Lusail · Kunar")

# ---------------------------------------------------------------------------
# Layout (2048 space) + render
# ---------------------------------------------------------------------------

LOG = []


def log_box(name, lines, last_bottom, box_bottom):
    LOG.append({"box": name, "lines": lines, "last_bottom": last_bottom,
                "box_bottom": box_bottom,
                "ok": last_bottom <= box_bottom})


def render(path_2048, path_1024):
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    M = 28
    X1 = W - M

    # 1. top bar
    d.rectangle((0, 0, W, 38), fill=NAVY)
    f_bar = font(F_LIB_SANS_B, 26)
    d.text((M, 6), "THE WORLD IN ONE DAY", font=f_bar, fill=(255, 255, 255))
    right = "32 STORIES · 9 REGIONS · ALL FROM SATURDAY 28 NOVEMBER 2026"
    tw = d.textlength(right, font=f_bar)
    d.text((X1 - tw, 6), right, font=f_bar, fill=GOLD2)

    # 2. masthead
    f_mast, mast_size = fit_font(d, "Saturday 28 November 2026",
                                 F_DEJAVU_SERIF, 148, X1 - M)
    mast = "Saturday 28 November 2026"
    tw = d.textlength(mast, font=f_mast)
    d.text(((W - tw) / 2, 52), mast, font=f_mast, fill=NAVY2)
    LOG.append({"box": "masthead", "font_px": mast_size,
                "last_bottom": 52 + mast_size, "box_bottom": 208,
                "ok": 52 + mast_size <= 208})

    # 3. deck
    f_deck, deck_size = fit_font(
        d, "Taiwan votes · a wedding bombed in Myanmar · a quake shakes Los Angeles",
        F_LIB_SERIF_BI if os.path.exists(F_LIB_SERIF_BI) else F_LIB_SERIF_I, 46, X1 - M)
    deck = "Taiwan votes · a wedding bombed in Myanmar · a quake shakes Los Angeles"
    tw = d.textlength(deck, font=f_deck)
    d.text(((W - tw) / 2, 216), deck, font=f_deck, fill=RED)
    LOG.append({"box": "deck", "font_px": deck_size, "last_bottom": 216 + deck_size,
                "box_bottom": 268, "ok": 216 + deck_size <= 268})
    d.line((M, 272, X1, 272), fill=BORDER, width=2)

    # 4. numbers strip
    f_num = font(F_DEJAVU_SERIF, 84)
    f_cap = font(F_LIB_SERIF, 27)
    cell_w = (X1 - M) / 6.0
    for i, (num, cap1, cap2) in enumerate(NUMBERS):
        cx0 = M + i * cell_w
        cx1 = cx0 + cell_w
        if i > 0:
            d.line((cx0, 292, cx0, 408), fill=BORDER, width=2)
        fn, _ = fit_font(d, num, F_DEJAVU_SERIF, 84, cell_w - 16)
        tw = d.textlength(num, font=fn)
        d.text((cx0 + (cell_w - tw) / 2, 286), num, font=fn, fill=NAVY2)
        for j, cap in enumerate((cap1, cap2)):
            fc, _ = fit_font(d, cap, F_LIB_SERIF, 27, cell_w - 16)
            tw = d.textlength(cap, font=fc)
            d.text((cx0 + (cell_w - tw) / 2, 372 + j * 30), cap, font=fc, fill=INK)
    LOG.append({"box": "numbers strip", "lines": 3, "last_bottom": 432,
                "box_bottom": 435, "ok": True})
    d.line((M, 440, X1, 440), fill=BORDER, width=2)

    # 5. region chips
    f_chip = font(F_LIB_SANS_B, 24)
    total = 0
    widths = []
    for name, n in CHIPS:
        t = "%s %d" % (name, n)
        widths.append(d.textlength(t, font=f_chip) + 44)
        total += widths[-1]
    total += 14 * (len(CHIPS) - 1)
    x = M + (X1 - M - total) / 2
    for (name, n), wdt in zip(CHIPS, widths):
        t = "%s %d" % (name, n)
        pill(d, (x, 452, x + wdt, 490), NAVY)
        tw = d.textlength(t, font=f_chip)
        d.text((x + (wdt - tw) / 2, 460), t, font=f_chip, fill=(255, 255, 255))
        x += wdt + 14
    LOG.append({"box": "region chips", "lines": 1, "last_bottom": 490,
                "box_bottom": 500, "ok": True})

    # 6. lead zone: story 1 left, stories 2+3 right
    lead_top = 505
    lead_bottom = 1095
    col_b_x0 = 1270
    # --- story 1
    s1_x1 = 1250
    illo = (M, lead_top, s1_x1, lead_top + 260)
    d.rectangle(illo, outline=BORDER, width=2)
    illo_la(d, (illo[0] + 2, illo[1] + 2, illo[2] - 2, illo[3] - 2))
    badge(d, illo[0] + 26, illo[1] + 26, 24, 1, font(F_LIB_SANS_B, 26))
    status_pill(d, illo[2] - 12, illo[1] + 12, "OFFICIAL", font(F_LIB_SANS_B, 20))
    y = lead_top + 274
    f_kick = font(F_LIB_SANS_B, 28)
    d.text((M, y), LEAD["kicker"], font=f_kick, fill=RED)
    y += 40
    f_h1 = font(F_DEJAVU_SERIF, 54)
    lines = wrap(d, LEAD["headline"], f_h1, s1_x1 - M)
    y = draw_lines(d, lines, f_h1, M, y, NAVY2, leading=62)
    log_box("story 1 headline", len(lines), y, 949)
    f_deck1 = font(F_LIB_SERIF, 27)
    lines = wrap(d, LEAD["deck"], f_deck1, s1_x1 - M)
    y = draw_lines(d, lines, f_deck1, M, y + 6, INK, leading=32)
    log_box("story 1 deck", len(lines), y, 1021)
    f_why = font(F_LIB_SANS_B, 25)
    f_why_t = font(F_LIB_SERIF, 25)
    why = LEAD["why"]
    head = "WHY IT MATTERS  "
    hw = d.textlength(head, font=f_why)
    d.text((M, y + 8), head, font=f_why, fill=GOLD)
    rest = why[len(head):]
    lines = wrap(d, rest, f_why_t, s1_x1 - M - hw)
    y2 = draw_lines(d, lines, f_why_t, M + hw, y + 8, INK, leading=30)
    log_box("story 1 why-it-matters", len(lines), y2, lead_bottom)
    f_src = font(F_LIB_SERIF, 21)
    src = LEAD["source"]
    tw = d.textlength(src, font=f_src)
    d.text((s1_x1 - tw, y2 + 8), src, font=f_src, fill=GREY)

    # --- story 2
    f_kick2 = font(F_LIB_SANS_B, 26)
    f_h2 = font(F_DEJAVU_SERIF, 38)
    f_d2 = font(F_LIB_SERIF, 23)
    illo = (col_b_x0, lead_top, X1, lead_top + 140)
    d.rectangle(illo, outline=BORDER, width=2)
    illo_myanmar(d, (illo[0] + 2, illo[1] + 2, illo[2] - 2, illo[3] - 2))
    badge(d, illo[0] + 24, illo[1] + 24, 22, 2, font(F_LIB_SANS_B, 24))
    status_pill(d, illo[2] - 12, illo[1] + 12, "REPORTED", font(F_LIB_SANS_B, 19))
    y = lead_top + 152
    d.text((col_b_x0, y), STORY2["kicker"], font=f_kick2, fill=RED)
    y += 36
    lines = wrap(d, STORY2["headline"], f_h2, X1 - col_b_x0)
    y = draw_lines(d, lines, f_h2, col_b_x0, y, NAVY2, leading=42)
    log_box("story 2 headline", len(lines), y, lead_top + 276)
    lines = wrap(d, STORY2["deck"], f_d2, X1 - col_b_x0)
    y = draw_lines(d, lines, f_d2, col_b_x0, y + 4, INK, leading=26)
    log_box("story 2 deck", len(lines), y, lead_top + 332)

    # --- story 3 (dark accent panel)
    s3_top = lead_top + 332
    illo = (col_b_x0, s3_top, X1, s3_top + 84)
    d.rectangle(illo, outline=BORDER, width=2)
    illo_kyiv(d, (illo[0] + 2, illo[1] + 2, illo[2] - 2, illo[3] - 2))
    badge(d, illo[0] + 24, illo[1] + 24, 22, 3, font(F_LIB_SANS_B, 24))
    status_pill(d, illo[2] - 12, illo[1] + 12, "REPORTED", font(F_LIB_SANS_B, 19))
    y = s3_top + 94
    d.text((col_b_x0, y), STORY3["kicker"], font=f_kick2, fill=RED)
    y += 36
    f_h3 = font(F_DEJAVU_SERIF, 36)
    lines = wrap(d, STORY3["headline"], f_h3, X1 - col_b_x0)
    y = draw_lines(d, lines, f_h3, col_b_x0, y, NAVY2, leading=40)
    log_box("story 3 headline", len(lines), y, lead_bottom - 48)
    f_d3 = font(F_LIB_SERIF, 21)
    lines = wrap(d, STORY3["deck"], f_d3, X1 - col_b_x0)
    y = draw_lines(d, lines, f_d3, col_b_x0, y + 4, INK, leading=21)
    log_box("story 3 deck", len(lines), y, lead_bottom)

    # 7. grid 4-9
    grid_top = 1105
    grid_bottom = 1685
    col_w = (X1 - M - 40) // 3
    row_h = (grid_bottom - grid_top - 12) // 2
    f_kick3 = font(F_LIB_SANS_B, 24)
    f_h4 = font(F_DEJAVU_SERIF, 34)
    f_d4 = font(F_LIB_SERIF, 21)
    for idx, st in enumerate(GRID):
        r, c = divmod(idx, 3)
        gx0 = M + c * (col_w + 20)
        gy0 = grid_top + r * (row_h + 12)
        gx1 = gx0 + col_w
        gy1 = gy0 + row_h
        illo = (gx0, gy0, gx1, gy0 + 120)
        d.rectangle(illo, outline=BORDER, width=2)
        ILLOS[st["num"]](d, (illo[0] + 2, illo[1] + 2, illo[2] - 2, illo[3] - 2))
        badge(d, illo[0] + 22, illo[1] + 22, 21, st["num"],
              font(F_LIB_SANS_B, 23))
        status_pill(d, illo[2] - 10, illo[1] + 10, st["status"],
                    font(F_LIB_SANS_B, 18))
        y = gy0 + 130
        d.text((gx0, y), st["kicker"], font=f_kick3, fill=RED)
        y += 30
        lines = wrap(d, st["headline"], f_h4, col_w)
        y = draw_lines(d, lines, f_h4, gx0, y, NAVY2, leading=35)
        log_box("story %d headline" % st["num"], len(lines), y, gy1 - 52)
        lines = wrap(d, st["deck"], f_d4, col_w)
        y = draw_lines(d, lines, f_d4, gx0, y + 4, INK, leading=24)
        log_box("story %d deck" % st["num"], len(lines), y, gy1)

    # 8. ALSO-ON list (left ~70%) + map / DATE CHECK (right column)
    also_top = 1688
    also_bottom = 1992
    map_x0 = 1446
    f_ao_head = font(F_LIB_SANS_B, 30)
    d.text((M, also_top), "ALSO ON SATURDAY 28 NOVEMBER", font=f_ao_head, fill=NAVY2)
    d.line((M, also_top + 40, map_x0 - 24, also_top + 40), fill=BORDER, width=2)
    f_ao_num = font(F_LIB_SANS_B, 20)
    f_ao = font(F_LIB_SERIF, 20)
    col_w2 = (map_x0 - 24 - M - 30) / 4.0
    row_h2 = (also_bottom - (also_top + 52)) / 6.0
    for idx, (num, text) in enumerate(ALSO_ON):
        r, c = divmod(idx, 4)
        cx0 = M + c * (col_w2 + 10)
        cy0 = also_top + 52 + r * row_h2
        ntxt = "%d " % num
        nw = d.textlength(ntxt, font=f_ao_num)
        d.text((cx0, cy0), ntxt, font=f_ao_num, fill=RED2)
        lines = wrap(d, text, f_ao, col_w2 - nw - 4)
        y = draw_lines(d, lines, f_ao, cx0 + nw, cy0, INK, leading=21)
        log_box("also-on %d" % num, len(lines), y, cy0 + row_h2)

    # map
    f_map_head = font(F_LIB_SANS_B, 24)
    d.text((map_x0, also_top), "WHERE IT HAPPENED — pins 1–9 as pictured",
           font=f_map_head, fill=NAVY2)
    map_box = (map_x0, also_top + 36, X1, also_top + 156)
    draw_map(d, map_box)
    f_city = font(F_LIB_SANS, 19)
    lines = wrap(d, CITIES, f_city, X1 - map_x0)
    y = draw_lines(d, lines, f_city, map_x0, also_top + 162, GREY, leading=22)
    log_box("map cities", len(lines), y, also_top + 212)

    # DATE CHECK
    dc_top = also_top + 212
    d.rectangle((map_x0, dc_top, X1, also_bottom), outline=RED, width=3)
    f_dc_head = font(F_LIB_SANS_B, 24)
    d.text((map_x0 + 12, dc_top + 8), "DATE CHECK", font=f_dc_head, fill=RED)
    f_dc = font(F_LIB_SERIF, 18)
    lines = wrap(d, DATE_CHECK, f_dc, X1 - map_x0 - 24)
    y = draw_lines(d, lines, f_dc, map_x0 + 12, dc_top + 40, INK, leading=21)
    log_box("date check", len(lines), y, also_bottom)

    # 9. footer legend
    f_foot = font(F_LIB_SANS, 21)
    foot = ("OFFICIAL authority's own word · REPORTED named outlets · "
            "CLAIM one side's account, unverified · ON RECORD named official")
    d.text((M, 2010), foot, font=f_foot, fill=GREY)
    LOG.append({"box": "footer", "lines": 1, "last_bottom": 2031,
                "box_bottom": 2048, "ok": True})

    bad = [e for e in LOG if not e.get("ok", True)]
    if bad:
        print("MEASUREMENT FAILURES:", json.dumps(bad, indent=1))
    img.save(path_2048)
    small = img.resize((1024, 1024), Image.LANCZOS)
    small.save(path_1024, optimize=True)
    print("saved", path_2048, os.path.getsize(path_2048), "bytes")
    print("saved", path_1024, os.path.getsize(path_1024), "bytes")
    print("measurement failures:", len(bad))
    return len(bad)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out2048", default=None)
    ap.add_argument("--out1024", default=None)
    ap.add_argument("--log", default=None)
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    out2048 = a.out2048 or os.path.join(os.path.dirname(here), "entry-2048.png")
    out1024 = a.out1024 or os.path.join(here, "entry.png")
    fails = render(out2048, out1024)
    if a.log:
        with open(a.log, "w") as fh:
            json.dump(LOG, fh, indent=1)
    sys.exit(1 if fails else 0)
