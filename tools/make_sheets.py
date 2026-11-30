#!/usr/bin/env python3
"""Draw the printable sheets used by activities: pixel grids, dot boards, hand-illusion demo.

Writes PNGs at 300 dpi into img/sheets/. Run: python3 tools/make_sheets.py
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "img" / "sheets"
DPI = 300
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
INK = (31, 42, 68)
SOFT = (120, 128, 145)
LINE = (150, 156, 170)
COLORS = {"R": (229, 57, 53), "G": (46, 158, 79), "B": (30, 120, 215), "K": (34, 34, 34)}
PEN = [(34, 34, 34), (30, 120, 215), (229, 57, 53), (46, 158, 79)]  # black, blue, red, green


def font(px):
    return ImageFont.truetype(FONT, int(px))


def save(img, name):
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / name, dpi=(DPI, DPI), optimize=True)
    print("🖼️ ", name, img.size)


def label_line(draw, x, y, text, size):
    draw.text((x, y), text, fill=INK, font=font(size))


# ---------- pixel art ----------

def pixel_grid(name="pixel-grid.png", n=10, inches=4.4):
    """Blank n×n grid with A–J rows and 1–10 columns, and a Name line."""
    w = int(inches * DPI)
    head = int(0.42 * DPI)
    pad = int(0.32 * DPI)
    cell = (w - pad - 4) // n
    h = head + pad + cell * n + 4
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    label_line(d, 0, 6, "Name: ______________________", 0.17 * DPI)
    x0, y0 = pad, head + pad
    f = font(cell * 0.38)
    for i in range(n):
        d.text((x0 + i * cell + cell / 2, y0 - pad / 2), str(i + 1), fill=SOFT, font=f, anchor="mm")
        d.text((pad / 2, y0 + i * cell + cell / 2), "ABCDEFGHIJKLMNOP"[i], fill=SOFT, font=f, anchor="mm")
    for i in range(n + 1):
        lw = 4 if i in (0, n) else 2
        d.line([(x0 + i * cell, y0), (x0 + i * cell, y0 + n * cell)], fill=LINE, width=lw)
        d.line([(x0, y0 + i * cell), (x0 + n * cell, y0 + i * cell)], fill=LINE, width=lw)
    save(img, name)


PATTERNS = {
    "Heart  (red)": [
        ".RR.RR.",
        "RRRRRRR",
        "RRRRRRR",
        ".RRRRR.",
        "..RRR..",
        "...R...",
    ],
    "Tree  (green + black)": [
        "...G...",
        "..GGG..",
        ".GGRGG.",
        "GGGGGGG",
        "...K...",
        "...K...",
    ],
    "Fish  (blue + black)": [
        "..BBB...B",
        ".BBBBB.BB",
        "BKBBBBBB.",
        ".BBBBB.BB",
        "..BBB...B",
    ],
}


def pixel_patterns(name="pixel-patterns.png", inches=6.6):
    w = int(inches * DPI)
    cell = int(0.25 * DPI)
    gap = int(0.22 * DPI)
    title = int(0.32 * DPI)
    rows = max(len(p) for p in PATTERNS.values())
    h = title + rows * cell + 10
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    widths = [len(p[0]) * cell for p in PATTERNS.values()]
    x = (w - sum(widths) - gap * (len(widths) - 1)) // 2
    for (label, pat), pw in zip(PATTERNS.items(), widths):
        d.text((x + pw / 2, title / 2), label, fill=INK, font=font(0.13 * DPI), anchor="mm")
        for r, row in enumerate(pat):
            for c, ch in enumerate(row):
                box = [x + c * cell, title + r * cell, x + (c + 1) * cell, title + (r + 1) * cell]
                d.rectangle(box, fill=COLORS.get(ch, "white"), outline=LINE, width=2)
        x += pw + gap
    save(img, name)


# ---------- dots & boxes ----------

def dot_board(name, n=6, inches=4.4, title="Dots & Boxes", stars=(), tri=False):
    w = int(inches * DPI)
    head = int(0.42 * DPI)
    pad = int(0.3 * DPI)
    span = w - 2 * pad
    step = span / (n - 1)
    h = head + pad * 2 + int(step * (n - 1) * (math.sqrt(3) / 2 if tri else 1))
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    label_line(d, 0, 6, f"{title}:  ________  vs  ________", 0.15 * DPI)
    r = 0.035 * DPI
    for (cx, cy) in stars:  # box (cx, cy) gets a star = 2 points
        sx, sy = pad + (cx + 0.5) * step, head + pad + (cy + 0.5) * step
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            rad = step * (0.32 if k % 2 == 0 else 0.14)
            pts.append((sx + rad * math.cos(ang), sy + rad * math.sin(ang)))
        d.polygon(pts, fill=(255, 214, 102), outline=(201, 138, 0))
    for row in range(n):
        for col in range(n - (row % 2 if tri else 0)):
            if tri:
                x = pad + col * step + (step / 2 if row % 2 else 0)
                y = head + pad + row * step * math.sqrt(3) / 2
            else:
                x, y = pad + col * step, head + pad + row * step
            d.ellipse([x - r, y - r, x + r, y + r], fill=INK)
    save(img, name)


# ---------- 3D hand illusion ----------

def hand_inside(x, y):
    """A simple hand (palm, 4 fingers, thumb, wrist) in a 600×720 box."""
    def rrect(x0, y0, x1, y1, rad):
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        cx = min(max(x, x0 + rad), x1 - rad)
        cy = min(max(y, y0 + rad), y1 - rad)
        return (x - cx) ** 2 + (y - cy) ** 2 <= rad ** 2

    def ellipse(cx, cy, rx, ry, deg):
        a = math.radians(deg)
        dx, dy = x - cx, y - cy
        u = dx * math.cos(a) + dy * math.sin(a)
        v = -dx * math.sin(a) + dy * math.cos(a)
        return (u / rx) ** 2 + (v / ry) ** 2 <= 1

    return (rrect(175, 320, 430, 610, 70) or rrect(178, 130, 236, 380, 29) or rrect(243, 88, 301, 380, 29)
            or rrect(308, 115, 366, 380, 29) or rrect(373, 185, 427, 390, 27)
            or ellipse(165, 455, 42, 118, -38) or rrect(230, 560, 375, 720, 20))


def hand_field(W=600, H=720, res=3):
    """Inside mask + approximate distance to the edge (two-pass chamfer), on a res-unit grid."""
    gw, gh = W // res + 1, H // res + 1
    inside = [[hand_inside(i * res, j * res) for i in range(gw)] for j in range(gh)]
    big = 10 ** 9
    dist = [[big if inside[j][i] else 0 for i in range(gw)] for j in range(gh)]
    a, b = 1.0, 1.414
    for j in range(gh):
        for i in range(gw):
            if dist[j][i]:
                for di, dj, c in ((-1, 0, a), (0, -1, a), (-1, -1, b), (1, -1, b)):
                    ii, jj = i + di, j + dj
                    if 0 <= ii < gw and 0 <= jj < gh:
                        dist[j][i] = min(dist[j][i], dist[jj][ii] + c)
    for j in range(gh - 1, -1, -1):
        for i in range(gw - 1, -1, -1):
            if dist[j][i]:
                for di, dj, c in ((1, 0, a), (0, 1, a), (1, 1, b), (-1, 1, b)):
                    ii, jj = i + di, j + dj
                    if 0 <= ii < gw and 0 <= jj < gh:
                        dist[j][i] = min(dist[j][i], dist[jj][ii] + c)
    return inside, dist, res


def hand_panel(stage, field, px_w, caption=None):
    """stage 1 = traced outline, 2 = straight lines stop at the outline, 3 = humps (finished)."""
    inside, dist, res = field
    W, H = 600, 720
    ss = 2  # supersample for smooth lines
    s = px_w * ss / W
    cap = int(0.3 * DPI * ss) if caption else 0
    img = Image.new("RGB", (int(W * s), int(H * s) + cap), "white")
    d = ImageDraw.Draw(img)
    # outline: edges of the mask
    mask = Image.new("L", (int(W * s), int(H * s)), 0)
    md = ImageDraw.Draw(mask)
    for j, row in enumerate(inside):
        for i, v in enumerate(row):
            if v:
                md.rectangle([i * res * s, j * res * s, (i + 1) * res * s, (j + 1) * res * s], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(2 * ss)).point(lambda p: 255 if p > 128 else 0)
    edge = mask.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
    if stage < 3:
        grey = (95, 95, 95) if stage == 1 else (150, 150, 150)
        img.paste(Image.new("RGB", edge.size, grey), (0, 0), edge)
    if stage >= 2:
        gap, D, Hh = 16, 90, 36
        for k, y0 in enumerate(range(18, H, gap)):
            color = PEN[k % 4]
            pts, prev_in = [], None
            for x in range(0, W + 1, 2):
                gi, gj = min(x // res, len(inside[0]) - 1), min(y0 // res, len(inside) - 1)
                is_in = inside[gj][gi]
                if stage == 2 and is_in:
                    if len(pts) > 1:
                        d.line(pts, fill=color, width=max(2, int(2.6 * ss * s)))
                    pts = []
                    continue
                dd = min(dist[gj][gi] * res, D) / D if is_in else 0
                off = Hh * (1 - (1 - dd) ** 2)
                pts.append((x * s, (y0 - off) * s))
            if len(pts) > 1:
                d.line(pts, fill=color, width=max(2, int(2.6 * ss * s)), joint="curve")
    if caption:
        d.text((img.width / 2, int(H * s) + cap / 2), caption, fill=INK, font=font(0.13 * DPI * ss), anchor="mm")
    return img.resize((img.width // ss, img.height // ss), Image.LANCZOS)


def hand_sheets():
    field = hand_field()
    panel_w = int(2.05 * DPI)
    steps = [hand_panel(1, field, panel_w, "1. Trace your hand"),
             hand_panel(2, field, panel_w, "2. Lines stop at the edge"),
             hand_panel(3, field, panel_w, "3. Hump over the hand!")]
    gap = int(0.12 * DPI)
    strip = Image.new("RGB", (sum(p.width for p in steps) + gap * 2, steps[0].height), "white")
    x = 0
    for p in steps:
        strip.paste(p, (x, 0))
        x += p.width + gap
    save(strip, "hand-steps.png")
    save(hand_panel(3, field, int(3.6 * DPI)), "hand-example.png")


def stack(names, out, gap_in=0.35):
    """Stack sheets into one image so a printed pair can never split across two pages."""
    ims = [Image.open(OUT / n) for n in names]
    gap = int(gap_in * DPI)
    w = max(i.width for i in ims)
    img = Image.new("RGB", (w, sum(i.height for i in ims) + gap * (len(ims) - 1)), "white")
    y = 0
    for i in ims:
        img.paste(i, ((w - i.width) // 2, y))
        y += i.height + gap
    save(img, out)


if __name__ == "__main__":
    pixel_grid()
    pixel_patterns()
    dot_board("dots-6.png", n=6)
    dot_board("dots-bonus.png", n=6, title="Bonus stars", stars=((1, 1), (3, 0), (0, 3), (2, 2), (4, 4), (3, 3)))
    dot_board("dots-triangle.png", n=8, title="Triangles", tri=True)
    dot_board("dots-big.png", n=10, inches=6.4, title="Marathon")
    hand_sheets()
    stack(["pixel-grid.png", "pixel-grid.png"], "pixel-grid-x2.png")
    stack(["dots-6.png", "dots-6.png"], "dots-6-x2.png")
    stack(["dots-bonus.png", "dots-triangle.png"], "dots-bonus-triangle.png")
