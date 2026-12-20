"""Original blocky-avatar scenes (Roblox-style look, no Roblox assets): a blocky hero acts out each beat
in a dark blocky room / hallway / forest / car / elevator, and a blocky ghost creeps closer.
Pure OpenCV, drawn at half resolution and scaled up by the renderer."""
import math
import re

import cv2
import numpy as np

CW, CH = 540, 960
GHOST_WORDS = set("shadow figure woman pale face she whisper whispered whispers smile smiled smiling something someone stood standing stared staring breathing singing sang voice".split())
RUN_WORDS = set("ran run running fled rushed".split())
KNOCK_WORDS = set("knock knocks knocked knocking tapped tap".split())
REACH_WORDS = set("opened open opening pushed picked pressed pressing opened".split())
WALK_WORDS = set("crept walk walked walking drove driving down hall hallway".split())


def kind_for(text):
    t = text.lower()
    if re.search(r"car|driver|ride|taillight|backseat|mirror|dashboard", t):
        return "car"
    if re.search(r"elevator|office|printer|floor", t):
        return "elevator"
    if re.search(r"forest|woods|cabin|tree|village|church|road|gas|station|sunrise|fog|street|house|porch|porches|dinner|candle|table", t):
        return "outside" if not re.search(r"dinner|candle|table|cabin", t) else "room"
    if re.search(r"hall|corridor|door|peephole|closet|wardrobe", t):
        return "hall"
    return "room"


def _shade(c, f):
    return tuple(int(max(0, min(255, v * f))) for v in c)


def box(img, x0, y0, x1, y1, col, edge=True):
    cv2.rectangle(img, (int(x0), int(y0)), (int(x1), int(y1)), col, -1)
    if edge:
        cv2.rectangle(img, (int(x0), int(y0)), (int(x1), int(y1)), _shade(col, 0.35), 3)
        cv2.line(img, (int(x0) + 2, int(y0) + 2), (int(x1) - 2, int(y0) + 2), _shade(col, 1.25), 2)


def limb(img, px, py, ang, w, l, col):
    """Rectangle hanging from pivot (px,py); ang 0 = straight down, positive = swings to the right."""
    c, s = math.cos(ang), math.sin(ang)
    pts = []
    for dx, dy in ((-w / 2, 0), (w / 2, 0), (w / 2, l), (-w / 2, l)):
        pts.append((px + dx * c - dy * s, py + dx * s + dy * c))
    pts = np.array(pts, np.int32)
    cv2.fillPoly(img, [pts], col)
    cv2.polylines(img, [pts], True, _shade(col, 0.35), 3)


def avatar(img, cx, feet, u, look, pose, t, scared=0.0, ghost=False):
    """Blocky figure. look = (shirt, pants, skin). pose in idle/walk/run/knock/reach/scared."""
    shirt, pants, skin = look
    bob = 0.0
    la = ra = ll = rl = 0.0
    if pose in ("walk", "run"):
        f = 5.0 if pose == "walk" else 9.0
        a = 0.55 if pose == "walk" else 0.95
        ll, rl = math.sin(t * f) * a, -math.sin(t * f) * a
        la, ra = -ll * 0.9, -rl * 0.9
        bob = abs(math.sin(t * f)) * u * 0.18
    elif pose == "knock":
        ra = 1.9 + math.sin(t * 7) * 0.25
        la = 0.05
    elif pose == "reach":
        ra = 1.5 + 0.1 * math.sin(t * 3)
        la = 1.2
    elif pose == "scared":
        la, ra = 2.6 + math.sin(t * 16) * 0.12, -2.6 - math.sin(t * 16) * 0.12
        bob = math.sin(t * 25) * u * 0.05
        cx += math.sin(t * 31) * u * 0.08
    else:
        bob = math.sin(t * 2.2) * u * 0.05
        la, ra = 0.06 * math.sin(t * 2.2), -0.06 * math.sin(t * 2.2)
    y = feet - bob
    hip = y - 2 * u
    sh = hip - 2 * u
    leg_c = pants
    # back arm, legs, torso, front arm, head
    limb(img, cx - u * 1.5, sh, -la if pose != "knock" else la, u, 2 * u, _shade(skin, 0.9) if ghost else _shade(shirt, 0.8))
    limb(img, cx - u * 0.5, hip, ll, u, 2 * u, leg_c)
    limb(img, cx + u * 0.5, hip, rl, u, 2 * u, _shade(leg_c, 0.9))
    box(img, cx - u, sh, cx + u, hip, shirt)
    limb(img, cx + u * 1.5, sh, ra, u, 2 * u, shirt)
    # hand blocks
    hx = (cx + u * 1.5 + math.sin(ra) * -2 * u * -1, 0)
    hy = sh - u * 1.05
    turn = math.sin(t * 0.9) * u * 0.12 if pose == "idle" else 0
    box(img, cx - u * 0.55 + turn, hy, cx + u * 0.55 + turn, hy + u * 1.1, skin)
    # face
    ex = cx + turn
    eye = (20, 20, 25) if not ghost else (250, 250, 235)
    er = max(2, int(u * (0.10 + 0.07 * scared) * (1.8 if ghost else 1)))
    cv2.circle(img, (int(ex - u * 0.2), int(hy + u * 0.42)), er, eye, -1)
    cv2.circle(img, (int(ex + u * 0.2), int(hy + u * 0.42)), er, eye, -1)
    if ghost:
        pts = np.array([(ex - u * 0.25 + i * u * 0.125, hy + u * (0.78 + (0.1 if i % 2 else 0))) for i in range(5)], np.int32)
        cv2.polylines(img, [pts], False, (250, 250, 235), 2)
    elif scared > 0.3 or pose == "scared":
        cv2.ellipse(img, (int(ex), int(hy + u * 0.8)), (int(u * 0.12), int(u * 0.16)), 0, 0, 360, (30, 20, 25), -1)
    else:
        cv2.ellipse(img, (int(ex), int(hy + u * 0.68)), (int(u * 0.2), int(u * 0.1)), 0, 10, 170, (30, 20, 25), 2)


# --------------------------------------------------------------------------- scenes
def _bg_room(img, t, rs):
    img[:] = (34, 30, 52)
    floor_y = 640
    box(img, 0, floor_y, CW, CH, (58, 42, 36), False)
    for x in range(0, CW + 60, 60):
        cv2.line(img, (x, floor_y), (x - 70 + (x - CW // 2) // 4, CH), (44, 32, 28), 2)
    for y in range(floor_y + 40, CH, 70):
        cv2.line(img, (0, y), (CW, y), (46, 34, 30), 2)
    # window with moon
    box(img, 330, 190, 480, 400, (30, 36, 70))
    cv2.circle(img, (410, 270), 28, (225, 228, 215), -1)
    cv2.line(img, (405, 190), (405, 400), (20, 20, 30), 5)
    cv2.line(img, (330, 295), (480, 295), (20, 20, 30), 5)
    # bed
    box(img, 40, 520, 300, 640, (70, 70, 120))
    box(img, 40, 480, 120, 540, (200, 200, 205))
    box(img, 30, 560, 50, 700, (50, 36, 30))
    box(img, 290, 560, 310, 700, (50, 36, 30))
    return floor_y + 150


def _bg_hall(img, t, rs):
    img[:] = (30, 26, 44)
    pts = np.array([(0, 0), (CW, 0), (CW * 0.68, 420), (CW * 0.32, 420)], np.int32)
    cv2.fillPoly(img, [pts], (40, 34, 56))
    cv2.fillPoly(img, [np.array([(0, CH), (CW, CH), (CW * 0.68, 420), (CW * 0.32, 420)], np.int32)], (64, 48, 40))
    cv2.fillPoly(img, [np.array([(0, 0), (CW * 0.32, 420), (CW * 0.32, 640), (0, CH)], np.int32)], (36, 30, 50))
    cv2.fillPoly(img, [np.array([(CW, 0), (CW * 0.68, 420), (CW * 0.68, 640), (CW, CH)], np.int32)], (36, 30, 50))
    box(img, CW * 0.40, 400, CW * 0.60, 640, (84, 52, 34))
    cv2.circle(img, (int(CW * 0.56), 540), 5, (230, 200, 80), -1)
    box(img, 40, 330, 140, 700, (84, 52, 34))
    cv2.circle(img, (120, 520), 5, (230, 200, 80), -1)
    # flickering lamp
    on = 0.5 + 0.5 * (math.sin(t * 13) > -0.4)
    box(img, CW / 2 - 30, 0, CW / 2 + 30, 40, _shade((230, 210, 140), on))
    return 820


def _bg_outside(img, t, rs):
    img[:] = (22, 22, 46)
    for i in range(30):
        cv2.circle(img, (rs.randint(0, CW), rs.randint(0, 300)), 2, (230, 230, 240), -1)
    cv2.circle(img, (400, 160), 46, (230, 232, 215), -1)
    box(img, 0, 700, CW, CH, (26, 52, 36), False)
    for k, x in enumerate(range(-20, CW, 90)):
        h = 280 + (k * 53) % 140
        box(img, x + 28, 700 - h, x + 52, 700, (60, 40, 28))
        box(img, x, 700 - h - 90, x + 80, 700 - h + 40, (20, 70, 40))
        box(img, x + 12, 700 - h - 150, x + 68, 700 - h - 80, (24, 80, 46))
    return 820


def _bg_car(img, t, rs):
    img[:] = (16, 16, 24)
    box(img, 0, 0, CW, 330, (24, 28, 44), False)
    off = (t * 220) % 120
    for x in range(-120, CW + 120, 120):
        box(img, x + 20 - off, 140, x + 36 - off, 300, (60, 66, 90), False)
    box(img, 0, 330, CW, 700, (30, 30, 36), False)
    box(img, 0, 700, CW, CH, (44, 34, 34), False)
    box(img, 60, 470, 480, 720, (60, 44, 44))
    box(img, 60, 340, 480, 480, (54, 40, 40))
    # rain streaks
    for i in range(25):
        x = rs.randint(0, CW)
        y = (rs.randint(0, 900) + t * 900) % 900
        cv2.line(img, (x, int(y)), (x - 6, int(y) + 30), (110, 120, 150), 2)
    return 760


def _bg_elevator(img, t, rs):
    img[:] = (46, 44, 52)
    box(img, 60, 120, CW - 60, 800, (90, 92, 100))
    box(img, CW / 2 - 6, 120, CW / 2 + 6, 800, (30, 30, 36), False)
    box(img, CW - 50, 420, CW - 20, 560, (40, 40, 46))
    for i in range(4):
        cv2.circle(img, (CW - 35, 440 + i * 30), 7, (255, 200, 60) if i == int(t * 1.5) % 4 else (90, 70, 40), -1)
    box(img, 0, 800, CW, CH, (70, 52, 44), False)
    return 880


BGS = dict(room=_bg_room, hall=_bg_hall, outside=_bg_outside, car=_bg_car, elevator=_bg_elevator)
LOOKS = [((60, 140, 220), (60, 60, 80), (235, 200, 90)), ((215, 70, 70), (50, 60, 110), (240, 205, 150)),
         ((70, 170, 90), (70, 60, 50), (225, 170, 120))]


def render(spec, tl, seed):
    """spec = dict(kind, pose, ghost, look, prog). Returns an RGB frame (CH x CW)."""
    import random
    rs = random.Random(seed)
    img = np.zeros((CH, CW, 3), np.uint8)
    feet = BGS[spec["kind"]](img, tl, rs)
    prog = min(1.0, tl / max(0.5, spec.get("dur", 3.0)))
    look = LOOKS[spec["look"] % len(LOOKS)]
    u = 52 if spec["kind"] != "car" else 58
    feet = min(feet, 790)
    cx = CW * (0.38 if spec["ghost"] else 0.5) + (30 * math.sin(tl * 0.7) if spec["pose"] == "idle" else 0)
    if spec["pose"] in ("walk", "run"):
        cx = CW * (0.25 + 0.5 * prog) if spec["pose"] == "run" else CW * (0.35 + 0.3 * prog)
    # ghost behind / beside, creeping closer
    if spec["ghost"]:
        gu = u * (0.75 + 0.5 * prog)
        gx = CW * (0.74 - 0.12 * prog)
        avatar(img, gx, feet - 40 + 40 * prog, gu, ((52, 50, 70), (36, 34, 52), (46, 44, 60)), "idle", tl, ghost=True)
        # glow behind ghost eyes
    sc = 0.9 if spec["ghost"] else 0.0
    avatar(img, cx, feet, u, look, spec["pose"], tl, scared=max(sc, 1.0 if spec["pose"] == "scared" else 0.0))
    # flashlight-style darkness: dim everything except around hero, flicker
    yy, xx = np.mgrid[0:CH, 0:CW]
    d = np.sqrt(((xx - cx) / 360.0) ** 2 + ((yy - (feet - 160)) / 520.0) ** 2)
    flick = 0.9 + 0.1 * math.sin(tl * 21) * (1 if (int(tl * 9) % 7 == 0) else 0.2)
    light = np.clip(1.25 - d, 0.55, 1.0) * flick * 1.45
    img = np.clip(img.astype(np.float32) * light[..., None], 0, 255).astype(np.uint8)
    return img


def pose_for(text, bi, nb):
    ws = set(re.sub(r"[^a-z ]", "", text.lower()).split())
    if ws & RUN_WORDS:
        return "run"
    if ws & KNOCK_WORDS:
        return "knock"
    if ws & REACH_WORDS:
        return "reach"
    if bi >= nb - 2 or ws & set("scream screamed afraid terrified froze freezing cold".split()):
        return "scared"
    if ws & WALK_WORDS:
        return "walk"
    return "idle"


def ghost_for(text, bi, nb):
    ws = set(re.sub(r"[^a-z ]", "", text.lower()).split())
    return bool(ws & GHOST_WORDS) or bi >= nb - 1


class SceneReader:
    """Same interface as ShotReader (get(tl) / close())."""

    def __init__(self, spec, seed):
        self.spec, self.seed = spec, seed

    def get(self, tl):
        return render(self.spec, tl, self.seed)

    def close(self):
        pass
