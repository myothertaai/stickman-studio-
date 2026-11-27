"""Cinematic apocalypse backgrounds, drawn in code (no image files needed)."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PALETTES = {
    "night": dict(sky_top=(30, 24, 70), sky_bot=(84, 66, 146), haze=(112, 96, 168), far=(64, 58, 126),
                  mid=(58, 60, 128), near=(36, 34, 80), ground=(46, 40, 94), road=(36, 32, 78),
                  window=(250, 222, 160), window2=(226, 224, 240), window_off=(40, 36, 84),
                  lamp=(255, 214, 150), wall=(64, 58, 116), floor=(44, 40, 88),
                  light=0.6, moon=(240, 236, 220), tint=True),
    "dusk": dict(sky_top=(232, 120, 78), sky_bot=(250, 186, 128), haze=(230, 150, 130), far=(168, 108, 150),
                 mid=(128, 80, 128), near=(84, 52, 92), ground=(110, 76, 96), road=(84, 58, 84),
                 window=(255, 214, 150), window2=(250, 190, 160), window_off=(96, 60, 100),
                 lamp=(255, 200, 140), wall=(120, 84, 112), floor=(92, 64, 88),
                 light=0.8, moon=(255, 230, 170), tint=True),
    "day": dict(sky_top=(126, 156, 190), sky_bot=(206, 212, 220), haze=(190, 198, 210), far=(150, 160, 182),
                mid=(116, 124, 150), near=(78, 86, 108), ground=(120, 122, 134), road=(92, 94, 108),
                window=(196, 208, 224), window2=(170, 184, 204), window_off=(90, 98, 120),
                lamp=(0, 0, 0), wall=(150, 150, 160), floor=(112, 110, 118),
                light=1.0, moon=None, tint=False),
}


def _np(img):
    return np.asarray(img, dtype=np.float32)


def _img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def vgrad(w, h, top, bot, power=1.0):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None] ** power
    top = np.array(top, np.float32)
    bot = np.array(bot, np.float32)
    col = top[None, :] * (1 - t) + bot[None, :] * t
    a = np.repeat(col[:, None, :], w, axis=1)
    return _img(a)


def glow(img, cx, cy, radius, color, strength=1.0):
    """Additive soft light."""
    r = int(radius)
    x0, y0 = int(max(0, cx - r)), int(max(0, cy - r))
    x1, y1 = int(min(img.width, cx + r)), int(min(img.height, cy + r))
    if x1 <= x0 or y1 <= y0:
        return
    region = _np(img.crop((x0, y0, x1, y1)))
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(1, r)
    fall = np.clip(1 - dist, 0, 1) ** 2.2 * strength
    region += fall[..., None] * np.array(color, np.float32)[None, None, :]
    img.paste(_img(region), (x0, y0))


def haze_band(img, y_center, height, color, alpha):
    """Horizontal fog band blended over the image."""
    y0 = int(max(0, y_center - height))
    y1 = int(min(img.height, y_center + height))
    if y1 <= y0:
        return
    region = _np(img.crop((0, y0, img.width, y1)))
    t = np.linspace(-1, 1, y1 - y0, dtype=np.float32)
    prof = (1 - np.abs(t)) ** 1.5 * alpha
    c = np.array(color, np.float32)
    region = region * (1 - prof[:, None, None]) + c[None, None, :] * prof[:, None, None]
    img.paste(_img(region), (0, y0))


def darken(img, k):
    a = _np(img) * k
    return _img(a)


def mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


class Painter:
    win2 = (226, 224, 240)
    win_off = (40, 36, 84)

    def __init__(self, img, space, rng):
        self.img = img
        self.d = ImageDraw.Draw(img)
        self.s = space
        self.r = rng

    # shorthand in normalized coords
    def rect(self, u0, v0, u1, v1, fill, outline=None, width=0):
        s = self.s
        self.d.rectangle([s.X(u0), s.Y(v0), s.X(u1), s.Y(v1)], fill=fill, outline=outline, width=width)

    def poly(self, pts, fill):
        self.d.polygon([self.s.P(u, v) for u, v in pts], fill=fill)

    def line(self, pts, fill, w):
        self.d.line([self.s.P(u, v) for u, v in pts], fill=fill, width=max(1, int(w * self.s.px)))

    def ellipse(self, u, v, ru, rv, fill, outline=None, width=0):
        s = self.s
        self.d.ellipse([s.X(u - ru), s.Y(v - rv), s.X(u + ru), s.Y(v + rv)], fill=fill, outline=outline, width=width)

    def du(self, px1080):
        """convert a size in 1080p pixels to u units"""
        return px1080 * self.s.px / self.s.Fw

    def dv(self, px1080):
        return px1080 * self.s.px / self.s.Fh

    def glow(self, u, v, radius_px, color, strength=1.0):
        glow(self.img, self.s.X(u), self.s.Y(v), radius_px * self.s.px, color, strength)

    def haze(self, v, height_v, color, alpha):
        haze_band(self.img, self.s.Y(v), height_v * self.s.Fh, color, alpha)

    def skyline(self, v_base, hmin, hmax, color, win=None, win_prob=0.06, wmin=60, wmax=170, gap=0.0):
        u = -0.07
        while u < 1.07:
            w = self.du(self.r.uniform(wmin, wmax))
            h = self.dv(self.r.uniform(hmin, hmax))
            self.rect(u, v_base - h, u + w, v_base + 0.01, fill=color)
            if self.r.random() < 0.25:  # antenna / water tank
                self.rect(u + w * 0.4, v_base - h - self.dv(30), u + w * 0.45, v_base - h, fill=color)
            if win:
                big = wmax > 200
                cw, ch = (self.du(30), self.dv(38)) if big else (self.du(12), self.dv(15))
                gx, gy = (self.du(64), self.dv(72)) if big else (self.du(26), self.dv(30))
                lit = min(0.55, win_prob * 7)
                yy = v_base - h + gy * 0.5
                while yy < v_base - gy * 0.6:
                    xx = u + gx * 0.45
                    while xx < u + w - cw - gx * 0.2:
                        q = self.r.random()
                        if q < lit * 0.65:
                            c = win
                        elif q < lit:
                            c = self.win2
                        else:
                            c = mix(self.win_off, color, 0.35)
                        self.rect(xx, yy, xx + cw, yy + ch, fill=c)
                        xx += gx
                    yy += gy
            u += w + self.du(self.r.uniform(0, 14)) + gap

    def car(self, u, v_ground, scale, color, facing=1, wrecked=False):
        L = self.du(260 * scale)
        H = self.dv(62 * scale)
        x0 = u - L / 2
        self.rect(x0, v_ground - H, x0 + L, v_ground - self.dv(18 * scale), fill=color)
        top_off = L * 0.22 if facing > 0 else L * 0.18
        self.poly([(x0 + top_off, v_ground - H), (x0 + top_off + L * 0.12, v_ground - H * 1.75),
                   (x0 + L * 0.66, v_ground - H * 1.75), (x0 + L * 0.8, v_ground - H)], fill=color)
        wc = mix(color, (90, 110, 130), 0.25)
        self.poly([(x0 + top_off + L * 0.04, v_ground - H * 1.03), (x0 + top_off + L * 0.14, v_ground - H * 1.62),
                   (x0 + L * 0.42, v_ground - H * 1.62), (x0 + L * 0.42, v_ground - H * 1.03)], fill=wc)
        for wu in (x0 + L * 0.2, x0 + L * 0.8):
            self.ellipse(wu, v_ground - self.dv(18 * scale), self.du(26 * scale), self.dv(26 * scale), fill=(8, 8, 10))
        if wrecked:
            self.line([(x0 + L * 0.5, v_ground - H * 1.7), (x0 + L * 0.58, v_ground - H * 1.2)], (5, 5, 6), 3)

    def tree(self, u, v_ground, h_px, color):
        h = self.dv(h_px)
        w = self.du(h_px * 0.28)
        self.rect(u - w * 0.08, v_ground - h * 0.35, u + w * 0.08, v_ground, fill=color)
        for i in range(4):
            top = v_ground - h + i * h * 0.17
            ww = w * (0.45 + i * 0.22)
            self.poly([(u, top), (u - ww, top + h * 0.33), (u + ww, top + h * 0.33)], fill=color)


def _sky(space, pal, rng, fire, stars=True):
    img = vgrad(space.Cw, space.Ch, pal["sky_top"], pal["sky_bot"], power=1.3)
    P = Painter(img, space, rng)
    if pal["moon"] is not None:
        mu, mv = rng.uniform(0.62, 0.86), rng.uniform(0.1, 0.2)
        if pal is PALETTES["dusk"]:
            mv = 0.5
        P.glow(mu, mv, 220, (60, 60, 70) if pal is PALETTES["night"] else (120, 60, 20), 0.9)
        P.ellipse(mu, mv, P.du(34), P.dv(34), fill=pal["moon"])
    if stars and pal is PALETTES["night"]:
        for _ in range(140):
            u, v = rng.uniform(-0.06, 1.06), rng.uniform(-0.06, 0.45)
            c = int(rng.uniform(90, 200))
            rr = P.du(rng.choice([1.2, 1.5, 2.2]))
            P.ellipse(u, v, rr, rr * space.Fw / space.Fh, fill=(c, c, c + 10))
    if fire:
        fu = rng.uniform(0.15, 0.85)
        P.glow(fu, 0.62, 700, (190, 70, 20), 1.0)
        P.glow(fu + 0.2, 0.64, 380, (200, 90, 30), 0.7)
        # smoke columns
        for k in range(3):
            cu = fu + rng.uniform(-0.2, 0.2)
            for i in range(14):
                vv = 0.6 - i * 0.045
                rad = 30 + i * 9
                col = mix((50, 40, 40), pal["sky_top"], i / 16)
                P.ellipse(cu + math.sin(i * 0.6 + k) * 0.03 + i * 0.006, vv, P.du(rad), P.dv(rad * 0.8), fill=col)
    return img, P


def _room(space, pal, rng, wall=None, floor_v=0.84):
    wall = wall or pal["wall"]
    img = vgrad(space.Cw, space.Ch, mix(wall, (0, 0, 0), 0.35), wall, power=0.8)
    P = Painter(img, space, rng)
    P.rect(-0.07, floor_v, 1.07, 1.07, fill=pal["floor"])
    P.rect(-0.07, floor_v - P.dv(14), 1.07, floor_v, fill=mix(wall, (0, 0, 0), 0.5))
    for i in range(14):
        v = floor_v + (i / 14) ** 1.6 * 0.25
        P.line([(-0.07, v), (1.07, v)], mix(pal["floor"], (0, 0, 0), 0.3), 1)
    return img, P


def _window_view(P, pal, u0, v0, u1, v1, fire, rng):
    s = P.s
    sub = vgrad(int(s.X(u1) - s.X(u0)), int(s.Y(v1) - s.Y(v0)), pal["sky_top"], pal["sky_bot"])
    P.img.paste(sub, (int(s.X(u0)), int(s.Y(v0))))
    # tiny skyline inside the window
    u = u0
    while u < u1:
        w = (u1 - u0) * rng.uniform(0.08, 0.2)
        h = (v1 - v0) * rng.uniform(0.2, 0.6)
        P.rect(u, v1 - h, min(u + w, u1), v1, fill=pal["far"])
        for _ in range(3):
            if rng.random() < 0.5:
                wu = rng.uniform(u, min(u + w, u1) - 0.005)
                wv = rng.uniform(v1 - h, v1 - 0.01)
                P.rect(wu, wv, wu + P.du(5), wv + P.dv(6), fill=pal["window"])
        u += w
    if fire:
        P.glow((u0 + u1) / 2, v1, 260, (200, 80, 20), 0.9)
    frame = (48, 40, 36)
    P.rect(u0, v0, u1, v1, fill=None, outline=frame, width=int(10 * s.px))
    P.line([((u0 + u1) / 2, v0), ((u0 + u1) / 2, v1)], frame, 8)
    P.line([(u0, (v0 + v1) / 2), (u1, (v0 + v1) / 2)], frame, 8)


def _door_frame(P, door, color=(24, 20, 18)):
    u0, v0, u1, v1 = door
    pad_u, pad_v = P.du(12), P.dv(12)
    P.rect(u0 - pad_u, v0 - pad_v, u1 + pad_u, v1, fill=color)


# ---------------------------------------------------------------- places

def place_street(space, pal, rng, fire):
    img, P = _sky(space, pal, rng, fire)
    P.skyline(0.62, 160, 460, pal["far"], win=pal["window"], win_prob=0.03, wmin=70, wmax=180)
    P.haze(0.6, 0.1, pal["haze"], 0.35)
    P.skyline(0.76, 260, 520, pal["mid"], win=pal["window"], win_prob=0.07, wmin=240, wmax=480)
    P.rect(-0.07, 0.76, 1.07, 1.07, fill=pal["ground"])
    P.rect(-0.07, 0.8, 1.07, 1.07, fill=pal["road"])
    for i in range(9):
        u = -0.05 + i * 0.14
        P.rect(u, 0.905, u + 0.06, 0.915, fill=mix(pal["road"], (200, 190, 150), 0.35))
    for lu in (0.12, 0.62, 1.02):
        P.line([(lu, 0.78), (lu, 0.42)], pal["near"], 8)
        P.line([(lu, 0.42), (lu + 0.04, 0.42)], pal["near"], 7)
        if pal["lamp"] != (0, 0, 0) and rng.random() < 0.75:
            P.glow(lu + 0.04, 0.43, 260, pal["lamp"], 0.55)
            P.glow(lu + 0.04, 0.8, 300, pal["lamp"], 0.18)
    P.car(0.3, 0.86, 1.0, pal["near"], wrecked=True)
    P.car(0.86, 0.84, 0.9, mix(pal["near"], pal["mid"], 0.4), facing=-1)
    for _ in range(25):  # debris
        u, v = rng.uniform(-0.05, 1.05), rng.uniform(0.81, 1.0)
        P.rect(u, v, u + P.du(rng.uniform(6, 22)), v + P.dv(rng.uniform(3, 8)), fill=pal["near"])
    if fire:
        P.glow(0.3, 0.8, 300, (220, 100, 30), 0.6)
    return img, dict(ground_v=0.88)


def place_rooftop(space, pal, rng, fire):
    img, P = _sky(space, pal, rng, fire)
    P.skyline(0.72, 120, 380, pal["far"], win=pal["window"], win_prob=0.03)
    P.haze(0.7, 0.12, pal["haze"], 0.4)
    P.rect(-0.07, 0.76, 1.07, 1.07, fill=mix(pal["ground"], pal["mid"], 0.4))
    P.rect(-0.07, 0.74, 1.07, 0.77, fill=pal["near"])  # ledge
    # water tank
    P.rect(0.04, 0.38, 0.16, 0.6, fill=pal["near"])
    P.ellipse(0.1, 0.38, 0.06, P.dv(18), fill=pal["near"])
    for x in (0.05, 0.15):
        P.line([(x, 0.6), (x, 0.76)], pal["near"], 7)
    P.rect(0.7, 0.64, 0.82, 0.76, fill=pal["near"])  # AC unit
    P.rect(0.84, 0.68, 0.92, 0.76, fill=pal["near"])
    P.line([(0.95, 0.76), (0.95, 0.25)], pal["near"], 5)
    if pal["lamp"] != (0, 0, 0):
        P.glow(0.95, 0.25, 60, (255, 40, 40), 0.9)
    return img, dict(ground_v=0.86)


def place_highway(space, pal, rng, fire):
    img, P = _sky(space, pal, rng, fire)
    P.skyline(0.58, 140, 420, pal["far"], win=pal["window"], win_prob=0.03)
    P.haze(0.57, 0.1, pal["haze"], 0.45)
    P.rect(-0.07, 0.6, 1.07, 1.07, fill=mix(pal["road"], (0, 0, 0), 0.3))
    # rows of abandoned cars
    for row, (vg, sc) in enumerate([(0.66, 0.45), (0.72, 0.6), (0.8, 0.8)]):
        u = -0.05 + rng.uniform(0, 0.08)
        while u < 1.1:
            base = mix(pal["mid"], pal["haze"], 0.35 - row * 0.1)
            tint = rng.choice([(90, 30, 30), (30, 50, 80), (70, 70, 70), (40, 60, 40), (90, 80, 50)])
            col = mix(base, tint, 0.35)
            P.car(u, vg, sc, col, facing=rng.choice([-1, 1]), wrecked=rng.random() < 0.3)
            u += P.du(260 * sc) + P.du(rng.uniform(20, 120))
    P.line([(-0.07, 0.83), (1.07, 0.83)], mix(pal["road"], (200, 180, 120), 0.3), 4)
    if fire:
        P.glow(0.7, 0.72, 260, (230, 110, 30), 0.6)
    return img, dict(ground_v=0.92)


def place_forest(space, pal, rng, fire):
    img, P = _sky(space, pal, rng, fire, stars=True)
    layers = [(0.62, 160, 260, pal["far"]), (0.72, 260, 420, mix(pal["far"], pal["mid"], 0.5)),
              (0.84, 420, 640, pal["mid"]), (0.98, 650, 900, pal["near"])]
    for i, (vg, hmin, hmax, col) in enumerate(layers):
        u = -0.08
        while u < 1.1:
            P.tree(u, vg, rng.uniform(hmin, hmax), col)
            u += P.du(rng.uniform(40, 120) * (1 + i * 0.6))
        if i < 3:
            P.haze(vg - 0.03, 0.08, pal["haze"], 0.35)
    P.rect(-0.07, 0.86, 1.07, 1.07, fill=mix(pal["ground"], pal["near"], 0.5))
    P.poly([(0.38, 0.86), (0.62, 0.86), (0.85, 1.07), (0.15, 1.07)], mix(pal["ground"], pal["haze"], 0.15))
    # move near trees in front of path edges
    for u in (-0.04, 1.03):
        P.tree(u, 1.06, 950, pal["near"])
    return img, dict(ground_v=0.92)


def place_gas_station(space, pal, rng, fire):
    img, P = _sky(space, pal, rng, fire)
    u = -0.07
    while u < 1.08:
        P.tree(u, 0.7, rng.uniform(140, 240), pal["far"])
        u += P.du(rng.uniform(40, 90))
    P.rect(-0.07, 0.7, 1.07, 1.07, fill=pal["ground"])
    # store
    P.rect(0.58, 0.42, 1.04, 0.8, fill=pal["mid"])
    win_c = (190, 210, 170) if pal["lamp"] != (0, 0, 0) else (90, 96, 92)
    P.rect(0.62, 0.52, 0.98, 0.7, fill=win_c)
    for x in (0.7, 0.8, 0.9):
        P.rect(x, 0.55, x + 0.05, 0.7, fill=mix(win_c, pal["near"], 0.6))  # shelves
    P.glow(0.8, 0.64, 400, (120, 140, 100), 0.35 if pal["lamp"] != (0, 0, 0) else 0.0)
    # canopy
    P.rect(0.0, 0.32, 0.5, 0.38, fill=pal["near"])
    P.rect(0.0, 0.38, 0.5, 0.39, fill=(200, 40, 40))
    for x in (0.05, 0.44):
        P.rect(x, 0.39, x + 0.02, 0.82, fill=pal["near"])
    for x in (0.16, 0.3):
        P.rect(x, 0.62, x + 0.05, 0.82, fill=mix(pal["near"], pal["mid"], 0.5))
        P.rect(x + 0.01, 0.65, x + 0.04, 0.69, fill=(80, 120, 90))
    if pal["lamp"] != (0, 0, 0):
        P.glow(0.25, 0.42, 420, (210, 220, 200), 0.35)
    P.line([(0.54, 0.8), (0.54, 0.2)], pal["near"], 9)
    P.rect(0.5, 0.2, 0.58, 0.28, fill=(120, 40, 30))
    return img, dict(ground_v=0.88)


def place_apartment(space, pal, rng, fire):
    img, P = _room(space, pal, rng)
    _window_view(P, pal, 0.1, 0.2, 0.42, 0.6, fire, rng)
    if pal["light"] < 0.9:
        P.glow(0.26, 0.45, 520, (40, 50, 70) if not fire else (110, 50, 20), 0.5)
    # curtains
    P.rect(0.06, 0.16, 0.11, 0.66, fill=mix(pal["wall"], (90, 40, 40), 0.4))
    P.rect(0.41, 0.16, 0.46, 0.66, fill=mix(pal["wall"], (90, 40, 40), 0.4))
    # couch
    couch = mix(pal["wall"], (70, 60, 80), 0.5)
    P.rect(0.47, 0.66, 0.72, 0.8, fill=couch)
    P.rect(0.47, 0.6, 0.72, 0.7, fill=mix(couch, (0, 0, 0), 0.2))
    P.rect(0.46, 0.64, 0.49, 0.8, fill=mix(couch, (0, 0, 0), 0.3))
    P.rect(0.7, 0.64, 0.73, 0.8, fill=mix(couch, (0, 0, 0), 0.3))
    # picture + lamp
    P.rect(0.53, 0.3, 0.64, 0.44, fill=mix(pal["wall"], (0, 0, 0), 0.4))
    P.line([(0.76, 0.84), (0.76, 0.5)], (20, 20, 20), 5)
    P.poly([(0.735, 0.5), (0.785, 0.5), (0.775, 0.44), (0.745, 0.44)], (150, 130, 100))
    door = (0.82, 0.32, 0.95, 0.84)
    _door_frame(P, door)
    return img, dict(ground_v=0.86, door=door)


def place_hallway(space, pal, rng, fire):
    wall = mix(pal["wall"], (60, 66, 60), 0.3)
    img, P = _room(space, pal, rng, wall=wall, floor_v=0.82)
    vp = (0.55, 0.5)
    end = (0.47, 0.38, 0.63, 0.62)
    P.poly([(-0.07, -0.07), (end[0], end[1]), (end[0], end[3]), (-0.07, 1.07)], mix(wall, (0, 0, 0), 0.25))
    P.poly([(1.07, -0.07), (end[2], end[1]), (end[2], end[3]), (1.07, 1.07)], mix(wall, (0, 0, 0), 0.15))
    P.poly([(-0.07, 1.07), (end[0], end[3]), (end[2], end[3]), (1.07, 1.07)], pal["floor"])
    P.poly([(-0.07, -0.07), (end[0], end[1]), (end[2], end[1]), (1.07, -0.07)], mix(wall, (0, 0, 0), 0.5))
    P.rect(*end, fill=(6, 6, 8))
    # side doors in perspective
    for t in (0.35, 0.6, 0.78):
        x = 1.07 + (end[2] - 1.07) * t
        x2 = 1.07 + (end[2] - 1.07) * (t + 0.08)
        y0a, y1a = -0.07 + (end[1] + 0.07) * t + 0.12 * (1 - t), 1.07 + (end[3] - 1.07) * t
        y0b, y1b = -0.07 + (end[1] + 0.07) * (t + 0.08) + 0.12 * (1 - t - 0.08), 1.07 + (end[3] - 1.07) * (t + 0.08)
        P.poly([(x, y0a), (x2, y0b), (x2, y1b), (x, y1a)], (36, 28, 24))
    P.rect(0.52, 0.33, 0.58, 0.36, fill=(30, 200, 90))  # exit sign
    P.glow(0.55, 0.35, 120, (20, 140, 60), 0.6)
    for u in (0.3, 0.8):
        P.rect(u - 0.04, 0.0, u + 0.04, 0.02, fill=(200, 200, 180))
        P.glow(u, 0.03, 380, (160, 160, 140), 0.35 * pal["light"] + 0.1)
    door = (0.06, 0.28, 0.2, 0.82)
    _door_frame(P, door)
    return img, dict(ground_v=0.88, door=door, flicker=True)


def place_stairwell(space, pal, rng, fire):
    wall = (58, 58, 56) if pal["light"] > 0.9 else (34, 34, 36)
    img, P = _room(space, pal, rng, wall=wall, floor_v=0.84)
    step_c = mix(wall, (0, 0, 0), 0.35)
    for flight in range(3):
        y0 = 0.84 - flight * 0.28
        going_right = flight % 2 == 0
        for i in range(10):
            ux = (0.3 + i * 0.045) if going_right else (0.75 - i * 0.045)
            vy = y0 - i * 0.028
            P.rect(ux, vy - 0.028, ux + 0.045, vy, fill=step_c)
        a = (0.3, y0 - 0.12) if going_right else (0.75, y0 - 0.12)
        b = (0.75, y0 - 0.4) if going_right else (0.3, y0 - 0.4)
        P.line([a, b], (90, 90, 80), 5)
    P.rect(0.05, 0.3, 0.18, 0.84, fill=(40, 36, 32))
    P.rect(0.07, 0.42, 0.16, 0.5, fill=(200, 60, 40))
    P.glow(0.86, 0.12, 300, (180, 170, 140), 0.45)
    P.ellipse(0.86, 0.12, P.du(12), P.dv(12), fill=(240, 230, 190))
    return img, dict(ground_v=0.88, flicker=True)


def place_supermarket(space, pal, rng, fire):
    wall = mix(pal["wall"], (70, 72, 66), 0.4)
    img, P = _room(space, pal, rng, wall=wall, floor_v=0.8)
    for i in range(6):
        u = -0.04 + i * 0.2
        P.rect(u, 0.02, u + 0.12, 0.035, fill=(220, 220, 210) if rng.random() < 0.6 else (60, 60, 60))
        if rng.random() < 0.6:
            P.glow(u + 0.06, 0.05, 300, (150, 160, 150), 0.3)
    colors = [(150, 60, 50), (60, 110, 140), (170, 150, 60), (80, 130, 80), (140, 90, 140)]
    for u0 in (-0.05, 0.3, 0.66):
        P.rect(u0, 0.34, u0 + 0.3, 0.8, fill=mix(wall, (0, 0, 0), 0.5))
        for sv in (0.38, 0.5, 0.62, 0.72):
            P.rect(u0, sv + 0.075, u0 + 0.3, sv + 0.085, fill=mix(wall, (0, 0, 0), 0.7))
            x = u0 + 0.005
            while x < u0 + 0.29:
                if rng.random() < 0.6:
                    c = mix(rng.choice(colors), (0, 0, 0), 0.5)
                    w = P.du(rng.uniform(14, 30))
                    P.rect(x, sv + 0.075 - P.dv(rng.uniform(26, 60)), x + w, sv + 0.075, fill=c)
                    x += w + P.du(3)
                else:
                    x += P.du(40)
    for _ in range(14):
        u, v = rng.uniform(0, 1), rng.uniform(0.82, 0.98)
        P.rect(u, v, u + P.du(24), v + P.dv(14), fill=mix(rng.choice(colors), (0, 0, 0), 0.5))
    return img, dict(ground_v=0.9, flicker=True)


def place_bunker(space, pal, rng, fire):
    wall = (52, 52, 50)
    img, P = _room(space, pal, rng, wall=wall, floor_v=0.84)
    for row in range(10):
        v = 0.1 + row * 0.074
        off = 0.06 if row % 2 else 0
        P.line([(-0.07, v), (1.07, v)], mix(wall, (0, 0, 0), 0.25), 2)
        u = -0.07 + off
        while u < 1.07:
            P.line([(u, v), (u, v + 0.074)], mix(wall, (0, 0, 0), 0.25), 2)
            u += 0.12
    img2 = darken(img, 0.55)
    img.paste(img2)
    P = Painter(img, space, rng)
    # bunk bed + crates
    P.rect(0.66, 0.5, 0.94, 0.53, fill=(60, 50, 40))
    P.rect(0.66, 0.7, 0.94, 0.73, fill=(60, 50, 40))
    for x in (0.66, 0.93):
        P.rect(x, 0.45, x + 0.01, 0.84, fill=(40, 34, 28))
    P.rect(0.45, 0.72, 0.56, 0.84, fill=(90, 74, 44))
    P.rect(0.47, 0.64, 0.55, 0.72, fill=(80, 66, 40))
    door = (0.08, 0.3, 0.3, 0.84)
    P.rect(door[0] - 0.02, door[1] - 0.03, door[2] + 0.02, door[3], fill=(30, 30, 30))
    P.line([(0.62, 0.0), (0.62, 0.2)], (20, 20, 20), 2)
    P.ellipse(0.62, 0.21, P.du(12), P.dv(14), fill=(255, 220, 150))
    P.glow(0.62, 0.22, 520, (200, 160, 90), 0.5)
    return img, dict(ground_v=0.88, door=door, flicker=True, door_style="hatch")


def place_hospital(space, pal, rng, fire):
    wall = (70, 92, 84) if pal["light"] > 0.9 else (40, 56, 52)
    img, P = _room(space, pal, rng, wall=wall, floor_v=0.82)
    P.rect(-0.07, 0.55, 1.07, 0.6, fill=mix(wall, (255, 255, 255), 0.12))
    P.rect(0.4, 0.22, 0.47, 0.32, fill=(230, 230, 230))
    P.rect(0.425, 0.235, 0.445, 0.305, fill=(200, 40, 40))
    P.rect(0.41, 0.26, 0.46, 0.28, fill=(200, 40, 40))
    # gurney
    P.rect(0.58, 0.66, 0.88, 0.69, fill=(170, 175, 170))
    P.rect(0.58, 0.63, 0.88, 0.66, fill=(210, 214, 206))
    for x in (0.6, 0.86):
        P.line([(x, 0.69), (x, 0.8)], (120, 120, 120), 4)
        P.ellipse(x, 0.81, P.du(8), P.dv(8), fill=(30, 30, 30))
    for u in (0.25, 0.75):
        P.rect(u - 0.06, 0.0, u + 0.06, 0.02, fill=(220, 240, 230))
        P.glow(u, 0.03, 380, (120, 170, 150), 0.35)
    door = (0.06, 0.28, 0.2, 0.82)
    _door_frame(P, door, color=(30, 40, 38))
    return img, dict(ground_v=0.88, door=door, flicker=True)


def place_subway(space, pal, rng, fire):
    wall = (66, 70, 64) if pal["light"] > 0.9 else (38, 42, 40)
    img, P = _room(space, pal, rng, wall=wall, floor_v=0.78)
    for v in np.arange(0.05, 0.6, 0.04):
        P.line([(-0.07, v), (1.07, v)], mix(wall, (0, 0, 0), 0.2), 1)
    for u in np.arange(-0.07, 1.07, 0.03):
        P.line([(u, 0.0), (u, 0.6)], mix(wall, (0, 0, 0), 0.2), 1)
    P.rect(0.1, 0.22, 0.4, 0.3, fill=(20, 60, 120))
    P.rect(-0.07, 0.78, 1.07, 0.795, fill=(200, 170, 40))
    P.rect(-0.07, 0.95, 1.07, 1.07, fill=(10, 10, 12))
    # stopped train
    tc = (90, 96, 100) if pal["light"] > 0.9 else (50, 54, 58)
    P.rect(0.5, 0.3, 1.07, 0.76, fill=tc)
    for u in (0.54, 0.68, 0.82, 0.96):
        P.rect(u, 0.38, u + 0.1, 0.52, fill=(40, 50, 52))
    P.rect(0.5, 0.56, 1.07, 0.58, fill=(170, 40, 40))
    for u in (0.2, 0.75):
        P.glow(u, 0.02, 400, (150, 150, 130), 0.3)
    return img, dict(ground_v=0.88, flicker=True)


def place_school_gym(space, pal, rng, fire):
    wall = (92, 80, 64) if pal["light"] > 0.9 else (52, 44, 38)
    img, P = _room(space, pal, rng, wall=wall, floor_v=0.76)
    P.rect(-0.07, 0.76, 1.07, 1.07, fill=(120, 84, 46) if pal["light"] > 0.9 else (70, 50, 30))
    for i in range(12):
        v = 0.76 + (i / 12) ** 1.5 * 0.3
        P.line([(-0.07, v), (1.07, v)], (60, 40, 22), 1)
    # bleachers
    for i in range(6):
        P.rect(-0.07, 0.48 + i * 0.05, 0.3 - i * 0.03, 0.53 + i * 0.05, fill=mix(wall, (0, 0, 0), 0.35 + i * 0.04))
    # hoop
    P.rect(0.48, 0.22, 0.6, 0.32, fill=(230, 230, 230), outline=(40, 40, 40), width=4)
    P.line([(0.5, 0.34), (0.58, 0.34)], (220, 90, 30), 5)
    P.line([(0.54, 0.32), (0.54, 0.02)], (40, 40, 40), 4)
    # barricade: piled tables
    P.rect(0.66, 0.66, 0.8, 0.7, fill=(90, 70, 50))
    P.rect(0.68, 0.7, 0.7, 0.8, fill=(70, 55, 40))
    P.rect(0.76, 0.7, 0.78, 0.8, fill=(70, 55, 40))
    for u in (0.3, 0.75):
        P.glow(u, 0.02, 420, (170, 160, 130), 0.3)
    door = (0.82, 0.3, 0.98, 0.8)
    _door_frame(P, door)
    return img, dict(ground_v=0.86, door=door, door_style="double")


def place_black(space, pal, rng, fire):
    img = vgrad(space.Cw, space.Ch, (4, 5, 8), (12, 14, 18))
    P = Painter(img, space, rng)
    P.glow(0.5, 0.7, 700, (30, 34, 44), 0.8)
    if fire:
        P.glow(0.5, 0.9, 600, (140, 50, 15), 0.7)
    P.rect(-0.07, 0.88, 1.07, 1.07, fill=(8, 8, 10))
    return img, dict(ground_v=0.9)


PLACE_FUNCS = {
    "street": place_street, "rooftop": place_rooftop, "highway": place_highway,
    "forest": place_forest, "gas_station": place_gas_station, "apartment": place_apartment,
    "hallway": place_hallway, "stairwell": place_stairwell, "supermarket": place_supermarket,
    "bunker": place_bunker, "hospital": place_hospital, "subway": place_subway,
    "school_gym": place_school_gym, "black": place_black,
}
INDOOR = {"apartment", "hallway", "stairwell", "supermarket", "bunker", "hospital", "subway", "school_gym"}


def build(place, time, weather, fire, space, seed):
    pal = PALETTES.get(time, PALETTES["night"])
    rng = random.Random(seed)
    Painter.win2 = pal["window2"]
    Painter.win_off = pal["window_off"]
    img, info = PLACE_FUNCS[place](space, pal, rng, fire)
    info.setdefault("door", None)
    info.setdefault("flicker", False)
    info["indoor"] = place in INDOOR
    info["dark"] = time != "day" or place in ("bunker", "black", "stairwell")
    P = Painter(img, space, rng)
    if weather == "fog":
        for v in (0.55, 0.72, 0.88):
            P.haze(v, 0.14, pal["haze"], 0.45 if not info["indoor"] else 0.25)
    elif weather == "smoke":
        for v in (0.4, 0.6, 0.8):
            P.haze(v, 0.18, (70, 56, 46), 0.4)
    elif weather in ("rain", "storm") and not info["indoor"]:
        img = darken(img, 0.82)
    if pal["tint"]:  # soft color wash: warm on the left, cool on the right
        a = _np(img)
        x = np.linspace(0, 1, img.width, dtype=np.float32)[None, :, None]
        warm = np.array([210, 70, 140], np.float32)[None, None, :]
        cool = np.array([60, 110, 230], np.float32)[None, None, :]
        a = a * (1 - 0.16 * (1 - x)) + warm * 0.16 * (1 - x)
        a = a * (1 - 0.1 * x) + cool * 0.1 * x
        img = _img(a)
    img = img.filter(ImageFilter.GaussianBlur(radius=max(0.4, 0.45 * space.px)))
    return img, info
