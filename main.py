#!/usr/bin/env python3
"""Cutest Cat Picture Showdown — "Purr-fect Brew".

Draws, entirely in code with PIL, one picture of a tiny ginger kitten
curled inside a big teacup, its steam curling into a little heart.
One clear idea (kitten + teacup + steam heart), soft warm palette,
big glossy eyes, paws draped over the rim.

Writes /output/entry.png (1024x1024, well under 1 MiB).
No network, no copied images, no external assets.
"""

import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2  # supersampling factor: draw at 2048, downscale to 1024
W = H = 1024 * S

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


def ellipse(draw, box, fill=None, outline=None, width=1):
    draw.ellipse(box, fill=fill, outline=outline, width=width)


def soft_shadow(img, box, blur=18):
    """Paint a soft blurred ellipse shadow onto img."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse(box, fill=(120, 70, 40, 70))
    layer = layer.filter(ImageFilter.GaussianBlur(blur * S // 2))
    img.alpha_composite(layer)


def steam_wisp(draw, x0, y0, amp, length, width, phase=0.0):
    """A rising wavy steam ribbon, drawn as a thick polyline."""
    pts = []
    steps = 60
    for i in range(steps + 1):
        t = i / steps
        y = y0 - t * length
        x = x0 + math.sin(t * math.pi * 2.2 + phase) * amp * (0.4 + t)
        pts.append((x, y))
    draw.line(pts, fill=STEAM + (150,), width=width, joint="curve")
    # fade the tip: a few short white dashes near the top
    for i in range(0, 12):
        t = 0.82 + i * 0.015
        y = y0 - t * length
        x = x0 + math.sin(t * math.pi * 2.2 + phase) * amp * (0.4 + t)
        draw.ellipse([x - width // 2, y - width // 2,
                      x + width // 2, y + width // 2],
                     fill=STEAM + (max(0, 150 - i * 14),))


def heart(draw, cx, cy, r, fill):
    """A small heart centred at (cx, cy), radius r."""
    pts = []
    for deg in range(0, 361, 3):
        t = math.radians(deg)
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * r / 16.0, cy - y * r / 16.0))
    draw.polygon(pts, fill=fill)


def draw_cat_picture():
    img = Image.new("RGBA", (W, H), CREAM_TOP + (255,))
    d = ImageDraw.Draw(img)

    # ---- background: warm vertical gradient + soft sun glow ----
    for y in range(H):
        d.line([(0, y), (W, y)], fill=lerp(CREAM_TOP, CREAM_BOT, y / H) + (255,))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.55, -H * 0.25, W * 1.25, H * 0.45], fill=(255, 236, 190, 110))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90 * S // 2)))

    # faint tiny hearts floating in the background
    d = ImageDraw.Draw(img)
    for (hx, hy, hr, al) in [(0.12, 0.16, 16, 60), (0.86, 0.22, 12, 55),
                             (0.08, 0.55, 11, 45), (0.92, 0.60, 15, 50),
                             (0.78, 0.10, 9, 45), (0.20, 0.38, 10, 40)]:
        heart(d, hx * W, hy * H, hr * S, (244, 168, 178, al))

    # ---- table ----
    table_y = int(H * 0.72)
    d.rectangle([0, table_y, W, H], fill=TABLE + (255,))
    d.rectangle([0, table_y, W, table_y + 6 * S], fill=TABLE_DARK + (255,))
    # wood grain hints
    for gy in (0.78, 0.86, 0.94):
        y = int(H * gy)
        d.line([(0, y), (W, y)], fill=(214, 168, 124, 90), width=3 * S)

    cx = W // 2

    # ---- saucer ----
    soft_shadow(img, [cx - 430 * S, int(H * 0.80), cx + 430 * S, int(H * 0.94)])
    d = ImageDraw.Draw(img)
    ellipse(d, [cx - 420 * S, int(H * 0.795), cx + 420 * S, int(H * 0.925)],
            fill=SAUCER + (255,), outline=SAUCER_EDGE + (255,), width=4 * S)
    ellipse(d, [cx - 300 * S, int(H * 0.815), cx + 300 * S, int(H * 0.905)],
            outline=SAUCER_EDGE + (255,), width=3 * S)

    # ---- teacup handle (behind cup body, right side) ----
    d.arc([cx + 210 * S, int(H * 0.44), cx + 420 * S, int(H * 0.68)],
          start=300, end=60, fill=CUP_DARK + (255,), width=44 * S)
    d.arc([cx + 210 * S, int(H * 0.44), cx + 420 * S, int(H * 0.68)],
          start=300, end=60, fill=CUP + (255,), width=32 * S)

    # ---- tail curling out from behind the cup on the left ----
    tail_pts = []
    for i in range(41):
        t = i / 40
        x = (cx - 300 * S) + 60 * S - t * 260 * S + math.sin(t * math.pi) * 30 * S
        y = int(H * 0.58) + t * 130 * S - math.sin(t * math.pi) * 46 * S
        tail_pts.append((x, y))
    d.line(tail_pts, fill=GINGER + (255,), width=44 * S, joint="curve")
    for t in (0.35, 0.6, 0.85):
        i = int(t * 40)
        x, y = tail_pts[i]
        d.ellipse([x - 24 * S, y - 24 * S, x + 24 * S, y + 24 * S],
                  fill=GINGER_DARK + (255,))
    x, y = tail_pts[-1]
    d.ellipse([x - 24 * S, y - 24 * S, x + 24 * S, y + 24 * S],
              fill=CREAM_FUR + (255,))

    # ---- cup body ----
    cup_top = int(H * 0.47)
    cup_bot = int(H * 0.83)
    cup_l = cx - 300 * S
    cup_r = cx + 300 * S
    d.rounded_rectangle([cup_l, cup_top, cup_r, cup_bot], radius=120 * S,
                        fill=CUP + (255,), outline=CUP_DARK + (255,), width=4 * S)
    # pink stripe + tiny hearts on the cup
    d.rectangle([cup_l, int(H * 0.60), cup_r, int(H * 0.655)], fill=CUP_STRIPE + (255,))
    for hx in (-0.16, 0.0, 0.16):
        heart(d, cx + hx * W, int(H * 0.715), 22 * S, (244, 168, 178, 255))
    # cup rim (ellipse) — tea surface inside
    ellipse(d, [cup_l - 6 * S, cup_top - 46 * S, cup_r + 6 * S, cup_top + 46 * S],
            fill=CUP + (255,), outline=CUP_DARK + (255,), width=4 * S)
    ellipse(d, [cup_l + 26 * S, cup_top - 30 * S, cup_r - 26 * S, cup_top + 30 * S],
            fill=(214, 150, 92, 255))  # milky tea

    # ---- steam rising behind the kitten into a little heart ----
    steam_wisp(d, cx - 150 * S, int(H * 0.30), 26 * S, 150 * S, 12 * S, phase=0.3)
    steam_wisp(d, cx + 140 * S, int(H * 0.30), 22 * S, 130 * S, 11 * S, phase=2.1)
    heart(d, cx + 10 * S, int(H * 0.115), 34 * S, (255, 255, 255, 235))
    heart(d, cx + 10 * S, int(H * 0.115), 24 * S, (255, 214, 222, 255))

    # ---- kitten: head rising out of the tea ----
    head_cx, head_cy = cx, int(H * 0.335)
    head_r = 185 * S

    # ears (behind head)
    for sign in (-1, 1):
        ex = head_cx + sign * 128 * S
        ey = head_cy - 138 * S
        d.polygon([(ex - 62 * S, ey + 78 * S), (ex + sign * 18 * S, ey - 78 * S),
                   (ex + 78 * S, ey + 52 * S)], fill=GINGER + (255,))
        d.polygon([(ex - 34 * S, ey + 52 * S), (ex + sign * 12 * S, ey - 38 * S),
                   (ex + 44 * S, ey + 38 * S)], fill=PINK_INNER + (255,))

    # head
    ellipse(d, [head_cx - head_r, head_cy - head_r * 0.92,
                head_cx + head_r, head_cy + head_r * 0.95], fill=GINGER + (255,))
    # forehead stripes
    for dx, tilt in ((-52, -14), (0, 0), (52, 14)):
        x = head_cx + dx * S
        d.polygon([(x - 13 * S, head_cy - 168 * S), (x + 13 * S, head_cy - 168 * S),
                   (x + 7 * S, head_cy - 118 * S), (x - 7 * S, head_cy - 118 * S)],
                  fill=GINGER_DARK + (255,))
    # cheek fluff (cream patches)
    ellipse(d, [head_cx - 168 * S, head_cy + 30 * S, head_cx - 60 * S, head_cy + 128 * S],
            fill=CREAM_FUR + (255,))
    ellipse(d, [head_cx + 60 * S, head_cy + 30 * S, head_cx + 168 * S, head_cy + 128 * S],
            fill=CREAM_FUR + (255,))

    # ---- eyes: big, round, glossy, looking up sweetly ----
    for sign in (-1, 1):
        ex = head_cx + sign * 74 * S
        ey = head_cy - 18 * S
        ellipse(d, [ex - 46 * S, ey - 52 * S, ex + 46 * S, ey + 52 * S],
                fill=(255, 255, 255, 255))
        ellipse(d, [ex - 34 * S, ey - 40 * S, ex + 34 * S, ey + 40 * S],
                fill=EYE + (255,))
        ellipse(d, [ex - 15 * S, ey - 26 * S, ex + 9 * S, ey - 2 * S],
                fill=(255, 255, 255, 255))  # sparkle
        ellipse(d, [ex + 14 * S, ey + 14 * S, ex + 26 * S, ey + 26 * S],
                fill=(255, 255, 255, 200))  # second sparkle
    # happy closed-eye lashes above? no — keep eyes open and bright

    # blush
    ellipse(d, [head_cx - 158 * S, head_cy + 62 * S, head_cx - 96 * S, head_cy + 96 * S],
            fill=BLUSH + (170,))
    ellipse(d, [head_cx + 96 * S, head_cy + 62 * S, head_cx + 158 * S, head_cy + 96 * S],
            fill=BLUSH + (170,))

    # nose + mouth
    nx, ny = head_cx, head_cy + 62 * S
    d.polygon([(nx - 22 * S, ny - 8 * S), (nx + 22 * S, ny - 8 * S),
               (nx, ny + 18 * S)], fill=PINK_NOSE + (255,))
    d.arc([nx - 34 * S, ny + 12 * S, nx, ny + 52 * S], start=0, end=180,
          fill=(150, 90, 70, 255), width=5 * S)
    d.arc([nx, ny + 12 * S, nx + 34 * S, ny + 52 * S], start=0, end=180,
          fill=(150, 90, 70, 255), width=5 * S)

    # whiskers
    for sign in (-1, 1):
        for k, (dy, droop) in enumerate(((6, -8), (22, 2), (38, 12))):
            y0 = head_cy + (dy + 18) * S
            d.line([(head_cx + sign * 120 * S, y0),
                    (head_cx + sign * 235 * S, y0 + droop * S)],
                   fill=(255, 255, 255, 220), width=4 * S)

    # ---- paws draped over the cup rim ----
    for sign in (-1, 1):
        px = head_cx + sign * 118 * S
        py = cup_top + 6 * S
        ellipse(d, [px - 52 * S, py - 26 * S, px + 52 * S, py + 46 * S],
                fill=GINGER_LIGHT + (255,), outline=GINGER_DARK + (255,), width=3 * S)
        # toe beans
        for tx in (-24, 0, 24):
            ellipse(d, [px + (tx - 9) * S, py + 18 * S, px + (tx + 9) * S, py + 36 * S],
                    fill=PINK_NOSE + (255,))

    # ---- caption pill at the bottom ----
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                                  44 * S)
    except OSError:
        font = ImageFont.load_default()
    text = "still brewing… purr-fectly"
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pill_x0 = cx - tw // 2 - 34 * S
    pill_x1 = cx + tw // 2 + 34 * S
    pill_y0 = int(H * 0.935)
    pill_y1 = pill_y0 + th + 30 * S
    d.rounded_rectangle([pill_x0, pill_y0, pill_x1, pill_y1], radius=30 * S,
                        fill=(255, 255, 255, 235), outline=(244, 168, 178, 255),
                        width=3 * S)
    d.text((cx - tw // 2 - bbox[0], pill_y0 + 15 * S - bbox[1]), text,
           font=font, fill=INK + (255,))

    return img.convert("RGB").resize((1024, 1024), Image.LANCZOS)


def main():
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    img = draw_cat_picture()
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out, format="PNG", optimize=True)
    size = os.path.getsize(out)
    print(f"wrote {out}: {img.size[0]}x{img.size[1]}, {size} bytes")
    assert img.size[0] <= 1024 and img.size[1] <= 1024, "image too large"
    assert size <= 1_048_576, "image over 1 MiB"


if __name__ == "__main__":
    main()
