"""Renderer: turns a story script + word timings into a 1080x1920 reel.

Look: dark stage, perspective floor rings, glowing pedestals, spotlight cone,
floating embers, an original lantern-spirit narrator ("Wisp"), tilted prop
cards and word-by-word kinetic captions. Pure numpy / OpenCV / Pillow, so it
runs anywhere (laptop, GitHub Actions) with no GPU and no browser.
"""
import math
import random
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"

THEMES = {
    "horror":  dict(bg=(10, 3, 6),  accent=(225, 35, 50),  glow=(255, 60, 55),  hl=(255, 214, 120), text=(246, 240, 235), orb=(255, 190, 110)),
    "history": dict(bg=(12, 8, 3),  accent=(205, 140, 45), glow=(255, 175, 70),  hl=(255, 232, 160), text=(247, 240, 226), orb=(255, 205, 120)),
    "untold":  dict(bg=(3, 8, 14),  accent=(50, 160, 200), glow=(70, 200, 235),  hl=(190, 242, 255), text=(236, 246, 250), orb=(170, 235, 255)),
}


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


F_CAP = {s: font("Inter-ExtraBold.otf", s) for s in (84, 96, 108)}
F_CARD_BIG = font("DejaVuSerif-Bold.ttf", 92)
F_CARD_MID = font("DejaVuSerif-Bold.ttf", 60)
F_CARD_SM = font("Inter-Medium.otf", 36)
F_CARD_Q = font("DejaVuSerif-BoldItalic.ttf", 54)
F_TAG = font("Inter-ExtraBold.otf", 34)


def ease_out_back(x):
    x = min(max(x, 0.0), 1.0)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def glow(layer, sigma, gain=1.0):
    g = cv2.GaussianBlur(layer, (0, 0), sigma)
    return cv2.convertScaleAbs(g, alpha=gain) if gain != 1.0 else g


# --------------------------------------------------------------------------- background
PED_X = [110, 310, 540, 770, 970]


def ped_geom(i):
    d = abs(i - 2)
    s = 1.0 - 0.16 * d
    return PED_X[i], 1230 - int(20 * d), s


def build_background(th):
    bg = np.zeros((H, W, 3), np.uint8)
    top = np.array(th["bg"], np.float32) * 0.5
    bot = np.array(th["bg"], np.float32) * 2.2 + np.array(th["accent"], np.float32) * 0.06
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    bg[:] = np.clip(top * (1 - t) + bot * t, 0, 255).astype(np.uint8)

    hot = np.zeros((H, W, 3), np.uint8)  # things that glow
    acc, gl = th["accent"], th["glow"]
    # floor rings (perspective ellipses)
    cv2.ellipse(hot, (W // 2, 1560), (560, 170), 0, 0, 360, acc, 7, cv2.LINE_AA)
    cv2.ellipse(hot, (W // 2, 1560), (400, 118), 0, 0, 360, tuple(int(c * .55) for c in acc), 4, cv2.LINE_AA)
    cv2.ellipse(hot, (W // 2, 1560), (250, 72), 0, 0, 360, tuple(int(c * .35) for c in acc), 3, cv2.LINE_AA)
    # steps / runway toward the camera
    for k in range(7):
        y = 1620 + k * 46
        half = 150 + k * 70
        col = tuple(int(c * (0.55 - k * 0.06)) for c in acc)
        cv2.line(hot, (W // 2 - half, y), (W // 2 + half, y), col, 5, cv2.LINE_AA)
    # halos at the top
    cv2.ellipse(hot, (W // 2, 150), (120, 40), 0, 0, 360, (210, 210, 215), 6, cv2.LINE_AA)
    cv2.ellipse(hot, (W // 2, 150), (96, 30), 0, 0, 360, (120, 120, 125), 10, cv2.LINE_AA)
    cv2.ellipse(hot, (W // 2, 360), (62, 20), 0, 0, 360, (190, 190, 195), 4, cv2.LINE_AA)

    # pedestals
    for i in range(5):
        x, yb, s = ped_geom(i)
        w, h = int(150 * s), int(250 * s)
        x0, x1, y0, y1 = x - w // 2, x + w // 2, yb - h, yb
        for xx in range(x0, x1):
            u = (xx - x0) / max(1, (x1 - x0))
            shade = 0.25 + 0.75 * math.sin(u * math.pi) ** 1.5
            col = np.array(th["bg"], np.float32) * 1.6 + np.array(acc, np.float32) * 0.10 * shade
            bg[y0:y1, xx] = np.clip(col, 0, 255)
        cv2.ellipse(bg, (x, y1), (w // 2, int(26 * s)), 0, 0, 180, tuple(int(c * .5) for c in acc), -1, cv2.LINE_AA)
        cv2.ellipse(hot, (x, y0), (w // 2, int(24 * s)), 0, 0, 360, tuple(int(c * .8) for c in acc), 3, cv2.LINE_AA)
        cv2.line(hot, (x0 + 4, y0), (x0 + 4, y1), tuple(int(c * .35) for c in acc), 3, cv2.LINE_AA)
        cv2.line(hot, (x1 - 4, y0), (x1 - 4, y1), tuple(int(c * .35) for c in acc), 3, cv2.LINE_AA)
        cv2.ellipse(hot, (x, y1), (w // 2, int(26 * s)), 0, 0, 180, tuple(int(c * .9) for c in acc), 4, cv2.LINE_AA)

    bg = cv2.add(bg, hot)
    bg = cv2.add(bg, glow(hot, 14, 1.6))
    bg = cv2.add(bg, glow(hot, 40, 1.4))
    # floor pool of light
    pool = np.zeros((H, W, 3), np.uint8)
    cv2.ellipse(pool, (W // 2, 1560), (520, 150), 0, 0, 360, tuple(int(c * .22) for c in gl), -1, cv2.LINE_AA)
    bg = cv2.add(bg, cv2.GaussianBlur(pool, (0, 0), 60))
    return bg


def orb_positions():
    out = []
    for i in range(5):
        x, yb, s = ped_geom(i)
        out.append((x, yb - int(250 * s) - int(34 * s), s))
    return out


# --------------------------------------------------------------------------- mascot
def draw_wisp(layer, cx, cy, t, th, look=(0, 0), blink=0.0, scale=1.0, mouth=None):
    """Original narrator: a little lantern flame spirit."""
    s = scale
    bob = math.sin(t * 2.2) * 14
    cy = int(cy + bob)
    glow_col = th["glow"]
    # outer aura
    hh, ww = layer.shape[:2]
    aura = np.zeros((hh // 4, ww // 4, 3), np.uint8)
    cv2.circle(aura, (cx // 4, cy // 4), int(30 * s), tuple(int(c * .55) for c in glow_col), -1, cv2.LINE_AA)
    aura = cv2.GaussianBlur(aura, (0, 0), 12 * s)
    layer[:] = cv2.add(layer, cv2.resize(aura, (ww, hh), interpolation=cv2.INTER_LINEAR))
    # flame body: teardrop polygon with flicker
    pts = []
    for k in range(48):
        a = k / 48 * 2 * math.pi
        r = 78 * s
        x = math.sin(a) * r * (0.92 + 0.08 * math.sin(a * 3 + t * 7))
        y = -math.cos(a) * r * 1.0
        if y < 0:  # top tapers into a flame tip
            y *= 1.0 + 0.55 * (1 - abs(math.sin(a))) ** 1.2 * (1 + 0.12 * math.sin(t * 9))
            x *= 0.82 + 0.18 * abs(math.sin(a)) * 1.0
        pts.append((cx + x + math.sin(t * 5 + a) * 2.5 * s, cy + y * 0.95 + 8 * s))
    pts = np.array(pts, np.int32)
    body = np.zeros_like(layer)
    cv2.fillPoly(body, [pts], glow_col, cv2.LINE_AA)
    inner = np.zeros_like(layer)
    cv2.fillPoly(inner, [((pts - [cx, cy]) * 0.62 + [cx, cy + 14 * s]).astype(np.int32)], (255, 238, 205), cv2.LINE_AA)
    ih = cv2.resize(inner, (ww // 2, hh // 2), interpolation=cv2.INTER_AREA)
    body = cv2.add(body, cv2.resize(cv2.GaussianBlur(ih, (0, 0), 5 * s), (ww, hh), interpolation=cv2.INTER_LINEAR))
    mask = np.zeros(layer.shape[:2], np.uint8)
    cv2.fillPoly(mask, [pts], 255, cv2.LINE_AA)
    m3 = mask[..., None].astype(np.float32) / 255
    layer[:] = np.clip(layer * (1 - m3) + body * m3, 0, 255).astype(np.uint8)
    # eyes
    ex, ey = look
    for sx in (-1, 1):
        px = int(cx + sx * 27 * s + ex * 7)
        py = int(cy + 18 * s + ey * 5)
        ry = max(2, int(21 * s * (1 - blink)))
        cv2.ellipse(layer, (px, py), (int(12 * s), ry), 0, 0, 360, (22, 10, 12), -1, cv2.LINE_AA)
        if blink < 0.5:
            cv2.circle(layer, (px + 3, py - 7), max(2, int(3 * s)), (255, 255, 255), -1, cv2.LINE_AA)
    if mouth is not None:  # lip-sync: mouth opens with the voice
        my = int(cy + 58 * s)
        cv2.ellipse(layer, (cx, my), (int((11 + 12 * mouth) * s), max(2, int((3 + 20 * mouth) * s))), 0, 0, 360, (30, 8, 12), -1, cv2.LINE_AA)
    # little orbit ring
    cv2.ellipse(layer, (cx, cy + int(10 * s)), (int(108 * s), int(26 * s)), -12, 200, 340, (255, 235, 210), 3, cv2.LINE_AA)


# --------------------------------------------------------------------------- cards
def wrap(draw, text, fnt, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=fnt) <= maxw or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_card(card, th):
    """Returns RGBA PIL image of a prop card, or None."""
    kind = card.get("kind", "title")
    if kind == "none":
        return None
    cw, ch = 860, 520
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    acc = th["accent"]
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), 26, fill=(10, 6, 8, 238), outline=acc + (255,), width=6)
    d.rounded_rectangle((14, 14, cw - 15, ch - 15), 18, outline=tuple(int(c * .35) for c in acc) + (255,), width=2)
    tag = card.get("tag", "").upper()
    if tag:
        d.text((44, 36), tag, font=F_TAG, fill=th["hl"] + (255,))
    text, sub = card.get("text", ""), card.get("sub", "")
    if kind == "stat":
        f = font("DejaVuSerif-Bold.ttf", 150)
        while d.textlength(text, font=f) > cw - 90 and f.size > 60:
            f = font("DejaVuSerif-Bold.ttf", f.size - 8)
        d.text((cw // 2, ch // 2 - 20), text, font=f, fill=th["hl"] + (255,), anchor="mm")
        for n, ln in enumerate(wrap(d, sub, F_CARD_SM, cw - 100)[:2]):
            d.text((cw // 2, ch // 2 + 95 + n * 46), ln, font=F_CARD_SM, fill=th["text"] + (230,), anchor="mm")
    elif kind == "quote":
        lines = wrap(d, "\u201c" + text + "\u201d", F_CARD_Q, cw - 110)[:5]
        y = ch // 2 - (len(lines) - 1) * 36 - 10
        for n, ln in enumerate(lines):
            d.text((cw // 2, y + n * 72), ln, font=F_CARD_Q, fill=th["text"] + (255,), anchor="mm")
        if sub:
            d.text((cw // 2, ch - 62), "\u2014 " + sub, font=F_CARD_SM, fill=th["hl"] + (255,), anchor="mm")
    else:  # title
        f = F_CARD_BIG
        lines = wrap(d, text.upper(), f, cw - 90)
        while len(lines) > 2 and f.size > 52:
            f = font("DejaVuSerif-Bold.ttf", f.size - 10)
            lines = wrap(d, text.upper(), f, cw - 90)
        y = ch // 2 - (len(lines) - 1) * f.size // 2 - (20 if sub else 0)
        for n, ln in enumerate(lines[:3]):
            d.text((cw // 2, y + n * int(f.size * 1.15)), ln, font=f, fill=th["hl"] + (255,), anchor="mm")
        if sub:
            d.text((cw // 2, ch - 80), sub, font=F_CARD_SM, fill=th["text"] + (220,), anchor="mm")
    return img


def blit_card(frame, card_img, t_local, t_left, th, sway_t, cx=W // 2, cy=640):
    if card_img is None:
        return
    pop = ease_out_back(t_local / 0.45)
    fade = min(1.0, max(0.0, t_left / 0.25))
    sc = max(0.01, pop) * (1.0 + 0.02 * math.sin(sway_t))
    cw, ch = card_img.size
    arr = np.array(card_img)
    yaw = 0.10 * math.sin(sway_t * 0.9)  # perspective sway
    src = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
    k = yaw * 60
    dst = np.float32([[0 + k * -1, 0 + k], [cw + k * -1 - 0, 0 - k], [cw - k * 1, ch + k], [0 + k, ch - k]]) * sc
    dst += np.float32([cx - cw * sc / 2, cy - ch * sc / 2])
    M = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(arr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = (warped[..., 3:4].astype(np.float32) / 255) * fade
    # glow behind the card
    a8 = cv2.resize((a[..., 0] * 255).astype(np.uint8), (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    halo = cv2.resize(cv2.GaussianBlur(a8, (0, 0), 8), (W, H))[..., None].astype(np.float32) / 255
    col = np.array(th["glow"], np.float32)
    f = frame.astype(np.float32)
    f += halo * col * 0.35
    f = f * (1 - a) + warped[..., :3].astype(np.float32) * a
    frame[:] = np.clip(f, 0, 255).astype(np.uint8)


# --------------------------------------------------------------------------- captions
def chunk_words(words, max_chars=15, max_words=3):
    chunks, cur = [], []
    for w in words:
        trial = cur + [w]
        txt = " ".join(x["w"] for x in trial)
        if cur and (len(txt) > max_chars or len(trial) > max_words or cur[-1]["w"].endswith((".", "?", "!", ",", ";", ":"))):
            chunks.append(cur)
            cur = [w]
        else:
            cur = trial
    if cur:
        chunks.append(cur)
    return chunks


def draw_caption(frame, chunk, t, th, base_y=1330):
    start, end = chunk[0]["start"], chunk[-1]["end"]
    local = t - start
    size = 108 if sum(len(w["w"]) for w in chunk) <= 11 else 96 if sum(len(w["w"]) for w in chunk) <= 16 else 84
    fnt = F_CAP[size]
    layer = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    gap = 26
    widths = [d.textlength(w["w"], font=fnt) for w in chunk]
    total = sum(widths) + gap * (len(chunk) - 1)
    x = (W - total) / 2
    cy = 150
    for w, wd in zip(chunk, widths):
        active = w["start"] <= t < w["end"] + 0.02
        past = t >= w["end"]
        col = th["hl"] if active else th["text"]
        pop = 1.0
        if active:
            pop = 1.0 + 0.16 * (1 - ease_out((t - w["start"]) / 0.14))
        txt = Image.new("RGBA", (int(wd) + 80, 220), (0, 0, 0, 0))
        td = ImageDraw.Draw(txt)
        td.text((40 + wd / 2, 110), w["w"], font=fnt, fill=col + (255,), anchor="mm",
                stroke_width=9, stroke_fill=(0, 0, 0, 255))
        if pop != 1.0:
            txt = txt.resize((int(txt.width * pop), int(txt.height * pop)), Image.BILINEAR)
        alpha = 255 if (active or past) else 150
        if alpha < 255:
            txt.putalpha(txt.getchannel("A").point(lambda v: v * alpha // 255))
        layer.alpha_composite(txt, (int(x + wd / 2 - txt.width / 2), int(cy - txt.height / 2)))
        x += wd + gap
    arr = np.array(layer)
    slide = int(26 * (1 - ease_out(local / 0.18)))
    y0 = base_y + slide
    fade = min(1.0, max(0.0, local / 0.08)) * min(1.0, max(0.0, (end + 0.12 - t) / 0.1))
    a = arr[..., 3:4].astype(np.float32) / 255 * fade
    reg = frame[y0:y0 + 300].astype(np.float32)
    reg = reg * (1 - a) + arr[..., :3].astype(np.float32) * a
    frame[y0:y0 + 300] = np.clip(reg, 0, 255).astype(np.uint8)


# --------------------------------------------------------------------------- particles
class Embers:
    def __init__(self, n, th, seed):
        r = random.Random(seed)
        self.p = [dict(x=r.uniform(0, W), y=r.uniform(0, H), z=r.uniform(0.3, 1.0), sp=r.uniform(14, 48),
                       ph=r.uniform(0, 6.28), r=r.uniform(3, 11)) for _ in range(n)]
        self.th = th

    def draw(self, layer, t, boost=0.0):
        col = self.th["glow"]
        for p in self.p:
            y = (p["y"] - p["sp"] * p["z"] * t * (1 + boost)) % H
            x = p["x"] + math.sin(t * 0.7 + p["ph"]) * 40 * p["z"]
            rr = max(1, int(p["r"] * p["z"]))
            c = tuple(int(v * (0.35 + 0.65 * p["z"])) for v in col)
            cv2.circle(layer, (int(x), int(y)), rr, c, -1, cv2.LINE_AA)


# --------------------------------------------------------------------------- renderer
class Renderer:
    def __init__(self, story, words, duration, theme=None):
        self.story = story
        self.th = THEMES[theme or story.get("theme", "horror")]
        self.words = words
        self.duration = duration
        self.bg = build_background(self.th)
        self.orbs = orb_positions()
        self.embers = Embers(70, self.th, seed=hash(story.get("title", "")) & 0xFFFF)
        self.chunks = chunk_words(words)
        self.beats = self._beats()
        self.cards = [make_card(b["card"], self.th) if b.get("card") else None for b in self.beats]
        rng = random.Random(7)
        self.blinks = sorted(rng.uniform(1, duration) for _ in range(int(duration / 3.2)))
        self.grain = [np.random.RandomState(i).randint(0, 14, (H // 2, W // 2), np.uint8) for i in range(4)]
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.48) / (H * 0.7)) ** 2)
        self.vig = np.clip(1.15 - d ** 1.8, 0.18, 1.0).astype(np.float32)[..., None]
        self.shift = np.float32(self.th["accent"])

    def _beats(self):
        beats = self.story["beats"]
        out, idx = [], 0
        for b in beats:
            n = len(b["text"].split())
            seg = self.words[idx: idx + n]
            idx += n
            if not seg:
                continue
            out.append(dict(b, start=seg[0]["start"], end=seg[-1]["end"]))
        for i, b in enumerate(out):
            b["end"] = out[i + 1]["start"] if i + 1 < len(out) else self.duration
        return out

    def beat_at(self, t):
        cur = 0
        for i, b in enumerate(self.beats):
            if t >= b["start"]:
                cur = i
        return cur

    def frame(self, t):
        th = self.th
        bi = self.beat_at(t)
        beat = self.beats[bi]
        tl = t - beat["start"]
        # camera
        mode = bi % 4
        prog = min(1.0, tl / max(0.5, beat["end"] - beat["start"]))
        zoom = 1.04 + 0.07 * prog if mode in (0, 2) else 1.11 - 0.07 * prog
        px = (prog - 0.5) * (40 if mode == 1 else -40 if mode == 3 else 8)
        py = math.sin(t * 0.6) * 6
        M = np.float32([[zoom, 0, W / 2 - zoom * W / 2 + px], [0, zoom, H / 2 - zoom * H / 2 + py]])
        base = cv2.warpAffine(self.bg, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        hot = np.zeros((H, W, 3), np.uint8)

        # spotlight cone
        cone_a = 0.10 + 0.05 * math.sin(t * 1.3) + (0.09 if bi % 2 else 0.0)
        q = np.zeros((H // 4, W // 4, 3), np.uint8)
        pts = np.array([[W // 2 - 26, 170], [W // 2 + 26, 170], [W // 2 + 430, 1500], [W // 2 - 430, 1500]], np.int32) // 4
        cv2.fillPoly(q, [pts], tuple(int(c * cone_a) for c in th["glow"]), cv2.LINE_AA)
        q = cv2.GaussianBlur(q, (0, 0), 7)
        hot = cv2.add(hot, cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR))

        # pedestal orbs (candles) flicker; brightest = current beat's pedestal
        for i, (ox, oy, s) in enumerate(self.orbs):
            on = 0.55 + 0.45 * (i == bi % 5)
            fl = 0.8 + 0.2 * math.sin(t * 9 + i * 2.1) * math.sin(t * 5.3 + i)
            cv2.circle(hot, (ox, oy), int(16 * s), tuple(int(c * on * fl) for c in th["orb"]), -1, cv2.LINE_AA)
            cv2.circle(hot, (ox, oy - 18), int(7 * s), (255, 245, 225), -1, cv2.LINE_AA)
        # embers
        boost = max(0.0, 1.0 - tl / 0.5) * 6
        self.embers.draw(hot, t, boost)
        # beat-change flash burst
        flash = max(0.0, 1.0 - tl / 0.22)
        small = cv2.resize(hot, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        g1 = cv2.resize(cv2.GaussianBlur(small, (0, 0), 4), (W, H))
        g2 = cv2.resize(cv2.GaussianBlur(small, (0, 0), 14), (W, H))
        frame = cv2.add(base, hot)
        frame = cv2.add(frame, g1)
        frame = cv2.add(frame, cv2.convertScaleAbs(g2, alpha=1.3))
        if flash > 0 and bi > 0:
            frame = cv2.add(frame, np.full_like(frame, 0) + np.uint8(np.array(th["glow"]) * 0.45 * flash))

        # narrator
        blink = 0.0
        for bt in self.blinks:
            if 0 <= t - bt < 0.16:
                blink = 1 - abs((t - bt) / 0.08 - 1)
        look = (math.sin(t * 0.8) * 0.6, 0.2)
        wx, wy, ws = 790 + int(30 * math.sin(t * .5)), 1130, 1.5
        R = 330
        x0, y0 = max(0, wx - R), max(0, wy - R)
        x1, y1 = min(W, wx + R), min(H, wy + R)
        roi = frame[y0:y1, x0:x1]
        draw_wisp(roi, wx - x0, wy - y0, t, th, look, blink, ws)

        # card
        blit_card(frame, self.cards[bi], tl, beat["end"] - t, th, t)

        # captions
        for ch in self.chunks:
            if ch[0]["start"] - 0.02 <= t <= ch[-1]["end"] + 0.12:
                draw_caption(frame, ch, t, th)
                break

        # vignette + grain + intro/outro fades
        f = frame.astype(np.float32) * self.vig
        gr = cv2.resize(self.grain[int(t * 12) % 4], (W, H), interpolation=cv2.INTER_NEAREST)
        f += gr[..., None].astype(np.float32) * 0.8
        fade = min(1.0, t / 0.35) * min(1.0, (self.duration - t) / 0.45)
        f *= fade
        return np.clip(f, 0, 255).astype(np.uint8)


def render_video(story, words, duration, audio_path, out_path, theme=None, fps=FPS, scale=1.0, progress=True):
    r = Renderer(story, words, duration, theme)
    n = int(duration * fps)
    ow, oh = int(W * scale) // 2 * 2, int(H * scale) // 2 * 2
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ow}x{oh}", "-r", str(fps),
           "-i", "-", "-i", str(audio_path), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out_path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        fr = r.frame(i / fps)
        if (ow, oh) != (W, H):
            fr = cv2.resize(fr, (ow, oh), interpolation=cv2.INTER_AREA)
        p.stdin.write(fr.tobytes())
        if progress and i % 60 == 0:
            print(f"  frame {i}/{n}", flush=True)
    p.stdin.close()
    p.wait()
    return out_path
