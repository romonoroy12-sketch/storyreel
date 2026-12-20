"""Cinematic renderer: stock footage per beat, colour grade, fast cuts with punch-zoom,
camera shake, glitch + flash on every cut, info cards and word-by-word captions."""
import math
import os
import random
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw

from . import footage
from .cartoon import CartoonCast
from .keywords import keyword_query
from .render import F_TAG, FPS, H, THEMES, W, blit_card, chunk_words, draw_caption, draw_wisp, font, make_card


class ShotReader:
    def __init__(self, path, start_frac, speed):
        self.path, self.speed = str(path), speed
        self.cap = cv2.VideoCapture(self.path)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        self.dur = self.n / self.fps
        self.t0 = start_frac * max(0.0, self.dur - 1.0)
        self.next = 0
        self.last = np.zeros((H, W, 3), np.uint8)

    def get(self, local_t):
        src_t = (self.t0 + local_t * self.speed) % max(0.5, self.dur - 0.05)
        idx = int(src_t * self.fps)
        if idx < self.next or idx > self.next + 6:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            self.next = idx
        fr = None
        while self.next <= idx:
            ok, f = self.cap.read()
            self.next += 1
            if not ok:
                break
            fr = f
        if fr is not None:
            self.last = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
        return self.last

    def close(self):
        self.cap.release()


def make_lut(th):
    x = np.arange(256, dtype=np.float32) / 255
    y = np.clip((x - 0.5) * 1.22 + 0.5 - 0.05, 0, 1) ** 1.12
    tint = {"horror": (1.10, 0.90, 0.90), "history": (1.08, 0.98, 0.82), "untold": (0.88, 0.99, 1.12)}[th_name(th)]
    sh = np.array(th["accent"], np.float32) / 255
    lut = np.zeros((256, 1, 3), np.uint8)
    for c in range(3):
        v = y * tint[c] + (1 - y) * sh[c] * 0.16
        lut[:, 0, c] = np.clip(v * 255, 0, 255)
    return lut


def th_name(th):
    for k, v in THEMES.items():
        if v is th:
            return k
    return "horror"


BAR = 230  # letterbox bar height: picture band is y in [BAR, H-BAR]


def spaced(draw, xy, text, fnt, fill, track=10, anchor_center=True):
    """Draw text with letter-spacing (film-title look)."""
    widths = [draw.textlength(c, font=fnt) for c in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor_center else xy[0]
    for c, w in zip(text, widths):
        draw.text((x, xy[1]), c, font=fnt, fill=fill, anchor="lm")
        x += w + track


class FootageRenderer:
    def __init__(self, story, words, duration, theme=None, voice_env=None):
        self.story, self.words, self.duration = story, words, duration
        self.env = voice_env if voice_env is not None else []
        rb = random.Random(5)
        self.blinks = sorted(rb.uniform(1, max(2, duration)) for _ in range(int(duration / 3.0)))
        self.name = theme or story.get("theme", "horror")
        self.th = THEMES[self.name]
        self.lut = make_lut(self.th)
        self.chunks = chunk_words(words)
        self.blocky = os.environ.get("STORY_STYLE") == "blocky"
        rng = random.Random(hash(story.get("title", "")) & 0xFFFF)
        self.beats = self._beats()
        used = set()
        self.plan = self._plan(duration)
        self.shots = []  # (start, end, path, start_frac, speed, beat_idx)
        last_ok = None
        for k, (st, q, bi) in enumerate(self.plan):
            en = self.plan[k + 1][0] if k + 1 < len(self.plan) else duration
            path = None
            if self.blocky:
                path = self._scene(q, bi, k, en - st, rng)
                self.shots.append((st, en, path, rng.random(), 1.0, bi))
                continue
            for query in (q, self.beats[bi].get("visual"), self.story.get("visual"), "dark moody atmosphere"):
                if not query:
                    continue
                try:
                    path = footage.search(query, 1, used, rng)[0]
                    break
                except Exception as e:  # keep going with a fallback query
                    print(f"  footage '{query}' failed: {e}", flush=True)
            path = path or last_ok
            last_ok = path
            speed = 0.75 if bi == 0 and k == 0 else (1.15 if bi == len(self.beats) - 2 else 1.0)
            self.shots.append((st, en, path, rng.random(), speed, bi))
        self.cards = []
        for b in self.beats:
            img = make_card(b["card"], self.th) if b.get("card") else None
            if img is not None:
                img = img.resize((int(img.width * 0.74), int(img.height * 0.74)), Image.LANCZOS)
            self.cards.append(img)
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt(((xx - W / 2) / (W * 0.80)) ** 2 + ((yy - H * 0.45) / (H * 0.72)) ** 2)
        v = np.clip(1.12 - d ** 1.9, 0.25, 1.0)
        bottom = np.clip((yy - H * 0.52) / (H * 0.48), 0, 1)
        v = v * (1 - 0.30 * bottom ** 1.4)
        self.vig = (np.clip(v, 0, 1) * 255).astype(np.uint8)[..., None].repeat(3, axis=2)
        self.grain = [np.random.RandomState(i).randint(0, 16, (H // 2, W // 2), np.uint8) for i in range(5)]
        self.readers = {}
        self.hot = np.array(self.th["glow"], np.float32)
        self.cast = CartoonCast(story, words, duration, self.name)
        self.use_wisp = os.environ.get("STORY_WISP") == "1"
        self.use_cast = os.environ.get("STORY_CAST") == "1"  # cartoon cast is off by default

    def _scene(self, q, bi, k, dur, rng):
        from . import blocky
        b = self.beats[bi]
        nb = len(self.beats)
        text = b["text"]
        kind = blocky.kind_for(q + " " + (b.get("visual") or "") + " " + text)
        return dict(kind=kind, pose=blocky.pose_for(text, bi, nb), ghost=blocky.ghost_for(text, bi, nb),
                    look=bi + k, dur=max(1.0, dur), seed=bi * 31 + k)

    def _reader(self, path, frac, speed):
        if self.blocky:
            from .blocky import SceneReader
            return SceneReader(path, path["seed"])
        return ShotReader(path, frac, speed)

    def _beats(self):
        out, idx = [], 0
        for b in self.story["beats"]:
            n = len(b["text"].split())
            seg = self.words[idx: idx + n]
            idx += n
            if seg:
                out.append(dict(b, start=seg[0]["start"], end=seg[-1]["end"]))
        out[0]["start"] = 0.0
        for i, b in enumerate(out):
            b["end"] = out[i + 1]["start"] if i + 1 < len(out) else self.duration
        return out

    def _plan(self, duration):
        """Cut points: every beat start, plus a cut the moment a filmable word is spoken
        (boat, door, snow...). Returns [(start_time, search_query, beat_index)]."""
        beat_of = lambda t: max([i for i, b in enumerate(self.beats) if t >= b["start"] - 1e-6] or [0])
        events, last_q, last_t = [], None, -9.0
        for w in self.words:
            q = keyword_query(w["w"])
            t = max(0.0, w["start"] - 0.10)
            if not q or t - last_t < 1.1 or (q == last_q and t - last_t < 5.0):
                continue
            events.append((t, q))
            last_q, last_t = q, t
        cuts = {}
        for bi, b in enumerate(self.beats):
            st = 0.0 if bi == 0 else b["start"]
            cuts[round(st, 2)] = (b.get("visual") or self.story.get("visual") or "dark moody atmosphere", bi)
        for t, q in events:
            near = [c for c in cuts if abs(c - t) < 0.9]
            if near:  # a beat starts right here: let the spoken word decide the picture
                c = near[0]
                cuts[c] = (q, cuts[c][1])
            else:
                cuts[round(t, 2)] = (q, beat_of(t))
        times = sorted(cuts)
        plan = [(t, cuts[t][0], cuts[t][1]) for t in times]
        out = []  # fill long gaps with extra shots so the picture never sits for more than ~3.2 s
        for i, (t, q, bi) in enumerate(plan):
            out.append((t, q, bi))
            end = plan[i + 1][0] if i + 1 < len(plan) else duration
            gap = end - t
            if gap > 3.4:
                n = int(gap // 2.2)
                for k in range(1, n):
                    ft = t + gap * k / n
                    out.append((ft, self.beats[bi].get("visual") or q, bi))
        return out

    def cut_times(self):
        return [s[0] for s in self.shots[1:]]

    def _shot_at(self, t):
        cur = self.shots[0]
        for s in self.shots:
            if t >= s[0]:
                cur = s
        return cur

    def frame(self, t):
        th = self.th
        s, e, path, frac, speed, bi = self._shot_at(t)
        key = (str(path), s)  # path may be a scene dict
        for k in [k for k in self.readers if k != key and self.readers[k][1] < t - 1.0]:
            self.readers.pop(k)[0].close()
        if key not in self.readers:
            self.readers[key] = [self._reader(path, frac, speed), e]
        rd = self.readers[key][0]
        tl = t - s
        src = rd.get(tl)
        h0, w0 = src.shape[:2]
        # camera: slow push-in + handheld wobble + punch on cut
        prog = tl / max(0.4, e - s)
        punch = max(0.0, 1.0 - tl / 0.30) ** 2
        climax = bi == len(self.beats) - 2
        zoom = 1.04 + 0.10 * prog + 0.12 * punch + (0.05 * math.sin(t * 14) if climax else 0)
        sc = max(W / w0, H / h0) * zoom
        shake = 3.0 + 22.0 * punch + (7.0 if climax else 0)
        dx = math.sin(t * 9.1) * shake + math.sin(t * 23.7) * shake * 0.4
        dy = math.cos(t * 7.3) * shake + math.cos(t * 19.1) * shake * 0.4
        M = np.float32([[sc, 0, W / 2 - sc * w0 / 2 + dx], [0, sc, H / 2 - sc * h0 / 2 + dy]])
        fr = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        # glitch (chromatic split) right after a cut
        if tl < 0.18:
            off = int(18 * (1 - tl / 0.18))
            fr[..., 0] = np.roll(fr[..., 0], off, axis=1)
            fr[..., 2] = np.roll(fr[..., 2], -off, axis=1)
        # grade
        gray = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY)
        fr = cv2.addWeighted(fr, 0.80, cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB), 0.20, 0)
        fr = cv2.LUT(fr, self.lut)
        fr = cv2.multiply(fr, self.vig, scale=1 / 255)
        # flash on cut
        fl = max(0.0, 1.0 - tl / 0.14) if t > 0.2 else 0.0
        if fl > 0:
            fr = cv2.add(fr, np.uint8(self.hot * 0.55 * fl) + np.uint8(60 * fl))
        # pulsing red/teal edge on climax
        if climax:
            pulse = 0.5 + 0.5 * math.sin(t * 6)
            fr = cv2.addWeighted(fr, 1.0, np.full_like(fr, np.uint8(self.hot * 0.12 * pulse)), 1.0, 0)
        # info card near the top, only at the start of a beat
        beat = self.beats[bi]
        btl = t - beat["start"]
        card = self.cards[bi]
        if card is not None and btl < min(2.8, beat["end"] - beat["start"]):
            blit_card(fr, card, btl, min(2.8, beat["end"] - beat["start"]) - btl, th, t, cx=W // 2, cy=500)
        # silent cartoon cast acts out the spoken words
        if self.use_cast:
            self.cast.draw(fr, t)
        if self.use_wisp:  # optional silent mascot (no lip-sync)
            blink = 0.0
            wx, wy, ws = 110, 1130, 0.7
            R = 220
            x0, y0, x1, y1 = max(0, wx - R), max(0, wy - R), min(W, wx + R), min(H, wy + R)
            roi = fr[y0:y1, x0:x1]
            draw_wisp(roi, wx - x0, wy - y0, t, th, (0.3, 0.1), blink, ws, mouth=None)
            fr[y0:y1, x0:x1] = roi
        fr = self._film(fr, t, tl)
        # captions (drawn over the lower bar)
        for ch in self.chunks:
            if ch[0]["start"] - 0.02 <= t <= ch[-1]["end"] + 0.12:
                draw_caption(fr, ch, t, th, base_y=1590)
                break
        # grain + fades
        g = cv2.resize(self.grain[int(t * 18) % 5], (W, H), interpolation=cv2.INTER_NEAREST)
        fr = cv2.add(fr, np.dstack([g, g, g]))
        fade = min(1.0, t / 0.25) * min(1.0, (self.duration - t) / 0.6)
        if fade < 1.0:
            fr = (fr.astype(np.float32) * fade).astype(np.uint8)
        return fr

    def _film(self, fr, t, tl):
        """Cinematic finish: highlight bloom, anamorphic flare on cuts, flicker, dust, scratches,
        letterbox bars and an opening title."""
        th = self.th
        small = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        bright = cv2.subtract(small, np.full_like(small, 150))
        bloom = cv2.resize(cv2.GaussianBlur(bright, (0, 0), 7), (W, H), interpolation=cv2.INTER_LINEAR)
        fr = cv2.add(fr, cv2.convertScaleAbs(bloom, alpha=1.1))
        if tl < 0.30 and t > 0.3:  # anamorphic streak on each cut
            lay = np.zeros((H // 4, W // 4, 3), np.uint8)
            y = H // 8 + int(40 * math.sin(t * 7))
            k = max(0.0, 1 - tl / 0.30)
            cv2.line(lay, (0, y), (W // 4, y), tuple(int(c * 0.9 * k) for c in (self.hot * 0.7 + 90)), 3, cv2.LINE_AA)
            lay = cv2.GaussianBlur(lay, (0, 0), 5)
            fr = cv2.add(fr, cv2.resize(lay, (W, H), interpolation=cv2.INTER_LINEAR))
        rs = np.random.RandomState(int(t * FPS) % 997)
        gain = 1.0 + (rs.rand() - 0.5) * 0.07  # projector flicker
        fr = cv2.convertScaleAbs(fr, alpha=gain)
        for _ in range(rs.randint(2, 7)):  # dust
            cv2.circle(fr, (rs.randint(0, W), rs.randint(BAR, H - BAR)), rs.randint(1, 3), (210, 205, 195), -1, cv2.LINE_AA)
        if rs.rand() < 0.10:  # scratch
            x = rs.randint(0, W)
            cv2.line(fr, (x, BAR), (x + rs.randint(-3, 3), H - BAR), (150, 150, 145), 1, cv2.LINE_AA)
        fr[:BAR] = 0
        fr[H - BAR:] = 0
        cv2.line(fr, (0, BAR), (W, BAR), tuple(int(c * 0.35) for c in th["accent"]), 2)
        cv2.line(fr, (0, H - BAR), (W, H - BAR), tuple(int(c * 0.35) for c in th["accent"]), 2)
        # opening title in the top bar
        if t < 4.2:
            a = min(1.0, max(0.0, (t - 0.25) / 0.5)) * min(1.0, max(0.0, (4.2 - t) / 0.5))
            if a > 0:
                lay = Image.new("RGBA", (W, BAR), (0, 0, 0, 0))
                d = ImageDraw.Draw(lay)
                spaced(d, (W / 2, 70), self.story.get("kicker", "BASED ON REAL EVENTS").upper(), font("Inter-Medium.otf", 28), tuple(th["text"]) + (int(200 * a),), track=9)
                title = self.story["title"].upper()
                fnt = font("DejaVuSerif-Bold.ttf", 46 if len(title) <= 26 else 38)
                spaced(d, (W / 2, 140), title, fnt, tuple(th["hl"]) + (int(255 * a),), track=4)
                arr = np.array(lay)
                al = arr[..., 3:4].astype(np.float32) / 255
                fr[:BAR] = np.clip(fr[:BAR].astype(np.float32) * (1 - al) + arr[..., :3].astype(np.float32) * al, 0, 255).astype(np.uint8)
        return fr

    def close(self):
        for rd, _ in self.readers.values():
            rd.close()


def render_video(story, words, duration, audio_path, out_path, theme=None, fps=FPS, scale=1.0, progress=True, renderer_out=None, voice_env=None):
    r = FootageRenderer(story, words, duration, theme, voice_env)
    if renderer_out is not None:
        renderer_out.append(r)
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
        if progress and i % 90 == 0:
            print(f"  frame {i}/{n}", flush=True)
    p.stdin.close()
    p.wait()
    r.close()
    return out_path
