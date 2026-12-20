"""Silent cartoon cast that acts out what the narrator says (rows at 'boat', knocks at 'door',
shivers at 'snow', dances at 'dancing', vanishes at 'gone' ...). Pure OpenCV, no assets.
Characters never speak: no lip-sync, only body language."""
import math
import random
import re

import cv2
import numpy as np

from .render import FPS, H, W

OUT = (16, 10, 14)
SKINS = [(236, 190, 150), (214, 160, 120), (170, 120, 86), (245, 205, 170)]

ACTION_WORDS = {
    "row": "boat boats rowboat rowed row rowing lifeboat oars oar",
    "look": "lighthouse sea ocean ship ships vessel horizon atlantic sails sail watched saw seen",
    "door": "door doors knocked knock inside",
    "shiver": "snow blizzard cold freezing winter tent ice frozen mountains ural",
    "walk": "walk walked walking footprints hikers hiker hiking street town trail steps march",
    "run": "ran run running fled escape rushed",
    "dance": "dance danced dancing dancers musicians music",
    "brace": "wind winds storm wave waves avalanche gale",
    "scared": "alarm missile missiles explosion exploded blast nuclear torpedo fear afraid terrible strange scream screamed war",
    "point": "screen computer radar map chart charts logbook log letter papers clock evidence",
    "refuse": "refused refuse stubborn argued",
    "vanish": "gone vanished missing disappeared vanish disappear unexplained",
}
WORD2ACT = {w: a for a, ws in ACTION_WORDS.items() for w in ws.split()}


def action_for(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if w in WORD2ACT:
        return WORD2ACT[w]
    for suf in ("s", "es", "ed", "d", "ing"):
        if w.endswith(suf) and w[: -len(suf)] in WORD2ACT:
            return WORD2ACT[w[: -len(suf)]]
    return None


DEFAULT_CASTS = {
    "horror": [dict(shirt=(235, 190, 40), pants=(40, 60, 110), hat="cap", hatc=(30, 40, 80), skin=0),
               dict(shirt=(230, 110, 40), pants=(50, 50, 70), hat="hood", hatc=(200, 90, 35), skin=1)],
    "history": [dict(shirt=(190, 70, 70), pants=(60, 50, 40), hat="cap", hatc=(90, 60, 40), skin=2),
                dict(shirt=(70, 120, 170), dress=False, pants=(50, 50, 60), hat="none", hair=(60, 40, 30), skin=0)],
    "untold": [dict(shirt=(70, 120, 80), pants=(40, 50, 40), hat="ushanka", hatc=(120, 120, 125), skin=0),
               dict(shirt=(60, 90, 140), pants=(30, 40, 60), hat="cap", hatc=(40, 60, 90), skin=3)],
}


class Cv:
    """Draws every primitive twice: colour layer + coverage mask (for clean alpha compositing)."""

    def __init__(self, w, h, ox, oy):
        self.img = np.zeros((h, w, 3), np.uint8)
        self.m = np.zeros((h, w), np.uint8)
        self.ox, self.oy = ox, oy

    def _p(self, p):
        return (int(round(p[0] - self.ox)), int(round(p[1] - self.oy)))

    def line(self, a, b, col, w, outline=True):
        a, b, w = self._p(a), self._p(b), max(1, int(w))
        if outline:
            cv2.line(self.img, a, b, OUT, w + 7, cv2.LINE_AA)
            cv2.circle(self.img, a, w // 2 + 3, OUT, -1, cv2.LINE_AA)
            cv2.circle(self.img, b, w // 2 + 3, OUT, -1, cv2.LINE_AA)
            cv2.line(self.m, a, b, 255, w + 7, cv2.LINE_AA)
        cv2.line(self.img, a, b, col, w, cv2.LINE_AA)
        cv2.circle(self.img, a, w // 2, col, -1, cv2.LINE_AA)
        cv2.circle(self.img, b, w // 2, col, -1, cv2.LINE_AA)
        cv2.line(self.m, a, b, 255, w, cv2.LINE_AA)

    def circle(self, c, r, col, outline=True):
        c, r = self._p(c), max(1, int(r))
        if outline:
            cv2.circle(self.img, c, r + 3, OUT, -1, cv2.LINE_AA)
            cv2.circle(self.m, c, r + 3, 255, -1, cv2.LINE_AA)
        cv2.circle(self.img, c, r, col, -1, cv2.LINE_AA)
        cv2.circle(self.m, c, r, 255, -1, cv2.LINE_AA)

    def ellipse(self, c, axes, ang, col, a0=0, a1=360, outline=True):
        c = self._p(c)
        ax = (max(1, int(axes[0])), max(1, int(axes[1])))
        if outline:
            cv2.ellipse(self.img, c, (ax[0] + 3, ax[1] + 3), ang, a0, a1, OUT, -1, cv2.LINE_AA)
            cv2.ellipse(self.m, c, (ax[0] + 3, ax[1] + 3), ang, a0, a1, 255, -1, cv2.LINE_AA)
        cv2.ellipse(self.img, c, ax, ang, a0, a1, col, -1, cv2.LINE_AA)
        cv2.ellipse(self.m, c, ax, ang, a0, a1, 255, -1, cv2.LINE_AA)

    def poly(self, pts, col, outline=True):
        p = np.array([self._p(q) for q in pts], np.int32)
        if outline:
            cv2.polylines(self.img, [p], True, OUT, 7, cv2.LINE_AA)
            cv2.polylines(self.m, [p], True, 255, 7, cv2.LINE_AA)
        cv2.fillPoly(self.img, [p], col, cv2.LINE_AA)
        cv2.fillPoly(self.m, [p], 255, cv2.LINE_AA)


def idle_pose(t):
    b = math.sin(t * 2.4)
    return dict(lean=0.01 * b, tilt=0.03 * b, bob=2.0 * b, aL=(0.16, 0.25), aR=(0.16, 0.25), lL=0.05, lR=0.05,
                emo="calm", look=(0, 0), sit=False)


def act_pose(act, tl, t):
    """Return (pose, dx, dy, extras) for an action at local time tl."""
    p = idle_pose(t)
    dx = dy = 0.0
    ex = {}
    ph = tl * 5.0
    if act == "walk" or act == "run":
        sp = 5.0 if act == "walk" else 9.0
        ph = tl * sp
        sw = 0.32 if act == "walk" else 0.55
        p.update(lL=sw * math.sin(ph), lR=-sw * math.sin(ph), aL=(0.3 * math.sin(ph) + 0.2, 0.6 if act == "run" else 0.2),
                 aR=(-0.3 * math.sin(ph) + 0.2, 0.6 if act == "run" else 0.2), bob=-6 * abs(math.sin(ph)) * (1.6 if act == "run" else 1),
                 lean=0.0 if act == "walk" else 0.22, emo="scared" if act == "run" else "calm")
        dx = 150 * math.sin(tl * (0.9 if act == "walk" else 1.8))
        ex["ground"] = tl * sp * 60
    elif act == "row":
        p.update(sit=True, lean=0.0, bob=0, lL=1.05, lR=1.05, aL=(0.55 + 0.45 * math.sin(ph), 0.9), aR=(0.55 + 0.45 * math.sin(ph), 0.9))
        ex["boat"] = ph
    elif act == "look":
        p.update(aR=(2.55, 1.15), aL=(0.16, 0.25), look=(math.sin(tl * 1.6) * 1.0, -0.2), tilt=0.08 * math.sin(tl * 1.6))
    elif act == "door":
        knock = tl < 1.3
        opening = min(1.0, max(0.0, (tl - 1.4) / 0.9))
        if knock:
            p.update(aR=(1.55, 1.2 + 0.5 * math.sin(tl * 16)), lean=0.04)
        else:
            p.update(aR=(2.1, 0.7), aL=(2.0, 0.7), emo="scared", look=(0.9, 0), lean=-0.06 * opening)
            dx = -30 * opening
        ex["door"] = opening
    elif act == "shiver":
        p.update(aL=(0.35, 2.45), aR=(0.35, 2.45), emo="cold", lL=0.02, lR=0.02, bob=0)
        dx, dy = 3.0 * math.sin(tl * 58), 1.5 * math.sin(tl * 71)
        ex["snow"] = True
    elif act == "dance":
        s = math.sin(ph * 1.2)
        p.update(aL=(2.3 + 0.5 * s, 0.7), aR=(2.3 - 0.5 * s, 0.7), lL=0.35 * s, lR=-0.35 * s, lean=0.12 * s, tilt=0.12 * s,
                 bob=-10 * abs(s), emo="happy")
        dx = 25 * math.sin(ph * 0.6)
        ex["notes"] = True
    elif act == "brace":
        p.update(lean=-0.30, aR=(2.7, 1.0), aL=(0.9, 0.9), lL=0.3, lR=-0.25, emo="scared")
        dx, dy = -8 + 3 * math.sin(tl * 30), 0
        ex["wind"] = True
    elif act == "scared":
        p.update(aL=(2.4, 0.9), aR=(2.4, 0.9), emo="scared", lL=0.12, lR=0.12)
        dx = 4.0 * math.sin(tl * 50)
        ex["alarm"] = True
    elif act == "point":
        p.update(aR=(1.4 + 0.07 * math.sin(tl * 4), 0.0), look=(0.8, 0), emo="calm")
        ex["point"] = True
    elif act == "refuse":
        p.update(aL=(0.7, 2.1), aR=(0.7, 2.1), emo="angry", look=(0.8 * math.sin(tl * 8), 0), tilt=0.12 * math.sin(tl * 8))
        ex["no"] = True
    elif act == "vanish":
        p.update(aL=(2.3, 0.8), aR=(2.3, 0.8), emo="scared")
        ex["vanish"] = min(1.0, tl / 1.1)
    return p, dx, dy, ex


class CartoonCast:
    def __init__(self, story, words, duration, theme):
        self.duration = duration
        cast = story.get("cast") or DEFAULT_CASTS.get(theme, DEFAULT_CASTS["horror"])
        self.cast = cast[:3]
        self.theme = theme
        self.events = []  # (start, end, action, who)
        last = -9.0
        who = 0
        for i, w in enumerate(words):
            a = action_for(w["w"])
            if re.sub(r"[^a-z]", "", w["w"].lower()) == "no" and i and re.sub(r"[^a-z]", "", words[i - 1]["w"].lower()) in ("said", "says", "say"):
                a = "refuse"
            t = max(0.0, w["start"] - 0.15)
            if not a or t - last < 1.4:
                continue
            if self.events:
                s, e, a0, w0 = self.events[-1]
                self.events[-1] = (s, min(e, t), a0, w0)
            self.events.append((t, t + 2.8, a, who % len(self.cast)))
            who += 1
            last = t
        n = len(self.cast)
        xs = {1: [540], 2: [390, 690], 3: [270, 540, 810]}[n]
        self.xs = xs
        self.scale = {1: 2.3, 2: 2.0, 3: 1.75}[n]
        self.rng = random.Random(3)
        self.snow = [(self.rng.uniform(0, W), self.rng.uniform(0, 600), self.rng.uniform(40, 120), self.rng.uniform(3, 7)) for _ in range(60)]
        self.blinks = sorted(self.rng.uniform(0.5, duration) for _ in range(int(duration / 2.5)))
        yy, xx = np.mgrid[0:560, 0:W]
        d = np.sqrt(((xx - W / 2) / (W * 0.55)) ** 2 + ((yy - 300) / 300) ** 2)
        self.shade = np.clip(1 - d, 0, 1).astype(np.float32)[..., None] ** 0.8

    def _event_at(self, t):
        for s, e, a, who in self.events:
            if s <= t < e:
                return s, a, who
        return None

    def draw(self, fr, t):
        if t < 0.4 or t > self.duration - 0.5:
            return
        fade = min(1.0, (t - 0.4) / 0.4) * min(1.0, max(0.0, (self.duration - 0.5 - t) / 0.3))
        oy0, oy1 = 700, 1260
        # dark spotlight behind the cast so cartoons pop against any footage
        roi = fr[oy0:oy1].astype(np.float32)
        roi *= 1 - 0.50 * self.shade * fade
        fr[oy0:oy1] = roi.astype(np.uint8)
        ev = self._event_at(t)
        cv = Cv(W, oy1 - oy0 + 40, 0, oy0 - 40)
        alpha_by = []
        for i, c in enumerate(self.cast):
            cx, feet = self.xs[i], 1215
            sc = self.scale * c.get("scale", 1.0)
            if ev and ev[2] == i:
                tl = t - ev[0]
                pose, dx, dy, ex = act_pose(ev[1], tl, t + i)
                act = ev[1]
            else:
                pose, dx, dy, ex = idle_pose(t + i * 1.3), 0, 0, {}
                act = None
                if ev:  # others watch the lead
                    pose["look"] = ((self.xs[ev[2]] - cx) / 300.0, -0.1)
                    if ev[1] in ("scared", "brace", "vanish", "door"):
                        pose["emo"] = "scared"
                        pose["aL"] = pose["aR"] = (1.6, 1.4)
            a = 1.0
            if ex.get("vanish") is not None:
                a = max(0.0, 1.0 - max(0.0, (ex["vanish"] - 0.45) / 0.55))
            elif not ev or ev[2] != i:
                pass
            # reappear after the vanish window
            alpha_by.append(a)
            blink = any(0 <= t - b < 0.14 for b in self.blinks)
            self._props(cv, cx + dx, feet + dy, sc, ex, t, c, front=False)
            if a > 0.04:
                self._char(cv, cx + dx, feet + dy, sc * (0.35 + 0.65 * a), c, pose, blink, t, ex, i)
            if ex.get("vanish") is not None and ex["vanish"] > 0.4:
                self._poof(cv, cx, feet - 190 * sc / 2, ex["vanish"], sc)
            self._props(cv, cx + dx, feet + dy, sc, ex, t, c, front=True)
        m = (cv.m.astype(np.float32) / 255.0)[..., None] * fade
        reg = fr[oy0 - 40:oy1]
        h = reg.shape[0]
        comp = reg.astype(np.float32) * (1 - m[:h]) + cv.img[:h].astype(np.float32) * m[:h]
        fr[oy0 - 40:oy1] = np.clip(comp, 0, 255).astype(np.uint8)

    # ------------------------------------------------------------------ drawing
    def _char(self, cv, cx, feet, s, c, pose, blink, t, ex, idx):
        skin = SKINS[c.get("skin", 0) % len(SKINS)]
        shirt, pants = c.get("shirt", (200, 80, 80)), c.get("pants", (50, 50, 80))
        bob = pose["bob"] * s * 0.4
        legL = 56 * s
        hip = (cx, feet - legL * (0.8 if pose["sit"] else 1.0) + bob)
        if pose["sit"]:
            hip = (cx, feet - 22 * s + bob)
        lean = pose["lean"]
        tor = 70 * s
        sh = (hip[0] + math.sin(lean) * tor, hip[1] - math.cos(lean) * tor)
        head_r = 27 * s
        hc = (sh[0] + math.sin(lean + pose["tilt"]) * (head_r + 8 * s), sh[1] - math.cos(lean + pose["tilt"]) * (head_r + 8 * s))
        dress = c.get("dress", False)

        def limb_pts(a1, a2, side, base, l1=36 * s, l2=34 * s):
            e = (base[0] + side * math.sin(a1) * l1, base[1] + math.cos(a1) * l1)
            a = a1 + a2
            w = (e[0] + side * math.sin(a) * l2, e[1] + math.cos(a) * l2)
            return e, w

        sho = {-1: (sh[0] - 17 * s, sh[1] + 6 * s), 1: (sh[0] + 17 * s, sh[1] + 6 * s)}
        # back arm (left)
        e, w = limb_pts(pose["aL"][0], pose["aL"][1], -1, sho[-1])
        cv.line(sho[-1], e, shirt, 15 * s)
        cv.line(e, w, shirt, 14 * s)
        cv.circle(w, 8 * s, skin)
        # legs
        ft = {}
        for side, ang in ((-1, pose["lL"]), (1, pose["lR"])):
            hp = (hip[0] + side * 11 * s, hip[1])
            if pose["sit"]:
                f = (hp[0] + side * math.sin(ang) * legL * 0.9, hp[1] + 6 * s)
            else:
                f = (hp[0] + side * math.sin(ang) * legL, hp[1] + math.cos(ang) * legL)
            ft[side] = f
            cv.line(hp, f, skin if dress else pants, 14 * s)
            cv.ellipse((f[0] + side * 5 * s, f[1] + 2 * s), (13 * s, 7 * s), 0, (30, 25, 30))
        # torso
        if dress:
            dc = shirt
            cv.poly([(hip[0] - 16 * s, hip[1] - 8 * s), (hip[0] + 16 * s, hip[1] - 8 * s), (hip[0] + 40 * s, hip[1] + 44 * s),
                     (hip[0] - 40 * s, hip[1] + 44 * s)], dc)
        cv.line((hip[0], hip[1] - 4 * s), (sh[0], sh[1] + 4 * s), shirt, 38 * s)
        # head
        if c.get("hat") == "hood":
            cv.circle(hc, head_r + 7 * s, c.get("hatc", (200, 90, 35)))
        if c.get("hair") is not None or dress:
            hairc = c.get("hair", (70, 45, 30))
            cv.ellipse((hc[0], hc[1] + 10 * s), (head_r + 6 * s, head_r + 16 * s), 0, hairc)
        cv.circle(hc, head_r, skin)
        # face
        emo = pose["emo"]
        lx, ly = pose["look"]
        er = (11 if emo == "scared" else 8) * s
        ey = hc[1] - 3 * s
        for sx in (-1, 1):
            exx = hc[0] + sx * 10 * s
            if blink or emo == "cold":
                cv.line((exx - 6 * s, ey), (exx + 6 * s, ey), OUT, 3 * s, outline=False)
            else:
                cv.circle((exx, ey), er * 0.8, (252, 252, 252), outline=False)
                cv.circle((exx + lx * 3 * s, ey + ly * 3 * s), er * 0.38, (20, 14, 18), outline=False)
            if emo == "angry":
                cv.line((exx - sx * 8 * s, ey - 12 * s), (exx + sx * 4 * s, ey - 7 * s), OUT, 3.5 * s, outline=False)
            elif emo == "scared":
                cv.line((exx - 7 * s, ey - 15 * s), (exx + 7 * s, ey - 18 * s + sx * 3 * s), OUT, 3 * s, outline=False)
        my = hc[1] + 13 * s
        if emo == "scared":
            cv.ellipse((hc[0], my + 2 * s), (6 * s, 8 * s), 0, (60, 20, 30), outline=False)
        elif emo == "cold":
            pts = [(hc[0] + (k - 3) * 3.5 * s, my + (2.5 if k % 2 else -2.5) * s) for k in range(7)]
            for a, b in zip(pts, pts[1:]):
                cv.line(a, b, OUT, 2.5 * s, outline=False)
        elif emo == "happy":
            cv.ellipse((hc[0], my - 2 * s), (9 * s, 7 * s), 0, (60, 20, 30), 0, 180, outline=False)
        elif emo == "angry":
            cv.line((hc[0] - 8 * s, my + 2 * s), (hc[0] + 8 * s, my + 2 * s), OUT, 3 * s, outline=False)
        else:
            cv.ellipse((hc[0], my - 3 * s), (7 * s, 4 * s), 0, OUT, 10, 170, outline=False)
        # hat
        hat = c.get("hat", "none")
        hc_col = c.get("hatc", (40, 50, 90))
        tilt = math.degrees(lean + pose["tilt"])
        if hat in ("cap", "captain"):
            cv.ellipse((hc[0], hc[1] - 10 * s), (head_r + 2 * s, 18 * s), tilt, hc_col, 180, 360)
            cv.ellipse((hc[0] + 12 * s, hc[1] - 10 * s), (19 * s, 5 * s), tilt, (25, 25, 30))
            if hat == "captain":
                cv.ellipse((hc[0], hc[1] - 18 * s), (head_r - 2 * s, 8 * s), tilt, (240, 240, 235), 180, 360)
        elif hat == "ushanka":
            cv.ellipse((hc[0], hc[1] - 12 * s), (head_r + 5 * s, 19 * s), tilt, hc_col, 180, 360)
            for sx in (-1, 1):
                cv.ellipse((hc[0] + sx * (head_r + 2 * s), hc[1] + 2 * s), (7 * s, 15 * s), 0, hc_col)
        elif hat == "hood":
            cv.ellipse((hc[0], hc[1] - 6 * s), (head_r + 7 * s, head_r + 4 * s), 0, hc_col, 180, 360)
        # front arm (right)
        e, w = limb_pts(pose["aR"][0], pose["aR"][1], 1, sho[1])
        cv.line(sho[1], e, shirt, 15 * s)
        cv.line(e, w, shirt, 14 * s)
        cv.circle(w, 8 * s, skin)
        self._hand = (w, e, sho[1])
        if ex.get("point"):
            cv.line(w, (w[0] + 90 * s * 0.5, w[1] - 4 * s), skin, 7 * s)

    def _poof(self, cv, cx, cy, v, s):
        r = (v - 0.4) / 0.6
        rng = random.Random(9)
        for _ in range(9):
            ang = rng.uniform(0, 6.28)
            d = rng.uniform(20, 90) * s * r
            cv.circle((cx + math.cos(ang) * d, cy + math.sin(ang) * d * 0.8), (22 + 14 * r) * s * (1 - 0.4 * r) / 1.6, (200, 200, 205))

    def _props(self, cv, cx, feet, s, ex, t, c, front=True):
        back = not front
        if front and "boat" in ex:
            ph = ex["boat"]
            b = 5 * math.sin(ph * 0.5)
            hull = [(cx - 125 * s / 2 * 1.0 - 18, feet - 22 * s + b), (cx + 125 * s / 2 + 18, feet - 22 * s - b), (cx + 90 * s / 2, feet + 16 * s - b),
                    (cx - 90 * s / 2, feet + 16 * s + b)]
            cv.poly(hull, (120, 78, 45))
            for sx in (-1, 1):
                hand = cx + sx * 40 * s
                tip = (cx + sx * 150 * s, feet + 44 * s + 14 * math.sin(ph + sx))
                cv.line((hand, feet - 40 * s), tip, (150, 110, 70), 6 * s)
            for k in range(-3, 4):
                wx = cx + k * 70 * s
                cv.line((wx - 28 * s, feet + 30 * s + 6 * math.sin(t * 3 + k)), (wx + 28 * s, feet + 30 * s + 6 * math.sin(t * 3 + k + 1)), (90, 150, 190), 5 * s, outline=False)
        if back and "door" in ex:
            op = ex["door"]
            dxp = cx + 130 * s
            top, bot = feet - 210 * s, feet
            cv.poly([(dxp, top), (dxp + 110 * s, top), (dxp + 110 * s, bot), (dxp, bot)], (12, 8, 16))
            if op > 0.05:
                cv.poly([(dxp + 20 * s, top + 20 * s), (dxp + 100 * s, top + 20 * s), (dxp + 100 * s, bot - 6 * s), (dxp + 20 * s, bot - 6 * s)], (255, 210, 120), outline=False)
            pw = 110 * s * max(0.12, 1 - op)
            cv.poly([(dxp, top), (dxp + pw, top + 8 * s * op), (dxp + pw, bot - 8 * s * op), (dxp, bot)], (112, 72, 42))
            if op < 0.9:
                cv.circle((dxp + pw - 12 * s, feet - 100 * s), 6 * s, (230, 190, 80), outline=False)
        if back and ex.get("snow"):
            for (x, y, sp, r) in self.snow:
                yy = (y + t * sp) % 560 + 700
                xx = x + 25 * math.sin(t + x)
                cv.circle((xx, yy), r, (245, 248, 255), outline=False)
        if front and ex.get("notes"):
            for k in range(3):
                nx = cx + (k - 1) * 90 * s + 14 * math.sin(t * 3 + k)
                ny = feet - 230 * s - ((t * 70 + k * 60) % 120)
                cv.ellipse((nx, ny), (9 * s, 6 * s), -20, (255, 230, 130), outline=False)
                cv.line((nx + 8 * s, ny), (nx + 8 * s, ny - 34 * s), (255, 230, 130), 3 * s, outline=False)
        if back and ex.get("wind"):
            for k in range(6):
                y0 = feet - (40 + k * 36) * s
                x0 = cx + 280 * s - ((t * 700 + k * 130) % 560) * s
                cv.line((x0, y0), (x0 + 90 * s, y0), (225, 230, 240), 3 * s, outline=False)
        if front and ex.get("alarm"):
            for k in (-1, 0, 1):
                cv.line((cx + k * 22 * s, feet - 235 * s - 28 * s), (cx + k * 30 * s, feet - 235 * s - 54 * s), (255, 70, 60), 5 * s, outline=False)
        if front and ex.get("no"):
            x0, y0 = cx + 100 * s, feet - 230 * s
            cv.line((x0 - 18 * s, y0 - 18 * s), (x0 + 18 * s, y0 + 18 * s), (255, 70, 60), 8 * s, outline=False)
            cv.line((x0 - 18 * s, y0 + 18 * s), (x0 + 18 * s, y0 - 18 * s), (255, 70, 60), 8 * s, outline=False)
        if back and ex.get("ground") is not None:
            off = ex["ground"] % 120
            for k in range(-6, 7):
                gx = cx + k * 120 - off
                cv.line((gx, feet + 12 * s), (gx + 50 * s, feet + 12 * s), (230, 230, 235), 4 * s, outline=False)
