#!/usr/bin/env python3
"""The World in One Day -- 29 November 2026.

A newspaper front page summing up the world's news of Sunday 29 November
2026, drawn from scratch at run time with nothing but the Python standard
library: a tiny PNG encoder, a flat vector illustration per story, and a
hand-built single-stroke capital font. No network, no clock, no randomness,
no files read: run it twice and the bytes are identical.

Stories (all reported on 29 November 2026):
  1. Spain votes in a snap election; the far right may enter government.
  2. Two oil tankers hit sea mines and burn in the Strait of Hormuz.
  3. Zelenskyy offers a ceasefire along the current front line.
  4. An Israeli strike kills two Doctors Without Borders workers in Gaza.
  5. Pakistan sends troops to Saudi Arabia as Houthi attacks continue.
  6. Uganda begins Africa's first mRNA Ebola vaccine trial.
Ticker: Duterte's ICC trial opens; El Nino floods kill 34 in Ecuador;
Taiwan polls; Kamchatka quake 6.2.
"""
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- PNG writer

def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(path, pix, w, h):
    """pix is a bytearray of w*h*3 RGB bytes. Deterministic output."""
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += pix[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + _chunk(b"IHDR", ihdr)
           + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + _chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.pix = bytearray(bg) * (w * h)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.pix[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.pix[i:i + (x1 - x0) * 3] = bytes(c) * (x1 - x0)

    def disc(self, cx, cy, r, c):
        r = int(r)
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            dx = int((r * r - dy * dy) ** 0.5) if abs(dy) <= r else -1
            if dx >= 0:
                self.rect(cx - dx, yy, dx * 2 + 1, 1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            dy = (yy - cy) / float(ry)
            if abs(dy) > 1:
                continue
            dx = int(rx * (1 - dy * dy) ** 0.5)
            self.rect(cx - dx, yy, dx * 2 + 1, 1, c)

    def poly(self, pts, c):
        """Scanline fill of a polygon given as [(x, y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / float(y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.rect(int(xs[k]), y, int(xs[k + 1]) - int(xs[k]) + 1, 1, c)

    def line(self, x0, y0, x1, y1, w, c):
        """Thick line drawn as a chain of discs."""
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        r = max(1, w // 2)
        for s in range(steps + 1):
            t = s / float(steps)
            self.disc(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t), r, c)

    def ring(self, cx, cy, r, w, c):
        """Circle outline of width w."""
        for rr in range(r - w + 1, r + 1):
            self._circle_outline(cx, cy, rr, c)

    def _circle_outline(self, cx, cy, r, c):
        x, y, d = 0, r, 1 - r
        while x <= y:
            for px, py in ((cx + x, cy + y), (cx + y, cy + x), (cx - x, cy + y),
                           (cx - y, cy + x), (cx + x, cy - y), (cx + y, cy - x),
                           (cx - x, cy - y), (cx - y, cy - x)):
                self.set(px, py, c)
            if d < 0:
                d += 2 * x + 3
            else:
                d += 2 * (x - y) + 5
                y -= 1
            x += 1

# ---------------------------------------------------------------- stroke font
# Single-stroke capitals on a 10 x 14 grid (y down). A glyph is strokes
# separated by "|"; each stroke is a polyline "x,y x,y ...".

GLYPHS = {
    "A": "1,14 5,0 9,14 | 3,9 7,9",
    "B": "1,14 1,0 7,0 9,2 9,6 7,8 1,8 | 7,8 9,10 9,12 7,14 1,14",
    "C": "9,3 7,0 3,0 1,2 1,12 3,14 7,14 9,12",
    "D": "1,14 1,0 6,0 9,2 9,12 6,14 1,14",
    "E": "9,0 1,0 1,14 9,14 | 1,7 7,7",
    "F": "1,14 1,0 9,0 | 1,7 7,7",
    "G": "9,3 7,0 3,0 1,2 1,12 3,14 7,14 9,12 9,8 6,8",
    "H": "1,14 1,0 | 9,14 9,0 | 1,7 9,7",
    "I": "5,0 5,14 | 2,0 8,0 | 2,14 8,14",
    "J": "8,0 8,11 6,14 2,14 1,12",
    "K": "1,14 1,0 | 9,0 1,7 | 3,5 9,14",
    "L": "1,0 1,14 9,14",
    "M": "1,14 1,0 5,8 9,0 9,14",
    "N": "1,14 1,0 9,14 9,0",
    "O": "3,0 7,0 9,2 9,12 7,14 3,14 1,12 1,2 3,0",
    "P": "1,14 1,0 7,0 9,2 9,6 7,8 1,8",
    "Q": "3,0 7,0 9,2 9,12 7,14 3,14 1,12 1,2 3,0 | 6,10 9,14",
    "R": "1,14 1,0 7,0 9,2 9,6 7,8 1,8 | 6,8 9,14",
    "S": "9,3 7,0 3,0 1,2 1,6 3,8 7,8 9,10 9,12 7,14 3,14 1,12",
    "T": "1,0 9,0 | 5,0 5,14",
    "U": "1,0 1,12 3,14 7,14 9,12 9,0",
    "V": "1,0 5,14 9,0",
    "W": "1,0 2,14 5,8 8,14 9,0",
    "X": "1,0 9,14 | 9,0 1,14",
    "Y": "1,0 5,7 9,0 | 5,7 5,14",
    "Z": "1,0 9,0 1,14 9,14",
    "0": "3,0 7,0 9,2 9,12 7,14 3,14 1,12 1,2 3,0 | 7,4 3,10",
    "1": "5,0 5,14 | 3,3 5,0 | 2,14 8,14",
    "2": "1,3 3,0 7,0 9,2 9,6 1,14 9,14",
    "3": "1,2 3,0 7,0 9,2 9,6 7,8 9,10 9,12 7,14 3,14 1,12",
    "4": "8,0 8,14 | 1,10 9,10 | 1,10 8,0",
    "5": "9,0 1,0 1,7 7,7 9,9 9,12 7,14 1,14",
    "6": "9,3 7,0 3,0 1,3 1,12 3,14 7,14 9,12 9,8 7,6 1,6",
    "7": "1,0 9,0 5,14",
    "8": "3,0 7,0 9,2 9,6 7,8 3,8 1,6 1,2 3,0 | 3,8 7,8 9,10 9,12 7,14 3,14 1,12 1,10 3,8",
    "9": "1,11 3,14 7,14 9,11 9,2 7,0 3,0 1,2 1,6 3,8 9,8",
    ".": "5,13 5,13",
    ",": "5,11 5,13 4,14",
    ":": "5,4 5,4 | 5,11 5,11",
    ";": "5,4 5,4 | 5,11 5,13 4,14",
    "!": "5,0 5,10 | 5,12 5,12",
    "?": "2,3 3,0 7,0 9,2 9,5 7,7 5,7 | 5,11 5,11",
    "'": "5,0 4,3",
    "-": "1,7 9,7",
    "/": "9,0 1,14",
    "(": "7,0 4,3 4,11 7,14",
    ")": "3,0 6,3 6,11 3,14",
    "%": "9,0 1,14 | 2,2 4,2 4,4 2,4 | 6,10 8,10 8,12 6,12",
    "+": "5,3 5,11 | 1,7 9,7",
    "=": "1,5 9,5 | 1,9 9,9",
    "\u00b7": "5,7 5,7",
    '"': "3,0 3,3 | 7,0 7,3",
}

NARROW = set("I.,:;!'()/\"")
WIDE = set("MW%@")


def _adv(ch):
    if ch == " ":
        return 6
    if ch in NARROW:
        return 6
    if ch in WIDE:
        return 12
    return 11


def text_w(s, size):
    sc = size / 14.0
    return int(sum(_adv(ch) for ch in s) * sc)


def draw_text(cv, x, y, s, size, color, align="l"):
    """Draw caps text; (x, y) is the top-left (or top-center/right)."""
    s = s.upper()
    w = text_w(s, size)
    if align == "c":
        x -= w // 2
    elif align == "r":
        x -= w
    sc = size / 14.0
    lw = max(1, int(round(size * 0.16)))
    cx = float(x)
    for ch in s:
        g = GLYPHS.get(ch)
        if g:
            for stroke in g.split("|"):
                pts = []
                for pair in stroke.strip().split():
                    gx, gy = pair.split(",")
                    pts.append((cx + float(gx) * sc, y + float(gy) * sc))
                for i in range(len(pts) - 1):
                    cv.line(int(round(pts[i][0])), int(round(pts[i][1])),
                            int(round(pts[i + 1][0])), int(round(pts[i + 1][1])), lw, color)
        cx += _adv(ch) * sc
    return w


def wrap_text(s, size, max_w):
    words = s.upper().split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_w(t, size) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

# ---------------------------------------------------------------- illustrations
# Each draws one story's picture inside (x, y, w, h). Flat editorial style:
# big shapes, few colours, no fine detail -- it must read at 300 px across.

PAPER = (247, 244, 238)
INK = (17, 17, 17)
RED = (178, 34, 34)
MUTED = (90, 86, 80)
CARD = (255, 255, 255)
GOLD = (255, 200, 60)


def _figure(cv, cx, base, s, head, body):
    """Simple standing person: head disc, trapezoid body, two legs."""
    cv.disc(cx, base - int(s * 1.35), int(s * 0.22), head)
    cv.poly([(cx - int(s * 0.30), base), (cx - int(s * 0.22), base - int(s * 1.10)),
             (cx + int(s * 0.22), base - int(s * 1.10)), (cx + int(s * 0.30), base)], body)
    cv.line(cx - int(s * 0.10), base, cx - int(s * 0.12), base + int(s * 0.25), max(2, s // 8), INK)
    cv.line(cx + int(s * 0.10), base, cx + int(s * 0.12), base + int(s * 0.25), max(2, s // 8), INK)


def pic_spain(cv, x, y, w, h):
    X = lambda f: x + int(w * f)
    Y = lambda f: y + int(h * f)
    cv.rect(x, y, w, h, (233, 224, 203))
    cv.rect(x, Y(0.78), w, h - Y(0.78) + y, (198, 184, 158))
    # Spanish flag on a pole, top left
    cv.line(X(0.06), Y(0.12), X(0.06), Y(0.78), 3, (90, 80, 70))
    cv.rect(X(0.06), Y(0.12), int(w * 0.16), int(h * 0.07), (200, 40, 40))
    cv.rect(X(0.06), Y(0.19), int(w * 0.16), int(h * 0.07), (250, 210, 60))
    cv.rect(X(0.06), Y(0.26), int(w * 0.16), int(h * 0.07), (200, 40, 40))
    # queue of voters
    for i, (fx, hc, bc) in enumerate([(0.30, (210, 180, 150), (60, 70, 110)),
                                      (0.42, (190, 160, 130), (110, 110, 105)),
                                      (0.54, (220, 190, 160), (120, 90, 60))]):
        _figure(cv, X(fx), Y(0.80), int(h * 0.30), hc, bc)
    # ballot box with a ballot going in
    bx, by, bw, bh = X(0.68), Y(0.42), int(w * 0.24), int(h * 0.36)
    cv.rect(bx, by, bw, bh, (178, 34, 34))
    cv.rect(bx - 6, by - int(h * 0.06), bw + 12, int(h * 0.06), (140, 25, 25))
    cv.rect(bx + bw // 2 - 14, by - int(h * 0.06), 28, 3, (40, 30, 30))
    cv.poly([(bx + bw // 2 - 10, by - int(h * 0.26)), (bx + bw // 2 + 14, by - int(h * 0.26)),
             (bx + bw // 2 + 10, by - int(h * 0.05)), (bx + bw // 2 - 14, by - int(h * 0.05))],
            (255, 255, 255))
    draw_text(cv, bx + bw // 2, by + bh // 2 - 8, "VOTE", 16, (255, 255, 255), align="c")


def pic_hormuz(cv, x, y, w, h):
    X = lambda f: x + int(w * f)
    Y = lambda f: y + int(h * f)
    cv.rect(x, y, w, int(h * 0.42), (58, 62, 78))
    cv.rect(x, Y(0.42), w, int(h * 0.20), (210, 120, 60))
    cv.rect(x, Y(0.62), w, h - Y(0.62) + y, (18, 34, 58))
    # smoke
    for cx, cy, r in [(0.55, 0.16, 26), (0.62, 0.08, 32), (0.70, 0.14, 24), (0.48, 0.10, 20)]:
        cv.disc(X(cx), Y(cy), r, (52, 52, 58))
    # tanker
    hx, hy = X(0.08), Y(0.52)
    hw, hh = int(w * 0.84), int(h * 0.16)
    cv.poly([(hx, hy), (hx + hw, hy), (hx + hw - 14, hy + hh), (hx, hy + hh)], (12, 12, 14))
    cv.rect(hx + int(hw * 0.68), hy - int(h * 0.16), int(hw * 0.20), int(h * 0.16), (120, 40, 30))
    for i in range(5):
        cv.rect(hx + 12 + i * int(hw * 0.11), hy - int(h * 0.10), int(hw * 0.08), int(h * 0.10),
                (90, 110, 130) if i % 2 else (150, 90, 60))
    # flames
    for fx, fh in [(0.30, 0.30), (0.42, 0.42), (0.55, 0.34)]:
        cv.poly([(X(fx) - 16, Y(0.52)), (X(fx), Y(0.52 - fh)), (X(fx) + 16, Y(0.52))], (240, 140, 30))
        cv.poly([(X(fx) - 8, Y(0.52)), (X(fx), Y(0.52 - fh * 0.6)), (X(fx) + 8, Y(0.52))], (250, 210, 60))
    # patrol boat
    cv.poly([(X(0.06), Y(0.74)), (X(0.14), Y(0.74)), (X(0.12), Y(0.80)), (X(0.07), Y(0.80))], (200, 200, 200))
    cv.line(X(0.10), Y(0.74), X(0.10), Y(0.66), 2, (200, 200, 200))
    # waves
    for wy in (0.86, 0.93):
        for i in range(6):
            wx = X(0.04 + i * 0.16)
            cv.line(wx, Y(wy), wx + 18, Y(wy), 2, (120, 150, 190))


def pic_ukraine(cv, x, y, w, h):
    X = lambda f: x + int(w * f)
    Y = lambda f: y + int(h * f)
    cv.rect(x, y, w, h, (14, 22, 46))
    cv.disc(X(0.86), Y(0.16), 12, (235, 230, 200))
    # searchlight beams (narrow, pale)
    for bx, tx in [(0.22, 0.34), (0.68, 0.58)]:
        cv.poly([(X(bx), Y(0.95)), (X(bx) + 8, Y(0.95)), (X(tx), Y(0.06)), (X(tx) - 5, Y(0.06))],
                (175, 188, 216))
    # skyline
    base = Y(0.98)
    for i, (fx, fw, fh) in enumerate([(0.02, 0.12, 0.34), (0.16, 0.10, 0.48), (0.28, 0.14, 0.28),
                                      (0.44, 0.11, 0.42), (0.57, 0.13, 0.30), (0.72, 0.10, 0.46),
                                      (0.84, 0.14, 0.36)]):
        cv.rect(X(fx), base - int(h * fh), int(w * fw), int(h * fh), (8, 12, 26))
        for wy in range(3):
            for wx in range(2):
                cv.rect(X(fx) + 6 + wx * 16, base - int(h * fh) + 8 + wy * 16, 4, 5, (255, 200, 90))
    # drone dots (no trails, clear of the beams)
    for dx, dy in [(0.40, 0.20), (0.62, 0.12), (0.52, 0.32)]:
        cv.disc(X(dx), Y(dy), 3, (255, 255, 255))
    # distant fire glow
    cv.disc(X(0.50), base - 4, 16, (240, 120, 40))
    cv.disc(X(0.50), base - 4, 8, (250, 200, 80))


def pic_gaza(cv, x, y, w, h):
    X = lambda f: x + int(w * f)
    Y = lambda f: y + int(h * f)
    cv.rect(x, y, w, h, (216, 200, 168))
    cv.rect(x, Y(0.80), w, h - Y(0.80) + y, (170, 150, 120))
    # damaged buildings
    cv.poly([(X(0.02), Y(0.80)), (X(0.02), Y(0.42)), (X(0.10), Y(0.30)), (X(0.16), Y(0.44)),
             (X(0.20), Y(0.80))], (140, 128, 108))
    cv.poly([(X(0.80), Y(0.80)), (X(0.80), Y(0.50)), (X(0.88), Y(0.38)), (X(0.96), Y(0.52)),
             (X(0.98), Y(0.80))], (150, 136, 112))
    # clinic with red cross
    cx, cy, cw, ch = X(0.30), Y(0.34), int(w * 0.34), int(h * 0.46)
    cv.rect(cx, cy, cw, ch, (245, 242, 235))
    cv.rect(cx, cy, cw, int(h * 0.05), (178, 34, 34))
    cv.rect(cx + cw // 2 - 4, cy + int(h * 0.12), 8, 26, (178, 34, 34))
    cv.rect(cx + cw // 2 - 13, cy + int(h * 0.12) + 9, 26, 8, (178, 34, 34))
    cv.rect(cx + 10, cy + ch - 22, 22, 22, (90, 110, 130))
    # ambulance
    ax, ay = X(0.68), Y(0.60)
    cv.rect(ax, ay, int(w * 0.20), int(h * 0.18), (255, 255, 255))
    cv.rect(ax + int(w * 0.20), ay + int(h * 0.07), int(w * 0.08), int(h * 0.11), (235, 235, 235))
    cv.rect(ax + int(w * 0.07), ay + 8, 10, 10, (178, 34, 34))
    cv.rect(ax + int(w * 0.07) - 4, ay + 11, 18, 4, (178, 34, 34))
    cv.disc(ax + 22, ay + int(h * 0.18), 7, INK)
    cv.disc(ax + int(w * 0.24) - 8, ay + int(h * 0.18), 7, INK)
    # aid workers in blue vests
    _figure(cv, X(0.24), Y(0.82), int(h * 0.26), (200, 170, 140), (50, 110, 180))
    _figure(cv, X(0.60), Y(0.82), int(h * 0.26), (190, 160, 130), (50, 110, 180))


def pic_pakistan(cv, x, y, w, h):
    X = lambda f: x + int(w * f)
    Y = lambda f: y + int(h * f)
    cv.rect(x, y, w, int(h * 0.55), (238, 176, 96))
    cv.rect(x, Y(0.55), w, int(h * 0.20), (220, 140, 80))
    cv.rect(x, Y(0.75), w, h - Y(0.75) + y, (120, 116, 108))
    cv.disc(X(0.84), Y(0.20), 20, (255, 230, 150))
    # transport aircraft in side view: long fuselage, swept wing on top,
    # tail fin at the rear, small stabiliser below the tail
    ax, ay = X(0.08), Y(0.30)
    cv.ellipse(ax + 140, ay, 140, 10, (52, 52, 58))
    cv.poly([(ax + 268, ay - 8), (ax + 288, ay - 2), (ax + 288, ay + 4), (ax + 268, ay + 8)],
            (52, 52, 58))
    cv.poly([(ax + 110, ay - 6), (ax + 152, ay - 42), (ax + 166, ay - 42), (ax + 128, ay - 4)],
            (52, 52, 58))
    cv.poly([(ax + 6, ay - 6), (ax + 26, ay - 42), (ax + 38, ay - 42), (ax + 30, ay - 4)],
            (52, 52, 58))
    cv.poly([(ax + 14, ay + 6), (ax + 40, ay + 26), (ax + 52, ay + 26), (ax + 30, ay + 4)],
            (52, 52, 58))
    # troops with duffel bags
    for i, fx in enumerate([0.14, 0.26, 0.38, 0.50, 0.62]):
        _figure(cv, X(fx), Y(0.84), int(h * 0.26), (200, 170, 140), (70, 90, 60))
        cv.ellipse(X(fx) + 16, Y(0.86), 12, 7, (110, 85, 50))


def pic_uganda(cv, x, y, w, h):
    X = lambda f: x + int(w * f)
    Y = lambda f: y + int(h * f)
    cv.rect(x, y, w, h, (178, 224, 205))
    cv.rect(x, Y(0.80), w, h - Y(0.80) + y, (120, 180, 130))
    # sun with rays
    sx, sy = X(0.80), Y(0.24)
    for k in range(8):
        ang = k * 0.785
        cv.line(int(sx + 30 * _cos(ang)), int(sy + 30 * _sin(ang)),
                int(sx + 44 * _cos(ang)), int(sy + 44 * _sin(ang)), 4, (240, 180, 40))
    cv.disc(sx, sy, 26, (250, 205, 60))
    # vaccine vial and syringe
    vx, vy = X(0.28), Y(0.44)
    cv.rect(vx, vy, 34, 44, (255, 255, 255))
    cv.rect(vx, vy - 8, 34, 8, (60, 120, 180))
    cv.rect(vx + 8, vy + 12, 18, 20, (140, 200, 230))
    cv.line(vx + 46, vy + 24, vx + 104, vy - 14, 6, (240, 240, 240))
    cv.line(vx + 104, vy - 14, vx + 122, vy - 26, 2, (200, 200, 200))
    cv.rect(vx + 46, vy + 18, 28, 11, (60, 120, 180))
    # green cross of health
    cv.rect(X(0.62), Y(0.44), 12, 40, (40, 140, 80))
    cv.rect(X(0.62) - 14, Y(0.44) + 14, 40, 12, (40, 140, 80))
    # nurse figure
    _figure(cv, X(0.50), Y(0.84), int(h * 0.28), (90, 60, 40), (60, 120, 180))


def _cos(a):
    # cosine via Taylor-free lookup-free approximation is overkill; use math.
    import math
    return math.cos(a)


def _sin(a):
    import math
    return math.sin(a)

# ---------------------------------------------------------------- front page

PANELS = [
    (pic_spain, "SPAIN \u00b7 ELECTION",
     "SPAIN VOTES AS FAR RIGHT EYES POWER",
     "SNAP ELECTION: CONSERVATIVES LEAD THE POLLS, WITH VOX POISED TO ENTER "
     "NATIONAL GOVERNMENT FOR THE FIRST TIME IN 50 YEARS."),
    (pic_hormuz, "STRAIT OF HORMUZ",
     "TWO TANKERS HIT MINES AND BURN",
     "IRAN SAYS TWO OIL TANKERS STRUCK SEA MINES IN THE STRAIT; THE US "
     "DISMISSES THE CLAIMS AS ITS NAVAL BLOCKADE GRINDS ON."),
    (pic_ukraine, "UKRAINE",
     "ZELENSKYY OFFERS A FRONT-LINE CEASEFIRE",
     "KYIV SAYS IT IS READY TO FREEZE THE WAR ALONG THE CURRENT FRONT LINE; "
     "RUSSIA CLAIMS 1,246 DRONES WERE DOWNED OVERNIGHT."),
    (pic_gaza, "GAZA",
     "STRIKE KILLS TWO MSF WORKERS",
     "AN ISRAELI STRIKE KILLS TWO DOCTORS WITHOUT BORDERS STAFF OUTSIDE A "
     "GAZA CITY CLINIC, STRAINING THE OCTOBER CEASEFIRE."),
    (pic_pakistan, "SAUDI ARABIA",
     "PAKISTAN SENDS TROOPS TO RIYADH",
     "PAKISTAN DEPLOYS TROOPS TO SAUDI ARABIA AS HOUTHI ATTACKS CONTINUE AND "
     "THE SAUDI-LED COALITION ANSWERS WITH STRIKES."),
    (pic_uganda, "UGANDA \u00b7 SCIENCE",
     "AFRICA'S FIRST EBOLA MRNA VACCINE TRIAL",
     "UGANDA BEGINS THE CONTINENT'S FIRST TRIAL OF AN MRNA VACCINE AGAINST "
     "THE BUNDIBUGYO EBOLA STRAIN."),
]

TICKER_SEGS = ["DUTERTE ICC TRIAL OPENS",
               "EL NINO FLOODS KILL 34 IN ECUADOR",
               "TAIWAN POLLS: KMT HOLDS TAIPEI",
               "KAMCHATKA QUAKE 6.2",
               "MIKE LOVE DIES AT 85"]


def build():
    cv = Canvas(W, H, PAPER)
    # masthead
    cv.rect(0, 0, W, 80, INK)
    draw_text(cv, 18, 18, "THE WORLD IN ONE DAY", 40, (255, 255, 255))
    draw_text(cv, W - 18, 30, "SUNDAY \u00b7 29 NOVEMBER 2026", 18, GOLD, align="r")
    cv.rect(0, 80, W, 5, RED)
    # grid
    margin, gap = 16, 10
    pw = (W - 2 * margin - gap) // 2
    ph, top, img_h = 286, 92, 150
    for i, (draw_pic, kicker, head, body) in enumerate(PANELS):
        col, row = i % 2, i // 2
        x = margin + col * (pw + gap)
        y = top + row * (ph + gap)
        cv.rect(x, y, pw, ph, CARD)
        cv.rect(x, y, pw, ph, CARD)  # fill
        # hairline border
        cv.line(x, y, x + pw - 1, y, 1, (210, 205, 196))
        cv.line(x, y + ph - 1, x + pw - 1, y + ph - 1, 1, (210, 205, 196))
        cv.line(x, y, x, y + ph - 1, 1, (210, 205, 196))
        cv.line(x + pw - 1, y, x + pw - 1, y + ph - 1, 1, (210, 205, 196))
        draw_pic(cv, x + 1, y + 1, pw - 2, img_h)
        tx = x + 12
        ty = y + img_h + 10
        draw_text(cv, tx, ty, kicker, 15, RED)
        ty += 21
        for ln in wrap_text(head, 24, pw - 24):
            draw_text(cv, tx, ty, ln, 24, INK)
            ty += 27
        ty += 2
        for ln in wrap_text(body, 15, pw - 24):
            draw_text(cv, tx, ty, ln, 15, MUTED)
            ty += 19
    # ticker
    cv.rect(0, 976, W, 26, INK)
    segs = list(TICKER_SEGS)
    while segs:
        ticker = "ALSO TODAY:  " + "  \u00b7  ".join(segs)
        if text_w(ticker, 13) <= W - 36:
            break
        segs.pop()
    draw_text(cv, 18, 981, ticker, 13, (255, 255, 255))
    draw_text(cv, 18, 1006,
              "DRAWN FROM PUBLIC NEWS REPORTS, 29 NOVEMBER 2026", 11, MUTED)
    return cv


def main():
    cv = build()
    out_dir = "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    n = write_png(path, cv.pix, W, H)
    os.chmod(path, 0o644)
    print("wrote", path, n, "bytes")


if __name__ == "__main__":
    main()
