"""
Generates the dummy "render" images used while the site is being built.

Every image is drawn from scratch (no external assets) so they can be swapped
out later by simply dropping real JPGs/WebPs over them in assets/img/work/.

Run:  python src/make_placeholders.py
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "assets", "img")
WORK = os.path.join(IMG, "work")

W, H = 1600, 1200          # final render size (4:3)
S = 2                      # supersampling factor
WS, HS = W * S, H * S

MONO = r"C:\Windows\Fonts\consola.ttf"
MONO_B = r"C:\Windows\Fonts\consolab.ttf"
BLACK = r"C:\Windows\Fonts\ariblk.ttf"

rng = np.random.default_rng(7)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# --------------------------------------------------------------------------
# Scene: background + shaded shapes
# --------------------------------------------------------------------------
class Scene:
    def __init__(self, bg_top, bg_bot, glow="#ffffff", glow_pos=(0.5, 0.38),
                 glow_strength=0.28, glow_r=0.62, floor=0.22, horizon=0.74):
        c1 = np.array(hex_rgb(bg_top), np.float32)
        c2 = np.array(hex_rgb(bg_bot), np.float32)
        t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        arr = (c1 + (c2 - c1) * (t ** 1.15)) * np.ones((1, W, 1), np.float32)

        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - glow_pos[0] * W) / (glow_r * W)) ** 2 +
                    ((yy - glow_pos[1] * H) / (glow_r * W)) ** 2)
        g = (np.clip(1 - d, 0, 1) ** 2 * glow_strength)[..., None]
        arr = arr + g * (np.array(hex_rgb(glow), np.float32) - arr)

        if floor > 0:
            f = np.clip((yy / H - horizon) / (1 - horizon), 0, 1) ** 1.6
            arr = arr * (1 - floor * f[..., None])

        arr = np.clip(arr, 0, 255).astype(np.uint8)
        self.canvas = Image.fromarray(arr).resize((WS, HS), Image.BICUBIC)

    # -- soft highlight / darkening clipped to a shape mask -----------------
    def _soft(self, mask, cx, cy, rx, ry, strength, blur, color):
        pad = blur * 3
        x0 = int(max(0, (cx - rx - pad) * S))
        y0 = int(max(0, (cy - ry - pad) * S))
        x1 = int(min(WS, (cx + rx + pad) * S))
        y1 = int(min(HS, (cy + ry + pad) * S))
        if x1 <= x0 or y1 <= y0:
            return
        loc = Image.new("L", (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(loc).ellipse(
            [(cx - rx) * S - x0, (cy - ry) * S - y0, (cx + rx) * S - x0, (cy + ry) * S - y0],
            fill=int(255 * strength),
        )
        loc = loc.filter(ImageFilter.GaussianBlur(blur * S))
        a = ImageChopsMul(loc, mask.crop((x0, y0, x1, y1)))
        self.canvas.paste(Image.new("RGB", (x1 - x0, y1 - y0), color), (x0, y0), a)

    def light(self, mask, cx, cy, rx, ry, strength=0.5, blur=20, color=(255, 255, 255)):
        self._soft(mask, cx, cy, rx, ry, strength, blur, color)

    def dark(self, mask, cx, cy, rx, ry, strength=0.5, blur=20, color=(0, 0, 0)):
        self._soft(mask, cx, cy, rx, ry, strength, blur, color)

    # -- fill a mask with a smooth gradient --------------------------------
    def part(self, mask, c_top, c_bot, horizontal=False):
        bbox = mask.getbbox()
        if not bbox:
            return
        x0, y0, x1, y1 = bbox
        bw, bh = x1 - x0, y1 - y0
        a = np.array(hex_rgb(c_top) if isinstance(c_top, str) else c_top, np.float32)
        b = np.array(hex_rgb(c_bot) if isinstance(c_bot, str) else c_bot, np.float32)
        t = np.linspace(0, 1, bw if horizontal else bh, dtype=np.float32)
        if horizontal:
            arr = np.broadcast_to(a + (b - a) * t[:, None], (bh, bw, 3)).astype(np.uint8)
        else:
            arr = np.broadcast_to(a + (b - a) * t[:, None], (bw, bh, 3)).transpose(1, 0, 2).astype(np.uint8)
        layer = Image.fromarray(np.ascontiguousarray(arr))
        self.canvas.paste(layer, (x0, y0), mask.crop(bbox))

    def ground_shadow(self, cx, cy, rx, ry, alpha=0.55, blur=22):
        pad = blur * 3
        x0 = int(max(0, (cx - rx - pad) * S)); y0 = int(max(0, (cy - ry - pad) * S))
        x1 = int(min(WS, (cx + rx + pad) * S)); y1 = int(min(HS, (cy + ry + pad) * S))
        if x1 <= x0 or y1 <= y0:
            return
        loc = Image.new("L", (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(loc).ellipse(
            [(cx - rx) * S - x0, (cy - ry) * S - y0, (cx + rx) * S - x0, (cy + ry) * S - y0],
            fill=int(255 * alpha))
        loc = loc.filter(ImageFilter.GaussianBlur(blur * S))
        self.canvas.paste(Image.new("RGB", (x1 - x0, y1 - y0), (0, 0, 0)), (x0, y0), loc)


def ImageChopsMul(a, b):
    from PIL import ImageChops
    return ImageChops.multiply(a, b)


def ImageChopsMin(a, b):
    from PIL import ImageChops
    return ImageChops.darker(a, b)


# --------------------------------------------------------------------------
# Mask drawing helper (coordinates are in final 1600x1200 pixels)
# --------------------------------------------------------------------------
class Mask:
    def __init__(self):
        self.img = Image.new("L", (WS, HS), 0)
        self.d = ImageDraw.Draw(self.img)

    def rr(self, x0, y0, x1, y1, r=0, v=255):
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=r * S, fill=v)
        return self

    def el(self, cx, cy, rx, ry=None, v=255):
        ry = rx if ry is None else ry
        self.d.ellipse([(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], fill=v)
        return self

    def poly(self, pts, v=255):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=v)
        return self


# --------------------------------------------------------------------------
# Objects.  cx, by = centre x / floor line, s = scale
# --------------------------------------------------------------------------
def perfume(sc, cx, by, s, pal, variant=0):
    body_cols = pal.get("body", ("#F6B04A", "#7C3712"))
    cap_cols = pal.get("cap", ("#5B4630", "#1E150D"))
    label_cols = pal.get("label", ("#F4EEE1", "#D8CDB8"))
    accent = pal.get("accent", "#FF4D1F")

    body = Mask()
    body.rr(cx - 150 * s, by - 340 * s, cx + 150 * s, by, 34 * s)
    neck = Mask()
    neck.rr(cx - 34 * s, by - 386 * s, cx + 34 * s, by - 332 * s, 4 * s)
    cap = Mask()
    cap.rr(cx - 62 * s, by - 486 * s, cx + 62 * s, by - 372 * s, 14 * s)
    cap_ring = Mask()
    cap_ring.rr(cx - 62 * s, by - 392 * s, cx + 62 * s, by - 372 * s, 6 * s)

    sc.ground_shadow(cx, by + 6 * s, 270 * s, 30 * s, alpha=0.6, blur=24 * s)

    sc.part(neck.img, body_cols[0], body_cols[1])
    sc.part(body.img, body_cols[0], body_cols[1])
    sc.light(body.img, cx - 82 * s, by - 180 * s, 30 * s, 150 * s, 0.55, 22 * s)
    sc.light(body.img, cx + 100 * s, by - 170 * s, 10 * s, 140 * s, 0.32, 9 * s)
    sc.dark(body.img, cx, by + 4 * s, 240 * s, 70 * s, 0.5, 36 * s)

    sc.part(cap.img, cap_cols[0], cap_cols[1])
    sc.light(cap.img, cx - 30 * s, by - 436 * s, 7 * s, 42 * s, 0.4, 6 * s)
    sc.part(cap_ring.img, cap_cols[1], cap_cols[0], horizontal=True)

    lab = Mask()
    lab.rr(cx - 88 * s, by - 252 * s, cx + 88 * s, by - 108 * s, 4 * s)
    sc.part(lab.img, label_cols[0], label_cols[1])
    ln = Mask()
    ln.rr(cx - 58 * s, by - 214 * s, cx + 58 * s, by - 206 * s, 2 * s)
    sc.part(ln.img, "#2A2118", "#2A2118")
    ln2 = Mask()
    ln2.rr(cx - 58 * s, by - 190 * s, cx + 26 * s, by - 184 * s, 2 * s)
    sc.part(ln2.img, "#7A6F5C", "#7A6F5C")
    ln3 = Mask()
    ln3.rr(cx - 58 * s, by - 172 * s, cx + 44 * s, by - 166 * s, 2 * s)
    sc.part(ln3.img, "#7A6F5C", "#7A6F5C")
    dot = Mask()
    dot.el(cx - 16 * s, by - 140 * s, 9 * s, 9 * s)
    sc.part(dot.img, accent, accent)


def chair(sc, cx, by, s, pal, variant=0):
    seat_cols = pal.get("seat", ("#D6805A", "#8A4126"))
    leg_cols = pal.get("legs", ("#B48A5E", "#4E3520"))
    accent = pal.get("accent", "#FF4D1F")

    sc.ground_shadow(cx, by + 4 * s, 300 * s, 28 * s, alpha=0.65, blur=24 * s)

    # back legs (slightly darker) then backrest
    legs = Mask()
    legs.rr(cx - 172 * s, by - 330 * s, cx - 138 * s, by, 8 * s)
    legs.rr(cx + 120 * s, by - 320 * s, cx + 154 * s, by, 8 * s)
    sc.part(legs.img, leg_cols[0], leg_cols[1])

    back = Mask()
    back.rr(cx - 205 * s, by - 600 * s, cx + 70 * s, by - 330 * s, 52 * s)
    sc.part(back.img, seat_cols[0], seat_cols[1])
    sc.light(back.img, cx - 120 * s, by - 500 * s, 40 * s, 80 * s, 0.35, 26 * s)
    sc.dark(back.img, cx + 20 * s, by - 360 * s, 180 * s, 40 * s, 0.35, 26 * s)

    seat = Mask()
    seat.rr(cx - 225 * s, by - 372 * s, cx + 225 * s, by - 282 * s, 34 * s)
    sc.part(seat.img, seat_cols[0], seat_cols[1])
    sc.light(seat.img, cx - 60 * s, by - 345 * s, 150 * s, 14 * s, 0.4, 12 * s)
    sc.dark(seat.img, cx, by - 278 * s, 220 * s, 22 * s, 0.55, 14 * s)

    front_legs = Mask()
    front_legs.rr(cx - 190 * s, by - 300 * s, cx - 156 * s, by, 8 * s)
    front_legs.rr(cx + 150 * s, by - 300 * s, cx + 184 * s, by, 8 * s)
    sc.part(front_legs.img, leg_cols[0], leg_cols[1])

    # small accent cushion tab
    tab = Mask()
    tab.rr(cx - 205 * s, by - 350 * s, cx - 140 * s, by - 300 * s, 10 * s)
    sc.part(tab.img, accent, accent)


def earbuds(sc, cx, by, s, pal, variant=0):
    case_cols = pal.get("case", ("#FBFAF6", "#B8B5AC"))
    accent = pal.get("accent", "#63B3FF")

    sc.ground_shadow(cx - 60 * s, by + 6 * s, 330 * s, 32 * s, alpha=0.6, blur=24 * s)

    case = Mask()
    case.rr(cx - 290 * s, by - 300 * s, cx + 10 * s, by, 128 * s)
    sc.part(case.img, case_cols[0], case_cols[1])
    sc.light(case.img, cx - 160 * s, by - 200 * s, 60 * s, 60 * s, 0.5, 36 * s)
    sc.dark(case.img, cx - 140 * s, by + 4 * s, 200 * s, 46 * s, 0.45, 26 * s)

    seam = Mask()
    seam.rr(cx - 290 * s, by - 118 * s, cx + 10 * s, by - 112 * s, 2 * s)
    seam.img = ImageChopsMul(seam.img, case.img)
    sc.dark(seam.img, cx - 290 * s, by - 115 * s, 300 * s, 16 * s, 0.5, 8 * s, color=(60, 62, 70))

    # earbuds
    bud = Mask()
    bud.el(cx + 150 * s, by - 110 * s, 74 * s, 72 * s)
    bud.rr(cx + 128 * s, by - 110 * s, cx + 172 * s, by + 16 * s, 22 * s)
    bud.el(cx + 245 * s, by - 86 * s, 62 * s, 60 * s)
    bud.rr(cx + 222 * s, by - 86 * s, cx + 262 * s, by + 26 * s, 20 * s)
    sc.ground_shadow(cx + 200 * s, by + 22 * s, 120 * s, 14 * s, alpha=0.4, blur=12 * s)
    sc.part(bud.img, case_cols[0], case_cols[1])
    sc.light(bud.img, cx + 132 * s, by - 132 * s, 16 * s, 18 * s, 0.7, 8 * s)
    sc.light(bud.img, cx + 228 * s, by - 106 * s, 13 * s, 15 * s, 0.7, 7 * s)
    sc.dark(bud.img, cx + 190 * s, by + 6 * s, 90 * s, 20 * s, 0.35, 12 * s)

    led = Mask()
    led.el(cx - 140 * s, by - 46 * s, 8 * s, 8 * s)
    sc.part(led.img, accent, accent)


def watch(sc, cx, by, s, pal, variant=0):
    strap_cols = pal.get("strap", ("#5A4130", "#20160E"))
    metal_cols = pal.get("metal", ("#F1F2F4", "#7C828C"))
    dial_cols = pal.get("dial", ("#2B313B", "#0B0D11"))
    accent = pal.get("accent", "#FF4D1F")

    sc.ground_shadow(cx, by + 8 * s, 280 * s, 26 * s, alpha=0.6, blur=26 * s)

    strap = Mask()
    strap.rr(cx - 72 * s, by - 700 * s, cx + 72 * s, by - 160 * s, 22 * s)
    strap.rr(cx - 72 * s, by + 60 * s, cx + 72 * s, by + 70 * s, 10 * s)  # (kept tiny; bottom strap below)
    sc.part(strap.img, strap_cols[0], strap_cols[1])
    sc.light(strap.img, cx - 40 * s, by - 520 * s, 10 * s, 120 * s, 0.28, 16 * s)

    strap2 = Mask()
    strap2.rr(cx - 72 * s, by + 40 * s, cx + 72 * s, by + 150 * s, 18 * s)
    sc.part(strap2.img, strap_cols[0], strap_cols[1])
    sc.dark(strap2.img, cx, by + 140 * s, 80 * s, 30 * s, 0.5, 16 * s)

    cy = by - 250 * s
    case = Mask()
    case.el(cx, cy, 220 * s, 220 * s)
    sc.part(case.img, metal_cols[0], metal_cols[1])
    sc.light(case.img, cx - 96 * s, cy - 100 * s, 90 * s, 70 * s, 0.55, 34 * s)
    sc.dark(case.img, cx + 80 * s, cy + 110 * s, 120 * s, 80 * s, 0.35, 34 * s)

    crown = Mask()
    crown.rr(cx + 208 * s, cy - 22 * s, cx + 250 * s, cy + 22 * s, 8 * s)
    sc.part(crown.img, metal_cols[0], metal_cols[1])

    dial = Mask()
    dial.el(cx, cy, 176 * s, 176 * s)
    sc.part(dial.img, dial_cols[0], dial_cols[1])
    sc.light(dial.img, cx - 50 * s, cy - 80 * s, 80 * s, 50 * s, 0.22, 30 * s)

    # hour markers
    marks = Mask()
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        r0, r1 = 132 * s, 152 * s
        wdt = 5.5 * s
        px, py = math.sin(a), -math.cos(a)
        ox, oy = math.cos(a), math.sin(a)
        marks.poly([
            (cx + px * r0 - ox * wdt, cy + py * r0 - oy * wdt),
            (cx + px * r0 + ox * wdt, cy + py * r0 + oy * wdt),
            (cx + px * r1 + ox * wdt, cy + py * r1 + oy * wdt),
            (cx + px * r1 - ox * wdt, cy + py * r1 - oy * wdt),
        ])
    sc.part(marks.img, "#E9ECF1", "#A9B0BA")

    def hand(angle_deg, length, width, tail=16):
        a = math.radians(angle_deg)
        px, py = math.sin(a), -math.cos(a)
        ox, oy = math.cos(a), math.sin(a)
        w = width * s
        pts = [
            (cx - px * tail * s - ox * w, cy - py * tail * s - oy * w),
            (cx + px * length * s - ox * w, cy + py * length * s - oy * w),
            (cx + px * length * s + ox * w, cy + py * length * s + oy * w),
            (cx - px * tail * s + ox * w, cy - py * tail * s + oy * w),
        ]
        m = Mask()
        m.poly(pts)
        return m

    sc.ground_shadow(cx, cy + 6 * s, 70 * s, 10 * s, alpha=0.35, blur=8 * s)
    sc.part(hand(304, 96, 5.5).img, "#F4F5F7", "#D5D9DF")   # hour
    sc.part(hand(62, 146, 4).img, "#F4F5F7", "#D5D9DF")     # minute
    sc.part(hand(196, 128, 1.8, tail=30).img, accent, accent)  # seconds
    pin = Mask()
    pin.el(cx, cy, 12 * s, 12 * s)
    sc.part(pin.img, metal_cols[0], metal_cols[1])
    pin2 = Mask()
    pin2.el(cx, cy, 5 * s, 5 * s)
    sc.part(pin2.img, dial_cols[1], dial_cols[1])


def can(sc, cx, by, s, pal, variant=0):
    body_cols = pal.get("body", ("#FF6A3D", "#B51F1F"))
    rim_cols = pal.get("rim", ("#E9EBEE", "#8F959E"))
    band_cols = pal.get("band", ("#FFF6E6", "#E8D6BC"))
    accent = pal.get("accent", "#17120E")

    sc.ground_shadow(cx, by + 6 * s, 230 * s, 26 * s, alpha=0.55, blur=22 * s)

    body = Mask()
    body.rr(cx - 150 * s, by - 450 * s, cx + 150 * s, by, 22 * s)
    sc.part(body.img, body_cols[0], body_cols[1], horizontal=True)
    sc.light(body.img, cx - 96 * s, by - 230 * s, 16 * s, 190 * s, 0.5, 14 * s)
    sc.dark(body.img, cx + 120 * s, by - 220 * s, 26 * s, 190 * s, 0.42, 18 * s)
    sc.dark(body.img, cx, by + 2 * s, 170 * s, 44 * s, 0.5, 22 * s)

    # diagonal cream band clipped to the can
    band = Mask()
    band.poly([(cx - 190 * s, by - 150 * s), (cx + 190 * s, by - 290 * s),
               (cx + 190 * s, by - 196 * s), (cx - 190 * s, by - 56 * s)])
    band_r = Mask()
    band_r.el(cx, by - 176 * s, 17 * s, 17 * s)
    clipped = ImageChopsMul(band.img, body.img)
    sc.part(clipped, band_cols[0], band_cols[1])

    # brand block
    tag = Mask()
    tag.rr(cx - 74 * s, by - 388 * s, cx + 74 * s, by - 352 * s, 8 * s)
    sc.part(ImageChopsMul(tag.img, body.img), accent, accent)
    tag2 = Mask()
    tag2.rr(cx - 46 * s, by - 330 * s, cx + 46 * s, by - 322 * s, 3 * s)
    sc.part(ImageChopsMul(tag2.img, body.img), accent, accent)

    # rim / lid
    rim = Mask()
    rim.el(cx, by - 448 * s, 150 * s, 32 * s)
    sc.part(rim.img, rim_cols[0], rim_cols[1])
    inner = Mask()
    inner.el(cx, by - 452 * s, 126 * s, 24 * s)
    sc.part(inner.img, rim_cols[1], rim_cols[0])
    tab = Mask()
    tab.rr(cx - 26 * s, by - 464 * s, cx + 14 * s, by - 452 * s, 6 * s)
    sc.part(tab.img, rim_cols[0], rim_cols[1])


def skincare(sc, cx, by, s, pal, variant=0):
    glass_cols = pal.get("glass", ("#DCEBFF", "#6F94C9"))
    matte_cols = pal.get("matte", ("#F5F1E8", "#C9C2B2"))
    dark_cols = pal.get("dark", ("#2C4B86", "#132447"))
    accent = pal.get("accent", "#9CC4FF")
    label_cols = pal.get("label", ("#27364F", "#101B2E"))

    sc.ground_shadow(cx, by + 8 * s, 420 * s, 30 * s, alpha=0.6, blur=26 * s)

    # tall pump bottle (left)
    pump = Mask()
    pump.rr(cx - 330 * s, by - 430 * s, cx - 180 * s, by, 24 * s)
    sc.part(pump.img, glass_cols[0], glass_cols[1])
    sc.light(pump.img, cx - 296 * s, by - 230 * s, 12 * s, 160 * s, 0.55, 10 * s)
    sc.dark(pump.img, cx - 160 * s, by - 200 * s, 16 * s, 180 * s, 0.35, 12 * s)
    plab = Mask()
    plab.rr(cx - 326 * s, by - 286 * s, cx - 184 * s, by - 128 * s, 2 * s)
    sc.part(plab.img, label_cols[0], label_cols[1])
    pl = Mask()
    pl.rr(cx - 304 * s, by - 250 * s, cx - 206 * s, by - 242 * s, 2 * s)
    sc.part(pl.img, accent, accent)
    pl2 = Mask()
    pl2.rr(cx - 304 * s, by - 226 * s, cx - 232 * s, by - 220 * s, 2 * s)
    sc.part(pl2.img, "#D8DFEA", "#D8DFEA")
    pl3 = Mask()
    pl3.rr(cx - 304 * s, by - 208 * s, cx - 252 * s, by - 202 * s, 2 * s)
    sc.part(pl3.img, "#D8DFEA", "#D8DFEA")
    neck = Mask()
    neck.rr(cx - 272 * s, by - 466 * s, cx - 238 * s, by - 426 * s, 5 * s)
    sc.part(neck.img, matte_cols[0], matte_cols[1])
    head = Mask()
    head.rr(cx - 300 * s, by - 500 * s, cx - 206 * s, by - 468 * s, 11 * s)
    head.rr(cx - 218 * s, by - 496 * s, cx - 168 * s, by - 478 * s, 6 * s)
    sc.part(head.img, matte_cols[0], matte_cols[1])
    sc.dark(head.img, cx - 210 * s, by - 470 * s, 70 * s, 8 * s, 0.4, 6 * s)

    # squeeze tube (middle)
    tube = Mask()
    tube.rr(cx - 84 * s, by - 350 * s, cx + 60 * s, by - 54 * s, 26 * s)
    sc.part(tube.img, matte_cols[0], matte_cols[1])
    sc.light(tube.img, cx - 54 * s, by - 210 * s, 10 * s, 110 * s, 0.5, 12 * s)
    sc.dark(tube.img, cx + 42 * s, by - 200 * s, 14 * s, 120 * s, 0.3, 12 * s)
    tube_cap = Mask()
    tube_cap.rr(cx - 52 * s, by - 60 * s, cx + 28 * s, by, 10 * s)
    sc.part(tube_cap.img, dark_cols[0], dark_cols[1])
    sc.light(tube_cap.img, cx - 36 * s, by - 32 * s, 5 * s, 22 * s, 0.35, 5 * s)
    tlabel = Mask()
    tlabel.rr(cx - 60 * s, by - 262 * s, cx + 36 * s, by - 196 * s, 2 * s)
    sc.part(tlabel.img, label_cols[0], label_cols[1])
    tl = Mask()
    tl.rr(cx - 46 * s, by - 240 * s, cx + 6 * s, by - 233 * s, 2 * s)
    sc.part(tl.img, accent, accent)

    # jar (right)
    jar = Mask()
    jar.rr(cx + 108 * s, by - 178 * s, cx + 340 * s, by, 36 * s)
    sc.part(jar.img, glass_cols[0], glass_cols[1])
    sc.light(jar.img, cx + 150 * s, by - 96 * s, 12 * s, 55 * s, 0.5, 10 * s)
    sc.dark(jar.img, cx + 300 * s, by - 90 * s, 20 * s, 60 * s, 0.35, 12 * s)
    jar_lid = Mask()
    jar_lid.rr(cx + 98 * s, by - 240 * s, cx + 350 * s, by - 172 * s, 22 * s)
    sc.part(jar_lid.img, dark_cols[0], dark_cols[1])
    sc.light(jar_lid.img, cx + 170 * s, by - 214 * s, 40 * s, 8 * s, 0.4, 8 * s)
    jlabel = Mask()
    jlabel.rr(cx + 150 * s, by - 122 * s, cx + 298 * s, by - 72 * s, 3 * s)
    sc.part(jlabel.img, label_cols[0], label_cols[1])
    jl = Mask()
    jl.rr(cx + 168 * s, by - 104 * s, cx + 250 * s, by - 98 * s, 2 * s)
    sc.part(jl.img, accent, accent)


# --------------------------------------------------------------------------
# Render pipeline
# --------------------------------------------------------------------------
def finish(sc, label, sub="PLACEHOLDER", light_text=True, out_path=None, grain=5.0, vig=0.22,
           size=(W, H), label_top=False):
    img = sc.canvas.resize(size, Image.LANCZOS)
    arr = np.asarray(img).astype(np.float32)
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / 1.414
    v = 1 - vig * np.clip(d - 0.35, 0, 1) ** 1.5
    arr = arr * v[..., None]
    noise = rng.normal(0, grain, (h, w, 1)).astype(np.float32)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(MONO_B, 22)
    f2 = ImageFont.truetype(MONO, 22)
    col = (241, 237, 228) if light_text else (18, 18, 16)
    a = 175 if light_text else 150
    ly = 44 if label_top else h - 62
    if label:
        d.text((56, ly), label, font=f, fill=col + (a,))
    if sub:
        tw = d.textlength(sub, font=f2)
        d.text((w - 56 - tw, ly), sub, font=f2, fill=col + (a,))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "JPEG", quality=82, optimize=True, progressive=True)
    return out_path


# --------------------------------------------------------------------------
# Project definitions: background palettes + per-image framing
# --------------------------------------------------------------------------
PROJECTS = {
    "aurea-no-01": dict(
        title="AUREA NO. 01", fn=perfume,
        pal=dict(body=("#F7B24B", "#7A3411"), cap=("#5E4730", "#1D140D"),
                 label=("#F6F0E3", "#D9CEBA"), accent="#FF4D1F"),
        cover=dict(bg=("#3A2415", "#120B07"), glow="#FFB25C", glow_s=0.38),
        renders=[
            dict(bg=("#5A3A1F", "#1B100A"), glow="#FFC37A", glow_s=0.42, pos=(0.63, 1.02), s=1.28, label="detail"),
            dict(bg=("#2A2C26", "#0E0F0C"), glow="#E8E3D4", glow_s=0.22, pos=(0.36, 0.96), s=0.86, label="alternate backdrop"),
            dict(bg=("#3A2415", "#120B07"), glow="#FFB25C", glow_s=0.5, pos=(0.5, 0.93), s=2.0, label="macro"),
            dict(bg=("#E7DCC6", "#B9A98A"), glow="#FFF6E6", glow_s=0.35, pos=(0.72, 0.86), s=0.7, label="campaign layout", light=False),
        ],
    ),
    "nordveld-chair": dict(
        title="NORDVELD CHAIR", fn=chair,
        pal=dict(seat=("#E08A61", "#8E4224"), legs=("#C69A6A", "#4E3520"), accent="#FF4D1F"),
        cover=dict(bg=("#33362A", "#13140F"), glow="#F2D9A8", glow_s=0.3),
        renders=[
            dict(bg=("#4A3B2C", "#1C140D"), glow="#FFD9A0", glow_s=0.4, pos=(0.6, 1.02), s=1.25, label="detail"),
            dict(bg=("#2B3038", "#0F1216"), glow="#BFD3E8", glow_s=0.28, pos=(0.4, 0.95), s=0.84, label="alternate backdrop"),
            dict(bg=("#33362A", "#13140F"), glow="#F2D9A8", glow_s=0.45, pos=(0.5, 1.05), s=1.9, label="texture study"),
            dict(bg=("#EAE1D0", "#C5B69B"), glow="#FFFFFF", glow_s=0.3, pos=(0.7, 0.9), s=0.72, label="campaign layout", light=False),
        ],
    ),
    "halcyon-buds": dict(
        title="HALCYON BUDS", fn=earbuds,
        pal=dict(case=("#FCFBF7", "#B4B1A8"), accent="#63B3FF"),
        cover=dict(bg=("#12357C", "#060F24"), glow="#66B8FF", glow_s=0.38),
        renders=[
            dict(bg=("#1B4AA6", "#081733"), glow="#8FD0FF", glow_s=0.45, pos=(0.62, 1.0), s=1.25, label="detail"),
            dict(bg=("#1E232B", "#090B0F"), glow="#9FB6D8", glow_s=0.25, pos=(0.38, 0.96), s=0.85, label="alternate backdrop"),
            dict(bg=("#12357C", "#060F24"), glow="#66B8FF", glow_s=0.5, pos=(0.38, 0.74), s=2.4, label="macro"),
            dict(bg=("#DCE7F7", "#9DB6DA"), glow="#FFFFFF", glow_s=0.3, pos=(0.7, 0.9), s=0.72, label="campaign layout", light=False),
        ],
    ),
    "kronos-automatic": dict(
        title="KRONOS AUTOMATIC", fn=watch,
        pal=dict(strap=("#5A4130", "#20160E"), metal=("#F1F2F4", "#7C828C"),
                 dial=("#2B313B", "#0B0D11"), accent="#FF4D1F"),
        cover=dict(bg=("#4A4A44", "#151513"), glow="#E9E4D6", glow_s=0.3),
        renders=[
            dict(bg=("#5C5346", "#221C15"), glow="#E9C98F", glow_s=0.36, pos=(0.63, 0.95), s=1.22, label="detail"),
            dict(bg=("#222A2B", "#0B0E0F"), glow="#8FB4B8", glow_s=0.26, pos=(0.38, 0.93), s=0.82, label="alternate backdrop"),
            dict(bg=("#4A4A44", "#151513"), glow="#E9E4D6", glow_s=0.5, pos=(0.5, 1.11), s=1.8, label="dial macro"),
            dict(bg=("#EDE8DC", "#C8BFAE"), glow="#FFFFFF", glow_s=0.3, pos=(0.68, 0.84), s=0.66, label="campaign layout", light=False),
        ],
    ),
    "verve-sparkling": dict(
        title="VERVE SPARKLING", fn=can,
        pal=dict(body=("#FF6A3D", "#B51F1F"), rim=("#E9EBEE", "#8F959E"),
                 band=("#FFF6E6", "#E8D6BC"), accent="#17120E"),
        cover=dict(bg=("#EDE0CB", "#CDB896"), glow="#FFFFFF", glow_s=0.3, light=False),
        renders=[
            dict(bg=("#E9D3B4", "#B8946A"), glow="#FFF1DC", glow_s=0.38, pos=(0.63, 1.02), s=1.28, label="detail", light=False),
            dict(bg=("#3C1512", "#120606"), glow="#FF8A5C", glow_s=0.32, pos=(0.38, 0.95), s=0.86, label="alternate backdrop"),
            dict(bg=("#EDE0CB", "#CDB896"), glow="#FFFFFF", glow_s=0.45, pos=(0.5, 0.90), s=2.0, label="macro", light=False),
            dict(bg=("#1B1815", "#090807"), glow="#FF7A4D", glow_s=0.25, pos=(0.7, 0.86), s=0.7, label="campaign layout"),
        ],
    ),
    "cobalt-skincare": dict(
        title="COBALT SKINCARE", fn=skincare,
        pal=dict(glass=("#DCEBFF", "#6F94C9"), matte=("#F5F1E8", "#C9C2B2"),
                 dark=("#2C4B86", "#132447"), accent="#9CC4FF", label=("#27364F", "#101B2E")),
        cover=dict(bg=("#16243F", "#070C18"), glow="#4F7FFF", glow_s=0.36),
        renders=[
            dict(bg=("#22386A", "#0B1428"), glow="#8FB4FF", glow_s=0.42, pos=(0.64, 1.04), s=1.26, label="detail"),
            dict(bg=("#E4E9F2", "#AFBDD3"), glow="#FFFFFF", glow_s=0.3, pos=(0.38, 0.95), s=0.86, label="alternate backdrop", light=False),
            dict(bg=("#16243F", "#070C18"), glow="#4F7FFF", glow_s=0.48, pos=(0.37, 0.95), s=1.85, label="macro"),
            dict(bg=("#0E1218", "#05070A"), glow="#3E6FE0", glow_s=0.24, pos=(0.7, 0.86), s=0.68, label="campaign layout"),
        ],
    ),
}


def render_project(slug):
    p = PROJECTS[slug]
    folder = os.path.join(WORK, slug)
    cx, by, s = 800, 960, 1.0

    c = p["cover"]
    sc = Scene(c["bg"][0], c["bg"][1], glow=c["glow"], glow_pos=(0.5, 0.38), glow_strength=c["glow_s"])
    p["fn"](sc, cx, by, s, p["pal"], 0)
    finish(sc, f"PLACEHOLDER — {p['title']} · COVER", "1600 × 1200",
           light_text=c.get("light", True), out_path=os.path.join(folder, "cover.jpg"))

    for i, r in enumerate(p["renders"], start=1):
        pos = r.get("pos", (0.5, 1.0))
        sc = Scene(r["bg"][0], r["bg"][1], glow=r["glow"],
                   glow_pos=(1 - pos[0] if abs(pos[0] - 0.5) > 0.1 else 0.5, 0.36),
                   glow_strength=r.get("glow_s", 0.3))
        p["fn"](sc, pos[0] * W, pos[1] * H, r.get("s", 1.0), p["pal"], i)
        finish(sc, f"PLACEHOLDER — {p['title']} · 0{i}", r["label"].upper(),
               light_text=r.get("light", True), out_path=os.path.join(folder, f"0{i}.jpg"))


def render_portrait():
    pw, ph = 1200, 1500
    global W, H, WS, HS, S
    old = (W, H, WS, HS, S)
    W, H, S = pw, ph, 2
    WS, HS = W * S, H * S
    try:
        sc = Scene("#EFE9DC", "#CFC6B3", glow="#FFFBF2", glow_pos=(0.35, 0.25), glow_strength=0.4, floor=0.1, horizon=0.8)
        head = Mask()
        head.el(600, 545, 152, 186)
        head.rr(528, 690, 672, 880, 30)
        sh = Mask()
        sh.rr(170, 800, 1030, 1700, 330)
        sc.part(sh.img, "#26251F", "#0D0D0B")
        sc.part(head.img, "#2F2E27", "#121210")
        sc.light(head.img, 545, 520, 45, 130, 0.16, 40)
        sc.light(sh.img, 430, 980, 110, 190, 0.12, 70)
        sc.dark(head.img, 660, 600, 80, 90, 0.35, 50)
        finish(sc, "PORTRAIT PLACEHOLDER", "4:5 · REPLACE THIS IMAGE", light_text=False,
               out_path=os.path.join(IMG, "portrait.jpg"), size=(pw, ph), vig=0.14, label_top=True)
    finally:
        W, H, WS, HS, S = old


def render_og():
    ow, oh = 1200, 630
    global W, H, WS, HS, S
    old = (W, H, WS, HS, S)
    W, H, S = ow, oh, 2
    WS, HS = W * S, H * S
    try:
        sc = Scene("#1A1A16", "#0B0B09", glow="#FF5A2A", glow_pos=(0.85, 0.2), glow_strength=0.22, floor=0.0)
        img = sc.canvas.resize((ow, oh), Image.LANCZOS)
        d = ImageDraw.Draw(img)
        f_big = ImageFont.truetype(BLACK, 104)
        f_small = ImageFont.truetype(MONO_B, 24)
        d.text((70, 120), "YOUR NAME", font=f_big, fill=(241, 237, 228))
        d.rectangle([70, 262, 130, 274], fill=(255, 77, 31))
        d.text((70, 318), "3D ARTIST — PRODUCT VISUALIZATION", font=f_small, fill=(241, 237, 228))
        d.text((70, 356), "CGI · PACKAGING · MOTION", font=f_small, fill=(241, 237, 228))
        d.text((70, 540), "OG IMAGE PLACEHOLDER — REPLACE IN assets/img/og.jpg", font=ImageFont.truetype(MONO, 20), fill=(160, 156, 146))
        os.makedirs(IMG, exist_ok=True)
        img.save(os.path.join(IMG, "og.jpg"), "JPEG", quality=88, optimize=True, progressive=True)
    finally:
        W, H, WS, HS, S = old


if __name__ == "__main__":
    for slug in PROJECTS:
        render_project(slug)
        print("rendered", slug)
    render_portrait()
    render_og()
    print("done")
