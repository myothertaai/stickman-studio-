"""Renders one scene to an MP4 (video only). Audio is built separately."""
import math
import os
import random
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import backgrounds
from .camera import ZMAX, camera_at, crop_box
from .space import Space
from .stickman import TOTAL, Actor, draw_cone

BANG_PERIOD = 0.9
BANG_FIRST = 0.45

FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]
_fonts = {}


def font(size):
    size = int(size)
    if size not in _fonts:
        f = None
        for pth in FONT_PATHS:
            if os.path.exists(pth):
                f = ImageFont.truetype(pth, size)
                break
        _fonts[size] = f or ImageFont.load_default(size=size)
    return _fonts[size]


def bang_times(dur):
    t = BANG_FIRST
    out = []
    while t < dur - 0.2:
        out.append(t)
        t += BANG_PERIOD
    return out


def storm_flashes(dur, seed):
    r = random.Random(seed * 7 + 3)
    out = [dur * r.uniform(0.15, 0.35)]
    if dur > 6:
        out.append(dur * r.uniform(0.6, 0.85))
    return out


def fixed_seed(scene_id):
    return sum((i + 1) * ord(c) for i, c in enumerate(str(scene_id))) % 100000


# --------------------------------------------------------------- actors

def build_actors(sc, roster, S, info, seed):
    actors = []
    focus = None
    for i, c in enumerate(sc.get("cast", [])):
        spec = roster.get(c["who"], {})
        a = Actor("hero", c["action"], c["x"], 1 if c["facing"] == "right" else -1,
                  S * spec.get("size", 1.0), face=c["face"], accessories=spec.get("accessories", []),
                  seed=seed + i * 17 + 1, depth=0.0, name=c["who"])
        actors.append(a)
        if focus is None or c["who"] == sc.get("focus"):
            focus = a
    z = sc.get("zombies")
    hidden_behind_door = False
    if z and z["count"] > 0:
        if z["action"] == "bang" and info.get("door"):
            hidden_behind_door = True  # they are on the other side of the door
        else:
            r = random.Random(seed + 991)
            n = min(z["count"], 30)
            far = z["distance"] == "far"
            for j in range(n):
                side = z["side"]
                if side == "both":
                    side = "left" if j % 2 else "right"
                depth = 1.0 if (far or side == "behind") else -0.15
                depth += r.uniform(-0.15, 0.15) if far else r.uniform(-0.1, 0.05)
                scale = S * (0.62 if depth > 0.5 else 1.02) * r.uniform(0.92, 1.06)
                moving = z["action"] in ("shamble", "chase")
                if side == "right":
                    u = r.uniform(0.74, 1.0) + (0.1 if moving else 0) + j * 0.012
                    facing = -1
                elif side == "left":
                    u = r.uniform(0.0, 0.26) - (0.1 if moving else 0) - j * 0.012
                    facing = 1
                else:  # behind
                    u = r.uniform(0.08, 0.92)
                    facing = r.choice([-1, 1])
                actors.append(Actor("zombie", z["action"], u, facing, scale, seed=seed + 300 + j, depth=depth))
    return actors, focus, hidden_behind_door


# ------------------------------------------------------------------ door

def draw_door(d, space, door, off, t, banging, style, W):
    u0, v0, u1, v1 = door
    jx = jy = 0.0
    if banging:
        if t >= BANG_FIRST:
            last = BANG_FIRST + math.floor((t - BANG_FIRST) / BANG_PERIOD) * BANG_PERIOD
            dt = t - last
        else:
            dt = 9.0
        k = math.exp(-dt * 10)
        jx = math.sin(dt * 70) * k * 0.004
        jy = math.cos(dt * 55) * k * 0.002
    x0, y0 = space.X(u0 + jx) - off[0], space.Y(v0 + jy) - off[1]
    x1, y1 = space.X(u1 + jx) - off[0], space.Y(v1) - off[1]
    lw = max(2, int(4 * space.px))
    if style == "hatch":
        d.rectangle([x0, y0, x1, y1], fill=(64, 66, 66), outline=(20, 20, 20), width=lw)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        r = (x1 - x0) * 0.28
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(150, 40, 30), width=lw * 2)
        d.line([(cx - r, cy), (cx + r, cy)], fill=(150, 40, 30), width=lw)
        d.line([(cx, cy - r), (cx, cy + r)], fill=(150, 40, 30), width=lw)
        for k in range(8):
            yy = y0 + (y1 - y0) * (k + 0.5) / 8
            d.ellipse([x0 + 8, yy - 3, x0 + 14, yy + 3], fill=(30, 30, 30))
    elif style == "double":
        mid = (x0 + x1) / 2
        for a, b in ((x0, mid), (mid, x1)):
            d.rectangle([a, y0, b, y1], fill=(110, 40, 36), outline=(20, 16, 14), width=lw)
            d.rectangle([a + (b - a) * 0.2, y0 + (y1 - y0) * 0.12, b - (b - a) * 0.2, y0 + (y1 - y0) * 0.32], fill=(40, 46, 54))
        d.line([(mid - (x1 - x0) * 0.25, y0 + (y1 - y0) * 0.5), (mid + (x1 - x0) * 0.25, y0 + (y1 - y0) * 0.55)], fill=(150, 150, 150), width=lw * 2)
    else:
        d.rectangle([x0, y0, x1, y1], fill=(84, 58, 40), outline=(26, 18, 12), width=lw)
        for k in range(2):
            yy0 = y0 + (y1 - y0) * (0.08 + k * 0.46)
            d.rectangle([x0 + (x1 - x0) * 0.15, yy0, x1 - (x1 - x0) * 0.15, yy0 + (y1 - y0) * 0.38], outline=(60, 40, 28), width=max(1, lw // 2))
        hx = x0 + (x1 - x0) * 0.82
        hy = y0 + (y1 - y0) * 0.52
        d.ellipse([hx - lw * 1.5, hy - lw * 1.5, hx + lw * 1.5, hy + lw * 1.5], fill=(190, 160, 70))
    if banging:  # light leaking + cracks
        d.line([(x0 + (x1 - x0) * 0.4, y0 + (y1 - y0) * 0.3), (x0 + (x1 - x0) * 0.55, y0 + (y1 - y0) * 0.42),
                (x0 + (x1 - x0) * 0.48, y0 + (y1 - y0) * 0.55)], fill=(20, 14, 10), width=lw)


# --------------------------------------------------------------- effects

class Particles:
    def __init__(self, kind, W, H, seed):
        r = random.Random(seed)
        self.kind = kind
        self.W, self.H = W, H
        n = {"rain": 260, "storm": 340, "ash": 90, "embers": 60}[kind]
        self.p = [(r.uniform(0, W), r.uniform(0, H), r.uniform(0.6, 1.0), r.uniform(0, 6.28)) for _ in range(n)]

    def draw(self, d, t, scale):
        W, H = self.W, self.H
        if self.kind in ("rain", "storm"):
            spd = H * 2.6
            L = H * 0.045
            for x, y, s, ph in self.p:
                yy = (y + spd * s * t) % (H + L) - L
                xx = (x - 0.18 * spd * s * t) % W
                c = int(150 + 60 * s)
                d.line([(xx, yy), (xx - L * 0.18 * s, yy + L * s)], fill=(c - 20, c, c + 20), width=max(1, int(1.6 * scale)))
        elif self.kind == "ash":
            for x, y, s, ph in self.p:
                yy = (y + H * 0.06 * s * t) % H
                xx = (x + math.sin(t * 0.8 + ph) * 20 * scale) % W
                r = 2.2 * s * scale
                c = int(110 + 60 * s)
                d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(c, c - 8, c - 14))
        elif self.kind == "embers":
            for x, y, s, ph in self.p:
                yy = (y - H * 0.08 * s * t) % H
                xx = (x + math.sin(t * 1.4 + ph) * 26 * scale) % W
                r = 2.4 * s * scale
                fl = 0.6 + 0.4 * math.sin(t * 9 + ph)
                d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(255, int(120 + 80 * fl), 40))


def caption_chunks(text, start, length, max_words=4):
    words = text.split()
    if not words:
        return []
    chunks = [words[i:i + max_words] for i in range(0, len(words), max_words)]
    total = sum(len(w) + 2 for w in words)
    out = []
    t = start
    for ch in chunks:
        share = sum(len(w) + 2 for w in ch) / total
        d = share * length
        out.append((t, t + d, " ".join(ch)))
        t += d
    return out


def draw_text_center(img, text, v, size, alpha=1.0, color=(242, 238, 228)):
    if alpha <= 0.01:
        return
    W, H = img.size
    f = font(size)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.text((W / 2, H * v), text, font=f, fill=color + (int(255 * alpha),), anchor="mm",
            stroke_width=max(2, int(size * 0.07)), stroke_fill=(0, 0, 0, int(255 * alpha)), align="center")
    img.paste(layer, (0, 0), layer)


COND_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
              "/usr/share/fonts/dejavu/DejaVuSansCondensed-Bold.ttf"]
_cfonts = {}


def cfont(size):
    size = int(size)
    if size not in _cfonts:
        p = next((p for p in COND_PATHS if os.path.exists(p)), None)
        _cfonts[size] = ImageFont.truetype(p, size) if p else font(size)
    return _cfonts[size]


def _box(img, x0, y0, x1, y1, radius):
    layer = Image.new("RGBA", (int(x1 - x0), int(y1 - y0)), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle([0, 0, layer.width - 1, layer.height - 1], radius=radius, fill=(14, 16, 34, 170),
                         outline=(120, 140, 190, 120), width=2)
    img.paste(layer, (int(x0), int(y0)), layer)


def draw_hud(img, day, tag):
    """Explainer-style labels: day counter top-left, episode question top-right."""
    W, H = img.size
    u = min(W, H) / 1080
    d = ImageDraw.Draw(img)
    m = 34 * u
    if day is not None:
        big, small = cfont(76 * u), cfont(30 * u)
        num = str(day)
        nw = d.textlength(num, font=big)
        lw = d.textlength("DAY", font=small)
        bw = nw + lw + 70 * u
        _box(img, m, m, m + bw, m + 104 * u, int(18 * u))
        d.text((m + 26 * u, m + 52 * u), "DAY", font=small, fill=(150, 200, 240), anchor="lm")
        d.text((m + 36 * u + lw, m + 54 * u), num, font=big, fill=(240, 244, 250), anchor="lm")
    if tag and W > H:
        f = cfont(34 * u)
        parts = tag.split("*")
        total = sum(d.textlength(p, font=f) for p in parts)
        x = W - m - total - 40 * u
        _box(img, x - 4 * u, m, W - m, m + 70 * u, int(14 * u))
        x += 18 * u
        for k, part in enumerate(parts):
            col = (250, 204, 60) if k % 2 else (240, 240, 244)
            d.text((x, m + 36 * u), part, font=f, fill=col, anchor="lm", stroke_width=max(1, int(2 * u)), stroke_fill=(0, 0, 0))
            x += d.textlength(part, font=f)


def draw_caption(d, W, H, text):
    size = int(min(W, H) * 0.06)
    f = font(size)
    d.text((W / 2, H * (0.72 if H > W else 0.86)), text.upper(), font=f, fill=(255, 255, 255), anchor="mm",
           stroke_width=max(3, int(size * 0.12)), stroke_fill=(0, 0, 0))


# ---------------------------------------------------------------- ffmpeg

def open_encoder(path, W, H, fps, threads=2):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-vf", "vignette=angle=PI/5",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
           "-g", str(fps * 2), "-threads", str(threads), path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


# ----------------------------------------------------------------- scene

def render_scene(job):
    """job: dict(scene, roster, W, H, fps, frames, out, seed, captions, voice_start, voice_len, still_at)"""
    sc = job["scene"]
    W, H, fps = job["W"], job["H"], job["fps"]
    nframes = job["frames"]
    dur = nframes / fps
    seed = job["seed"]
    cam = sc["camera"]
    space = Space(W, H, ZMAX.get(cam, 1.1))
    bg, info = backgrounds.build(sc["place"], sc["time"], sc["weather"], sc["fire"], space, seed)
    ground_v = info["ground_v"]
    close = cam in ("close_up", "extreme_close_up")
    if close:  # depth of field: blur the background behind the characters
        from PIL import ImageFilter
        bg = bg.filter(ImageFilter.GaussianBlur(radius=9 * space.px))
    S = space.char_height / TOTAL
    actors, focus_actor, behind_door = build_actors(sc, job["roster"], S, info, seed)
    actors.sort(key=lambda a: -a.depth)
    banging = behind_door or (sc.get("zombies") or {}).get("action") == "bang" and info.get("door")
    flashes = storm_flashes(dur, seed) if sc["weather"] == "storm" else []
    parts = []
    if sc["weather"] in ("rain", "storm") and not info["indoor"]:
        parts.append(Particles(sc["weather"], W, H, seed))
    if sc["weather"] == "smoke":
        parts.append(Particles("ash", W, H, seed + 1))
    if sc["fire"] and not info["indoor"]:
        parts.append(Particles("embers", W, H, seed + 2))
    caps = caption_chunks(sc["narration"], job["voice_start"], job["voice_len"]) if job.get("captions") else []
    text = sc.get("text")
    frng = random.Random(seed + 5)
    flicker_windows = {}
    sc_px = min(W, H) / 1080

    still_at = job.get("still_at")
    frames_to_do = [int(still_at * fps)] if still_at is not None else range(nframes)
    enc = None if still_at is not None else open_encoder(job["out"], W, H, fps, job.get("threads", 2))
    try:
        for i in frames_to_do:
            t = i / fps
            if focus_actor is not None:
                hx, hy = focus_actor.head_pos(space, t, dur, ground_v)
                focus = (space.U(hx), space.V(hy))
            else:
                focus = (0.5, 0.55)
            cu, cv, z = camera_at(cam, t, dur, focus, seed)
            if space.vertical and cam not in ("close_up", "extreme_close_up", "crash_zoom"):
                cu += focus[0] - 0.5  # vertical framing follows the main character
            x0, y0, x1, y1 = crop_box(space, cu, cv, z)
            ix0, iy0 = int(math.floor(x0)), int(math.floor(y0))
            ix1, iy1 = min(bg.width, int(math.ceil(x1)) + 1), min(bg.height, int(math.ceil(y1)) + 1)
            crop = bg.crop((ix0, iy0, ix1, iy1))
            d = ImageDraw.Draw(crop)
            off = (ix0, iy0)
            if info.get("door"):
                draw_door(d, space, info["door"], off, t, banging, info.get("door_style", "wood"), W)
            overlay = []
            for a in actors:
                a.draw(d, space, t, dur, ground_v, off, i, dark=info["dark"], overlay=overlay,
                       rim=close or cam == "crash_zoom")
            for kind, tip, ang, s in overlay:
                if abs(math.sin(ang)) < 0.6:  # only when the light points roughly sideways
                    draw_cone(crop, tip, ang, s)
            frame = crop.resize((W, H), Image.Resampling.BILINEAR,
                                box=(x0 - ix0, y0 - iy0, x1 - ix0, y1 - iy0))
            fd = ImageDraw.Draw(frame)
            for p in parts:
                p.draw(fd, t, sc_px)
            # brightness effects
            gain = 1.0
            add = 0.0
            if info["flicker"]:
                w = int(t * 10)
                if w not in flicker_windows:
                    flicker_windows[w] = 0.5 if frng.random() < 0.05 else 1.0
                gain *= flicker_windows[w]
            if sc["fire"]:
                gain *= 1.0 + 0.035 * math.sin(t * 13) * math.sin(t * 5.1)
            for ft in flashes:
                if ft <= t < ft + 0.35:
                    add += 90 * math.exp(-(t - ft) * 12)
            if text:
                a_in = min(1.0, t / 0.35)
                a_out = min(1.0, (dur - t) / 0.45)
                draw_text_center(frame, text, 0.42, min(W, H) * 0.12, max(0.0, min(a_in, a_out)))
            if job.get("hud", True):
                draw_hud(frame, sc.get("day"), job.get("tag"))
            for c0, c1, ctext in caps:
                if c0 <= t < c1:
                    draw_caption(fd, W, H, ctext)
                    break
            if gain != 1.0 or add:
                arr = np.asarray(frame, dtype=np.float32) * gain + add
                frame = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
            if still_at is not None:
                frame.save(job["out"])
                return job["out"]
            enc.stdin.write(frame.tobytes())
    finally:
        if enc is not None:
            enc.stdin.close()
            enc.wait()
    return job["out"]
