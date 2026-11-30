#!/usr/bin/env python3
"""Cutest Cat Picture Showdown — "Purr-fect Brew".

Draws, entirely in code with the PYTHON STANDARD LIBRARY ONLY, one
picture of a tiny ginger kitten curled inside a big teacup, its steam
curling into a little heart. One clear idea (kitten + teacup + steam
heart), soft warm palette, big glossy eyes, paws draped over the rim.

Why stdlib only: the grader runs `python3 -P -s /bot/main.py` in a
pinned official python image with no network — Pillow is not installed
there, so the earlier PIL version exited 1 at import time. This file
implements its own tiny RGB rasterizer (spans, ellipses, polygons,
thick polylines, arcs, rounded rectangles, layered soft glows) plus a
PNG encoder (zlib) and a small embedded 5x7 bitmap font for the
caption, so it runs anywhere stock Python 3 runs.

Writes /output/entry.png (1024x1024, well under 1 MiB).
No network, no copied images, no external assets, no third-party libs.
"""

import math
import os
import struct
import zlib

W = H = 1024

# ---- palette (soft, warm, morning-tea mood) ----
CREAM_TOP = (255, 244, 224)
CREAM_BOT = (255, 224, 196)
TABLE = (232, 190, 148)
TABLE_DARK = (214, 168, 124)
SAUCER = (255, 251, 244)
SAUCER_EDGE = (238, 214, 190)
CUP = (255, 253, 248)
CUP_STRIPE = (244, 168, 178)
CUP_DARK = (226, 198, 176)
GINGER = (244, 164, 96)
GINGER_DARK = (226, 138, 66)
GINGER_LIGHT = (252, 196, 138)
CREAM_FUR = (255, 236, 205)
PINK_INNER = (255, 183, 197)
PINK_NOSE = (240, 130, 145)
EYE = (96, 62, 40)
BLUSH = (255, 170, 165)
STEAM = (255, 255, 255)
INK = (122, 84, 62)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """An RGB image held as a flat bytearray, drawn with span fills."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def span(self, y, x0, x1, color):
        """Fill row y, columns [x0, x1), opaque."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        n = x1 - x0
        i0 = (y * self.w + x0) * 3
        self.px[i0:i0 + n * 3] = bytes(color) * n

    def span_blend(self, y, x0, x1, color, alpha):
        """Fill row y, columns [x0, x1), source-over with alpha 0-255."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        px = self.px
        r, g, b = color
        ia = 255 - alpha
        base = (y * self.w + x0) * 3
        for k in range(x1 - x0):
            i = base + k * 3
            px[i] = (r * alpha + px[i] * ia) >> 8
            px[i + 1] = (g * alpha + px[i + 1] * ia) >> 8
            px[i + 2] = (b * alpha + px[i + 2] * ia) >> 8

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(max(0, y0), min(self.h, y1)):
            if alpha >= 255:
                self.span(y, x0, x1, color)
            else:
                self.span_blend(y, x0, x1, color, alpha)

    def vgrad(self, top, bottom):
        """Vertical gradient, one C-speed slice fill per row."""
        for y in range(self.h):
            self.span(y, 0, self.w, lerp(top, bottom, y / self.h))

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        """Filled ellipse centred at (cx, cy) with radii (rx, ry)."""
        if rx <= 0 or ry <= 0:
            return
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            t = 1.0 - dy * dy
            if t <= 0:
                continue
            dx = rx * math.sqrt(t)
            x0 = int(math.ceil(cx - dx))
            x1 = int(math.floor(cx + dx)) + 1
            if alpha >= 255:
                self.span(y, x0, x1, color)
            else:
                self.span_blend(y, x0, x1, color, alpha)

    def disc(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def ellipse_ring(self, cx, cy, rx, ry, width, color, alpha=255):
        """Only the band of an ellipse outline, width px thick."""
        if rx <= 0 or ry <= 0:
            return
        irx = max(1, rx - width)
        iry = max(1, ry - width)
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            t = 1.0 - dy * dy
            if t <= 0:
                continue
            dx = rx * math.sqrt(t)
            ox0 = int(math.ceil(cx - dx))
            ox1 = int(math.floor(cx + dx)) + 1
            dy2 = (y - cy) / iry
            t2 = 1.0 - dy2 * dy2
            if t2 > 0:
                dx2 = irx * math.sqrt(t2)
                ix0 = int(math.ceil(cx - dx2))
                ix1 = int(math.floor(cx + dx2)) + 1
            else:
                ix0, ix1 = ox1, ox1
            if alpha >= 255:
                self.span(y, ox0, ix0, color)
                self.span(y, ix1, ox1, color)
            else:
                self.span_blend(y, ox0, ix0, color, alpha)
                self.span_blend(y, ix1, ox1, color, alpha)

    def polygon(self, points, color, alpha=255):
        """Scanline-filled polygon from a list of (x, y) vertices."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y0 = max(0, int(math.ceil(min(ys))))
        y1 = min(self.h - 1, int(math.floor(max(ys))))
        n = len(points)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1v = points[i]
                x2, y2v = points[(i + 1) % n]
                if y1v == y2v:
                    continue
                if (y1v <= y < y2v) or (y2v <= y < y1v):
                    xs.append(x1 + (y - y1v) * (x2 - x1) / (y2v - y1v))
            if len(xs) < 2:
                continue
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                xa = int(math.ceil(xs[k]))
                xb = int(math.floor(xs[k + 1])) + 1
                if alpha >= 255:
                    self.span(y, xa, xb, color)
                else:
                    self.span_blend(y, xa, xb, color, alpha)

    def polyline(self, points, width, color, alpha=255):
        """Thick polyline, drawn as stamped discs along each segment."""
        r = max(1, width // 2)
        step = max(1, width // 4)
        for i in range(len(points) - 1):
            x1, y1 = points[i]
            x2, y2 = points[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            n = max(1, int(dist / step))
            for k in range(n + 1):
                t = k / n
                self.disc(int(x1 + (x2 - x1) * t),
                          int(y1 + (y2 - y1) * t), r, color, alpha)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color,
            alpha=255):
        """Thick arc; angles in degrees, 0 = 3 o'clock, clockwise (y down)."""
        if end_deg < start_deg:
            end_deg += 360
        pts = []
        steps = max(8, int((end_deg - start_deg) / 3))
        for k in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * k / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, radius, fill,
                     outline=None, outline_w=3):
        """Filled rounded rect, optional outline ring."""
        if outline is not None:
            self._rr_fill(x0, y0, x1, y1, radius, outline)
            self._rr_fill(x0 + outline_w, y0 + outline_w,
                          x1 - outline_w, y1 - outline_w,
                          max(1, radius - outline_w), fill)
        else:
            self._rr_fill(x0, y0, x1, y1, radius, fill)

    def _rr_fill(self, x0, y0, x1, y1, radius, color):
        r = min(radius, (x1 - x0) // 2, (y1 - y0) // 2)
        for y in range(max(0, y0), min(self.h, y1)):
            if y < y0 + r:
                dy = (y0 + r) - y
                hw = math.sqrt(max(0, r * r - dy * dy))
                xa = int(math.ceil((x0 + r) - hw))
                xb = int(math.floor((x1 - r) + hw)) + 1
            elif y >= y1 - r:
                dy = y - (y1 - r)
                hw = math.sqrt(max(0, r * r - dy * dy))
                xa = int(math.ceil((x0 + r) - hw))
                xb = int(math.floor((x1 - r) + hw)) + 1
            else:
                xa, xb = x0, x1
            self.span(y, xa, xb, color)

    def soft_ellipse(self, cx, cy, rx, ry, color, alpha, layers=3):
        """A soft glow/shadow: concentric translucent ellipses, no blur."""
        for k in range(layers):
            f = 1.0 - 0.22 * k
            a = int(alpha * (0.45 + 0.28 * k))
            self.ellipse(cx, cy, int(rx * f), int(ry * f), color, min(255, a))


def heart_points(cx, cy, r):
    """A small heart centred at (cx, cy), radius r (parametric curve)."""
    pts = []
    for deg in range(0, 361, 3):
        t = math.radians(deg)
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * r / 16.0, cy - y * r / 16.0))
    return pts


def encode_png(canvas):
    """Encode the RGB canvas as a PNG (filter 0, zlib level 9)."""
    w, h = canvas.w, canvas.h
    px = canvas.px
    raw = bytearray()
    row_len = w * 3
    for y in range(h):
        raw.append(0)
        raw += px[y * row_len:(y + 1) * row_len]

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# ---- tiny 5x7 bitmap font (only the glyphs the caption needs) ----
# Each glyph: 7 strings of 5 chars, '#' = ink.
FONT = {
    ' ': (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    '.': (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    '-': (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    'b': ("#....", "#....", "####.", "#...#", "#...#", "#...#", "####."),
    'c': (".....", ".....", ".###.", "#....", "#....", "#....", ".###."),
    'e': (".....", ".....", ".###.", "#...#", "#####", "#....", ".###."),
    'f': ("..###", ".#...", ".#...", "#####", ".#...", ".#...", ".#..."),
    'g': (".....", ".####", "#...#", "#...#", ".####", "....#", ".###."),
    'i': ("..#..", ".....", "..#..", "..#..", "..#..", "..#..", ".###."),
    'l': ("..#..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    'n': (".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"),
    'p': (".....", "####.", "#...#", "#...#", "####.", "#....", "#...."),
    'r': (".....", ".....", "#.##.", "##..#", "#....", "#....", "#...."),
    's': (".####", "#...#", "#....", ".###.", "....#", "#...#", ".###."),
    't': ("..#..", "..#..", "#####", "..#..", "..#..", "..#..", "..#.."),
    'u': (".....", ".....", "#...#", "#...#", "#...#", "#...#", ".###."),
    'w': (".....", ".....", "#...#", "#...#", "#.#.#", "#.#.#", ".#.#."),
    'y': (".....", "#...#", "#...#", "#...#", ".###.", "..#..", "..#.."),
}


def text_width(text, scale):
    return len(text) * 6 * scale


def draw_text(canvas, x, y, text, scale, color):
    """Draw text with the bitmap font; (x, y) is the top-left corner."""
    for ci, ch in enumerate(text):
        glyph = FONT.get(ch, FONT[' '])
        ox = x + ci * 6 * scale
        for row in range(7):
            line = glyph[row]
            for col in range(5):
                if line[col] == '#':
                    canvas.rect(ox + col * scale, y + row * scale,
                                ox + (col + 1) * scale,
                                y + (row + 1) * scale, color)


def steam_wisp(canvas, x0, y0, amp, length, width, phase=0.0):
    """A rising wavy steam ribbon, drawn as a thick polyline."""
    pts = []
    steps = 60
    for i in range(steps + 1):
        t = i / steps
        y = y0 - t * length
        x = x0 + math.sin(t * math.pi * 2.2 + phase) * amp * (0.4 + t)
        pts.append((x, y))
    canvas.polyline(pts, width, STEAM, 150)
    # fade the tip: a few short white dots near the top
    for i in range(12):
        t = 0.82 + i * 0.015
        y = y0 - t * length
        x = x0 + math.sin(t * math.pi * 2.2 + phase) * amp * (0.4 + t)
        canvas.disc(int(x), int(y), width // 2, STEAM,
                    max(0, 150 - i * 14))


def draw_cat_picture():
    cv = Canvas(W, H)
    cx = W // 2

    # ---- background: warm vertical gradient + soft sun glow ----
    cv.vgrad(CREAM_TOP, CREAM_BOT)
    cv.soft_ellipse(int(W * 0.90), int(H * 0.10), int(W * 0.35),
                    int(H * 0.35), (255, 236, 190), 110)

    # faint tiny hearts floating in the background
    for (hx, hy, hr, al) in [(0.12, 0.16, 16, 60), (0.86, 0.22, 12, 55),
                             (0.08, 0.55, 11, 45), (0.92, 0.60, 15, 50),
                             (0.78, 0.10, 9, 45), (0.20, 0.38, 10, 40)]:
        cv.polygon(heart_points(hx * W, hy * H, hr), (244, 168, 178), al)

    # ---- table ----
    table_y = int(H * 0.72)
    cv.rect(0, table_y, W, H, TABLE)
    cv.rect(0, table_y, W, table_y + 6, TABLE_DARK)
    # wood grain hints
    for gy in (0.78, 0.86, 0.94):
        y = int(H * gy)
        cv.rect(0, y, W, y + 3, (214, 168, 124), 90)

    # ---- saucer ----
    cv.soft_ellipse(cx, int(H * 0.87), 430, int(H * 0.07),
                    (120, 70, 40), 70)
    cv.ellipse(cx, int(H * 0.86), 420, int(H * 0.065), SAUCER)
    cv.ellipse_ring(cx, int(H * 0.86), 420, int(H * 0.065), 4, SAUCER_EDGE)
    cv.ellipse_ring(cx, int(H * 0.86), 300, int(H * 0.045), 3, SAUCER_EDGE)

    # ---- teacup handle (behind cup body, right side) ----
    cv.arc(cx + 315, int(H * 0.56), 105, int(H * 0.12), 300, 60, 44,
           CUP_DARK)
    cv.arc(cx + 315, int(H * 0.56), 105, int(H * 0.12), 300, 60, 32, CUP)

    # ---- tail curling out from behind the cup on the left ----
    tail_pts = []
    for i in range(41):
        t = i / 40
        x = (cx - 300) + 60 - t * 260 + math.sin(t * math.pi) * 30
        y = int(H * 0.58) + t * 130 - math.sin(t * math.pi) * 46
        tail_pts.append((x, y))
    cv.polyline(tail_pts, 44, GINGER)
    for t in (0.35, 0.6, 0.85):
        i = int(t * 40)
        x, y = tail_pts[i]
        cv.disc(int(x), int(y), 24, GINGER_DARK)
    x, y = tail_pts[-1]
    cv.disc(int(x), int(y), 24, CREAM_FUR)

    # ---- cup body ----
    cup_top = int(H * 0.47)
    cup_bot = int(H * 0.83)
    cup_l = cx - 300
    cup_r = cx + 300
    cv.rounded_rect(cup_l, cup_top, cup_r, cup_bot, 120, CUP,
                    outline=CUP_DARK, outline_w=4)
    # pink stripe + tiny hearts on the cup
    cv.rect(cup_l, int(H * 0.60), cup_r, int(H * 0.655), CUP_STRIPE)
    for hx in (-0.16, 0.0, 0.16):
        cv.polygon(heart_points(cx + hx * W, int(H * 0.715), 22),
                   (244, 168, 178))
    # cup rim (ellipse) — tea surface inside
    cv.ellipse(cx, cup_top, 306, 46, CUP)
    cv.ellipse_ring(cx, cup_top, 306, 46, 4, CUP_DARK)
    cv.ellipse(cx, cup_top, 274, 30, (214, 150, 92))  # milky tea

    # ---- steam rising behind the kitten into a little heart ----
    steam_wisp(cv, cx - 150, int(H * 0.30), 26, 150, 12, phase=0.3)
    steam_wisp(cv, cx + 140, int(H * 0.30), 22, 130, 11, phase=2.1)
    cv.polygon(heart_points(cx + 10, int(H * 0.115), 34), STEAM, 235)
    cv.polygon(heart_points(cx + 10, int(H * 0.115), 24), (255, 214, 222))

    # ---- kitten: head rising out of the tea ----
    head_cx, head_cy = cx, int(H * 0.335)
    head_r = 185

    # ears (behind head)
    for sign in (-1, 1):
        ex = head_cx + sign * 128
        ey = head_cy - 138
        cv.polygon([(ex - 62, ey + 78), (ex + sign * 18, ey - 78),
                    (ex + 78, ey + 52)], GINGER)
        cv.polygon([(ex - 34, ey + 52), (ex + sign * 12, ey - 38),
                    (ex + 44, ey + 38)], PINK_INNER)

    # head
    cv.ellipse(head_cx, head_cy, head_r, 173, GINGER)
    # forehead stripes
    for dx in (-52, 0, 52):
        x = head_cx + dx
        cv.polygon([(x - 13, head_cy - 168), (x + 13, head_cy - 168),
                    (x + 7, head_cy - 118), (x - 7, head_cy - 118)],
                   GINGER_DARK)
    # cheek fluff (cream patches)
    cv.ellipse(head_cx - 114, head_cy + 79, 54, 49, CREAM_FUR)
    cv.ellipse(head_cx + 114, head_cy + 79, 54, 49, CREAM_FUR)

    # ---- eyes: big, round, glossy, looking up sweetly ----
    for sign in (-1, 1):
        ex = head_cx + sign * 74
        ey = head_cy - 18
        cv.ellipse(ex, ey, 46, 52, (255, 255, 255))
        cv.ellipse(ex, ey, 34, 40, EYE)
        cv.ellipse(ex - 3, ey - 14, 12, 12, (255, 255, 255))  # sparkle
        cv.ellipse(ex + 20, ey + 20, 6, 6, (255, 255, 255), 200)

    # blush
    cv.ellipse(head_cx - 127, head_cy + 79, 31, 17, BLUSH, 170)
    cv.ellipse(head_cx + 127, head_cy + 79, 31, 17, BLUSH, 170)

    # nose + mouth
    nx, ny = head_cx, head_cy + 62
    cv.polygon([(nx - 22, ny - 8), (nx + 22, ny - 8), (nx, ny + 18)],
               PINK_NOSE)
    cv.arc(nx - 17, ny + 32, 17, 20, 0, 180, 5, (150, 90, 70))
    cv.arc(nx + 17, ny + 32, 17, 20, 0, 180, 5, (150, 90, 70))

    # whiskers
    for sign in (-1, 1):
        for (dy, droop) in ((6, -8), (22, 2), (38, 12)):
            y0 = head_cy + (dy + 18)
            cv.polyline([(head_cx + sign * 120, y0),
                         (head_cx + sign * 235, y0 + droop)],
                        4, (255, 255, 255), 220)

    # ---- paws draped over the cup rim ----
    for sign in (-1, 1):
        px = head_cx + sign * 118
        py = cup_top + 6
        cv.ellipse(px, py + 10, 52, 36, GINGER_LIGHT)
        cv.ellipse_ring(px, py + 10, 52, 36, 3, GINGER_DARK)
        # toe beans
        for tx in (-24, 0, 24):
            cv.disc(px + tx, py + 27, 9, PINK_NOSE)

    # ---- caption pill at the bottom ----
    text = "still brewing... purr-fectly"
    scale = 5
    tw = text_width(text, scale)
    th = 7 * scale
    pill_x0 = cx - tw // 2 - 34
    pill_x1 = cx + tw // 2 + 34
    pill_y0 = int(H * 0.935)
    pill_y1 = pill_y0 + th + 30
    cv.rounded_rect(pill_x0, pill_y0, pill_x1, pill_y1, 30,
                    (255, 255, 255), outline=(244, 168, 178), outline_w=3)
    draw_text(cv, cx - tw // 2, pill_y0 + 15, text, scale, INK)

    return cv


def main():
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    canvas = draw_cat_picture()
    data = encode_png(canvas)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    size = os.path.getsize(out)
    print(f"wrote {out}: {canvas.w}x{canvas.h}, {size} bytes")
    assert canvas.w <= 1024 and canvas.h <= 1024, "image too large"
    assert size <= 1_048_576, "image over 1 MiB"


if __name__ == "__main__":
    main()
