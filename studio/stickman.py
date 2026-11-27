"""Notebook-style stickmen and zombies, drawn procedurally with Pillow.

Every pose is a function of time, so characters breathe, walk, run, shake
and fall without any pre-made animation files.
"""
import math
import random

from PIL import Image, ImageDraw

from .catalog import COLORS

INK = (18, 18, 22)
PAPER = (238, 234, 222)

# Body proportions (multiplied by the character scale)
HEAD_R = 0.11
TORSO = 0.36
NECK_GAP = 0.025
THIGH = 0.24
SHIN = 0.23
UPPER_ARM = 0.18
FOREARM = 0.17
TOTAL = 1.06  # approx standing height in these units

TAU = math.tau


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# ----------------------------------------------------------------- poses
# Angles in radians. 0 = straight down, positive = rotate toward facing.
# Legs: h = thigh angle, k = knee bend. Arms: a = shoulder angle, e = elbow bend.

def base_pose():
    return dict(lean=0.0, tilt=0.0, hl=0.0, kl=0.05, hr=0.0, kr=0.05,
                al=-0.12, el=0.15, ar=0.12, er=0.2, rot=0.0, bob=0.0,
                dx=0.0, gaze=1.0, shake=0.0, box=False, flip=False, crouch=0.0)


def walk_cycle(p, t, freq, amp, knee, arm, lean=0.04, elbow=0.3):
    ph = t * freq * TAU
    s = math.sin(ph)
    p["hl"] = amp * s
    p["hr"] = -amp * s
    p["kl"] = 0.08 + knee * max(0.0, -math.sin(ph - 0.6))
    p["kr"] = 0.08 + knee * max(0.0, math.sin(ph - 0.6))
    p["al"] = -arm * s
    p["ar"] = arm * s
    p["el"] = elbow + 0.2 * max(0.0, s)
    p["er"] = elbow + 0.2 * max(0.0, -s)
    p["lean"] = lean
    p["bob"] = -abs(math.cos(ph)) * 0.025
    return p


def hero_pose(action, t, dur):
    p = base_pose()
    breath = math.sin(t * 1.3 * TAU / 2)
    if action in ("idle", "look_around", "talk", "turn", "point", "wave", "knock"):
        p["lean"] = 0.015 * breath
        p["al"] = -0.1 + 0.02 * breath
        p["ar"] = 0.1 - 0.02 * breath
        p["bob"] = 0.004 * breath
    if action == "look_around":
        p["gaze"] = 1.0 if math.sin(t * TAU / 2.4) > 0 else -1.0
        p["tilt"] = 0.08 * p["gaze"]
    elif action == "talk":
        g = math.sin(t * 3.1) + 0.5 * math.sin(t * 5.3)
        p["ar"] = 0.5 + 0.25 * g
        p["er"] = 1.2 + 0.3 * g
        p["tilt"] = 0.04 * math.sin(t * 2.0)
    elif action == "point":
        k = ease(t / 0.4)
        p["ar"] = 0.12 + (1.45 - 0.12) * k
        p["er"] = 0.05
        p["lean"] = 0.04 * k
    elif action == "wave":
        p["ar"] = 2.75
        p["er"] = 0.5 + 0.5 * math.sin(t * 9)
    elif action == "knock":
        hit = abs(math.sin(t * 7.0))
        p["ar"] = 1.25 + 0.25 * hit
        p["er"] = 0.9 - 0.5 * hit
        p["lean"] = 0.05
    elif action == "turn":
        p["flip"] = t > dur * 0.5
    elif action == "walk":
        walk_cycle(p, t, 0.95, 0.42, 0.55, 0.38)
    elif action == "run":
        walk_cycle(p, t, 1.7, 0.85, 1.35, 0.95, lean=0.24, elbow=1.35)
        p["bob"] = -abs(math.cos(t * 1.7 * TAU)) * 0.05
    elif action == "sneak":
        walk_cycle(p, t, 0.6, 0.35, 0.5, 0.15, lean=0.35, elbow=1.1)
        p["crouch"] = 0.55
        p["al"], p["ar"] = 0.5, 0.7
    elif action in ("crouch", "hide"):
        p["crouch"] = 1.0
        p["lean"] = 0.38
        p["al"], p["el"] = 0.55, 1.0
        p["ar"], p["er"] = 0.75, 1.0
        if action == "hide":
            p["al"], p["el"] = 2.6, 1.9
            p["ar"], p["er"] = 2.8, 1.9
            p["lean"] = 0.55
            p["tilt"] = 0.3
            p["shake"] = 1.0
    elif action == "panic":
        p["al"] = -2.5 + 0.35 * math.sin(t * 11)
        p["ar"] = 2.5 + 0.35 * math.sin(t * 11 + 1.5)
        p["el"], p["er"] = 0.5, 0.5
        p["bob"] = -abs(math.sin(t * 6)) * 0.03
        p["hl"] = 0.15 * math.sin(t * 6)
        p["hr"] = -0.15 * math.sin(t * 6)
        p["kl"] = p["kr"] = 0.25
    elif action == "push":
        p["lean"] = 0.42 + 0.03 * math.sin(t * 4)
        p["al"], p["el"] = 1.25, 0.25
        p["ar"], p["er"] = 1.35, 0.2
        p["hl"], p["kl"] = -0.45, 0.1
        p["hr"], p["kr"] = 0.4, 0.5
        p["shake"] = 0.35
    elif action == "carry":
        walk_cycle(p, t, 0.8, 0.35, 0.45, 0.0)
        p["al"], p["el"] = 0.9, 0.9
        p["ar"], p["er"] = 1.0, 0.85
        p["box"] = True
    elif action == "shiver":
        p["al"], p["el"] = 0.55, 2.3
        p["ar"], p["er"] = 0.75, 2.2
        p["lean"] = 0.08
        p["tilt"] = 0.12
        p["shake"] = 0.6
    elif action == "sit":
        p["crouch"] = 0.0
        p["hl"], p["kl"] = 1.25, 2.55
        p["hr"], p["kr"] = 1.35, 2.6
        p["lean"] = 0.18 + 0.01 * breath
        p["al"], p["el"] = 1.0, 0.6
        p["ar"], p["er"] = 1.1, 0.55
        p["sitting"] = True
    elif action == "lie":
        p["rot"] = -math.pi / 2
        p["al"], p["ar"] = 0.4, -0.2
        p["bob"] = 0.002 * breath
    elif action == "fall":
        k = ease(t / 0.55)
        p["rot"] = -math.pi / 2 * k
        p["al"] = -0.12 - 2.2 * k
        p["ar"] = 0.12 + 1.0 * k
        p["hr"] = 0.5 * k
        p["kr"] = 0.4 * k
    elif action == "wake_up":
        k = ease((t - dur * 0.25) / 0.35)
        lie_rot = -math.pi / 2
        if k <= 0:
            p["rot"] = lie_rot
        else:
            # rotate from lying to sitting
            p["rot"] = lie_rot * (1 - k)
            p["hl"], p["kl"] = 1.4 * k, 0.4 * k
            p["hr"], p["kr"] = 1.45 * k, 0.45 * k
            p["lean"] = 0.15 * k
            p["al"], p["ar"] = -0.9 * k, 1.2 * k
            p["sitting"] = k > 0.5
    return p


def zombie_pose(action, t, seed):
    p = base_pose()
    r = random.Random(seed)
    off = r.uniform(0, 10)
    t2 = t + off
    p["tilt"] = 0.35 + 0.08 * math.sin(t2 * 1.1)
    if action in ("shamble", "sway", "reach"):
        if action == "shamble":
            walk_cycle(p, t2, 0.55, 0.32, 0.4, 0.0, lean=0.22)
            p["hl"] *= 1.2  # limp
        else:
            p["lean"] = 0.2 + 0.05 * math.sin(t2 * 1.4)
            p["dx"] = 0.01 * math.sin(t2 * 1.4)
        lift = 1.85 if action == "reach" else 1.45
        p["al"] = lift - 0.1 + 0.12 * math.sin(t2 * 2.0)
        p["ar"] = lift + 0.12 * math.sin(t2 * 2.3)
        p["el"], p["er"] = 0.15, 0.1
    elif action == "bang":
        hit = abs(math.sin(t * math.pi / 0.9))  # one hit every 0.9 s
        p["lean"] = 0.3
        p["al"], p["el"] = 1.3 + 0.55 * hit, 0.6 - 0.4 * hit
        p["ar"], p["er"] = 1.4 + 0.55 * hit, 0.5 - 0.4 * hit
        p["hl"], p["hr"] = -0.2, 0.25
    elif action == "chase":
        walk_cycle(p, t2, 1.5, 0.75, 1.1, 0.0, lean=0.35)
        p["al"], p["el"] = 1.55 + 0.1 * math.sin(t2 * 9), 0.1
        p["ar"], p["er"] = 1.6 + 0.1 * math.sin(t2 * 9 + 1), 0.1
    return p


# ----------------------------------------------------------- skeleton

def solve(p, scale, facing):
    """Return dict of joint positions in local px, ground at y=0, x=0 under hips."""
    f = -facing if p.get("flip") else facing
    S = scale
    lean = p["lean"]
    crouch = p.get("crouch", 0.0)
    hl, hr = p["hl"], p["hr"]
    kl, kr = p["kl"], p["kr"]
    if crouch:
        hl += 1.3 * crouch
        hr += 1.15 * crouch
        kl += 2.2 * crouch
        kr += 2.0 * crouch

    def leg(h, k):
        knee = (math.sin(h) * THIGH * S * f, math.cos(h) * THIGH * S)
        foot = (knee[0] + math.sin(h - k) * SHIN * S * f,
                knee[1] + math.cos(h - k) * SHIN * S)
        return knee, foot

    hip = (0.0, 0.0)
    kL, fL = leg(hl, kl)
    kR, fR = leg(hr, kr)
    neck = (math.sin(lean) * TORSO * S * f, -math.cos(lean) * TORSO * S)
    tilt = lean + p["tilt"]
    hc = (neck[0] + math.sin(tilt) * (NECK_GAP + HEAD_R) * S * f,
          neck[1] - math.cos(tilt) * (NECK_GAP + HEAD_R) * S)
    sh = (neck[0] - math.sin(lean) * 0.04 * S * f, neck[1] + math.cos(lean) * 0.04 * S)

    def arm(a, e):
        a2 = a + lean * 0.5
        el = (sh[0] + math.sin(a2) * UPPER_ARM * S * f, sh[1] + math.cos(a2) * UPPER_ARM * S)
        ha = (el[0] + math.sin(a2 + e) * FOREARM * S * f, el[1] + math.cos(a2 + e) * FOREARM * S)
        return el, ha

    eL, hL = arm(p["al"], p["el"])
    eR, hR = arm(p["ar"], p["er"])
    J = dict(hip=hip, kL=kL, fL=fL, kR=kR, fR=fR, neck=neck, head=hc, sh=sh,
             eL=eL, hL=hL, eR=eR, hR=hR)

    # put lowest point on the ground
    pts = [J["fL"], J["fR"], J["kL"], J["kR"], J["hip"]]
    low = max(pt[1] for pt in pts)
    J = {k: (v[0], v[1] - low) for k, v in J.items()}

    rot = p["rot"] * f
    if rot:
        px = (J["fL"][0] + J["fR"][0]) / 2
        c, s_ = math.cos(rot), math.sin(rot)
        J = {k: (px + (v[0] - px) * c - v[1] * s_, (v[0] - px) * s_ + v[1] * c) for k, v in J.items()}
        low = max(v[1] for k, v in J.items() if k != "head")
        low = max(low, J["head"][1] + HEAD_R * S * 0.9)
        J = {k: (v[0], v[1] - low) for k, v in J.items()}
    J["_f"] = f
    J["_tilt"] = tilt
    return J


# ------------------------------------------------------------ drawing

def parse_accessories(items):
    out = []
    for it in items or []:
        it = str(it).strip().lower().replace(" ", "_")
        if "_" in it:
            color, item = it.split("_", 1)
            if color not in COLORS:
                color, item = None, it
        else:
            color, item = None, it
        out.append((item, COLORS.get(color, (200, 60, 60)) if color else None))
    return out


def _cap(d, pt, w, color):
    r = w / 2
    d.ellipse([pt[0] - r, pt[1] - r, pt[0] + r, pt[1] + r], fill=color)


def _poly(d, pts, color, w):
    d.line(pts, fill=color, width=max(1, int(round(w))), joint="curve")
    _cap(d, pts[0], w, color)
    _cap(d, pts[-1], w, color)


class Actor:
    """A hero/companion or a zombie placed in a scene."""

    def __init__(self, kind, action, u, facing, scale, face="neutral", accessories=None,
                 seed=0, speed=None, depth=0.0, name=""):
        self.kind = kind  # "hero" or "zombie"
        self.action = action
        self.u0 = u
        self.facing = facing
        self.scale = scale
        self.face = face
        self.acc = parse_accessories(accessories)
        self.seed = seed
        self.depth = depth  # bigger = further back (drawn first)
        self.name = name
        if speed is None:
            speed = {"walk": 0.05, "run": 0.11, "sneak": 0.03, "carry": 0.045,
                     "shamble": 0.025, "chase": 0.09}.get(action, 0.0)
        self.speed = speed
        self.rng = random.Random(seed)

    def u_at(self, t):
        return self.u0 + self.speed * t * self.facing

    def pose(self, t, dur):
        if self.kind == "zombie":
            return zombie_pose(self.action, t, self.seed)
        p = hero_pose(self.action, t, dur)
        if any(item == "flashlight" for item, _ in self.acc) and self.action in (
                "idle", "walk", "sneak", "look_around", "crouch", "turn", "talk"):
            p["ar"], p["er"] = 1.2 + 0.03 * math.sin(t * 1.7), 0.15
        return p

    def head_pos(self, space, t, dur, ground_v):
        p = self.pose(t, dur)
        J = solve(p, self.scale, self.facing)
        x = space.X(self.u_at(t)) + p["dx"] * self.scale
        y = space.Y(ground_v - self.depth * 0.06)
        return (x + J["head"][0], y + J["head"][1])

    # -------------------------------------------------------------
    def draw(self, d, space, t, dur, ground_v, offset, frame_idx, dark=False, overlay=None, rim=False):
        p = self.pose(t, dur)
        S = self.scale
        J = solve(p, S, self.facing)
        f = J["_f"]
        gx = space.X(self.u_at(t)) + p["dx"] * S - offset[0]
        gy = space.Y(ground_v - self.depth * 0.06) + p["bob"] * S - offset[1]
        if p["shake"]:
            gx += math.sin(t * 47 + self.seed) * 0.006 * S * p["shake"]

        def P(k):
            x, y = J[k]
            return (gx + x, gy + y)

        img = d._image
        # soft contact shadow
        if p["rot"] == 0:
            fx = (P("fL")[0] + P("fR")[0]) / 2
            soft_ellipse(img, fx, gy - p["bob"] * S, 0.2 * S, 0.028 * S, 0.35)
        if self.kind == "zombie":
            self._draw_body(d, P, J, S, f, p, t, ZOMBIE_LOOK, rim=False)
        else:
            self._draw_body(d, P, J, S, f, p, t, self._look(), rim=rim, dark=dark, overlay=overlay)

    def _look(self):
        acc = {item: color for item, color in self.acc}
        top = acc.get("hoodie") or acc.get("jacket") or DEFAULT_SHIRTS[self.seed % len(DEFAULT_SHIRTS)]
        return dict(head=HEAD, feature=FEATURE, top=top, pants=PANTS, shoes=SHOES, hands=HEAD,
                    acc=acc, hood="hoodie" in acc, zombie=False)

    def _draw_body(self, d, P, J, S, f, p, t, look, rim=False, dark=False, overlay=None):
        r = HEAD_R * S * 1.08
        armW = max(3, int(0.052 * S))
        legW = max(3, int(0.058 * S))
        top = look["top"]
        back_top = shade(top, 0.72)
        pants = look["pants"]
        acc = look["acc"]
        hx, hy = P("head")
        sh, hip, neck = P("sh"), P("hip"), P("neck")
        # torso polygon (jacket)
        ang = math.atan2(neck[1] - hip[1], neck[0] - hip[0])
        nx, ny = -math.sin(ang), math.cos(ang)
        ws, wh = 0.075 * S, 0.065 * S
        top_pt = ((sh[0] + neck[0]) / 2, (sh[1] + neck[1]) / 2)
        torso = [(top_pt[0] + nx * ws, top_pt[1] + ny * ws), (top_pt[0] - nx * ws, top_pt[1] - ny * ws),
                 (hip[0] - nx * wh, hip[1] - ny * wh + 0.03 * S), (hip[0] + nx * wh, hip[1] + ny * wh + 0.03 * S)]

        if rim:  # warm rim-light outline like modern explainer animations
            o = -f * 0.018 * S
            rc = (244, 170, 80)
            d.ellipse([hx - r + o, hy - r - 0.006 * S, hx + r + o, hy + r], fill=rc)
            d.polygon([(x + o, y) for x, y in torso], fill=rc)

        # backpack / long hair / hood behind body
        if "backpack" in acc:
            c = acc["backpack"]
            bx = (sh[0] + hip[0]) / 2 - f * 0.085 * S
            by = (sh[1] + hip[1]) / 2 - 0.01 * S
            d.rounded_rectangle([bx - 0.065 * S, by - 0.11 * S, bx + 0.065 * S, by + 0.1 * S], radius=0.03 * S, fill=c)
            d.rounded_rectangle([bx - 0.045 * S, by + 0.0 * S, bx + 0.045 * S, by + 0.07 * S], radius=0.015 * S, fill=shade(c, 0.8))
        if "long_hair" in acc:
            d.rounded_rectangle([hx - f * 0.55 * r - 0.75 * r, hy - 0.4 * r, hx - f * 0.55 * r + 0.75 * r, hy + 2.3 * r],
                                radius=0.6 * r, fill=look["head"])
        if look.get("hood"):
            cx = hx - f * 0.42 * r
            d.ellipse([cx - r * 0.95, hy - r * 0.95, cx + r * 0.95, hy + r * 1.5], fill=shade(top, 0.92))
            d.polygon([(cx - r * 0.6, hy + r * 0.6), (cx + r * 0.6, hy + r * 0.6), (neck[0], neck[1] + 0.06 * S)], fill=shade(top, 0.92))

        # back leg + back arm
        _poly(d, [hip, P("kL"), P("fL")], shade(pants, 0.75), legW)
        self._shoe(d, P("kL"), P("fL"), f, S, shade(look["shoes"], 0.8))
        _poly(d, [sh, P("eL"), P("hL")], back_top, armW)
        _cap(d, P("hL"), armW * 1.05, shade(look["hands"], 0.9) if look["zombie"] else look["hands"])
        # front leg
        _poly(d, [hip, P("kR"), P("fR")], pants, legW)
        self._shoe(d, P("kR"), P("fR"), f, S, look["shoes"])
        # torso
        d.polygon(torso, fill=top)
        if look["zombie"]:  # torn shirt hem
            hx0, hy0 = torso[2]
            hx1, hy1 = torso[3]
            for k in range(4):
                tx = hx0 + (hx1 - hx0) * (k + 0.5) / 4
                ty = hy0 + (hy1 - hy0) * (k + 0.5) / 4
                d.polygon([(tx - 0.02 * S, ty - 0.01 * S), (tx + 0.02 * S, ty - 0.01 * S), (tx, ty + 0.035 * S)], fill=top)
        else:  # zipper line
            d.line([((torso[0][0] + torso[1][0]) / 2 + f * 0.02 * S, (torso[0][1] + torso[1][1]) / 2 + 0.03 * S),
                    ((torso[2][0] + torso[3][0]) / 2 + f * 0.02 * S, (torso[2][1] + torso[3][1]) / 2 - 0.01 * S)],
                   fill=shade(top, 1.25), width=max(1, int(0.008 * S)))
        if "scarf" in acc:
            c = acc["scarf"]
            d.ellipse([neck[0] - 0.06 * S, neck[1] - 0.01 * S, neck[0] + 0.06 * S, neck[1] + 0.045 * S], fill=c)
            _poly(d, [(neck[0] - f * 0.02 * S, neck[1] + 0.03 * S), (neck[0] - f * 0.05 * S, neck[1] + 0.12 * S)], c, 0.035 * S)
        # head
        d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=look["head"])
        if not look["zombie"]:  # shine on the head
            d.arc([hx - r * 0.72, hy - r * 0.78, hx + r * 0.72, hy + r * 0.6], 200 if f > 0 else 250, 250 if f > 0 else 300,
                  fill=(88, 88, 96), width=max(2, int(0.16 * r)))
        if "bun" in acc:
            bx = hx - f * 0.7 * r
            d.ellipse([bx - 0.42 * r, hy - 1.25 * r, bx + 0.42 * r, hy - 0.45 * r], fill=look["head"])
        self._face(d, hx, hy, r, f * p["gaze"], S, t, look)
        self._head_acc(d, acc, hx, hy, r, f, S)
        # front arm on top
        if p.get("box"):
            mx = (P("hL")[0] + P("hR")[0]) / 2
            my = (P("hL")[1] + P("hR")[1]) / 2
            bw = 0.1 * S
            d.rectangle([mx - bw, my - bw * 1.3, mx + bw, my + bw * 0.3], fill=(176, 126, 74))
            d.rectangle([mx - bw, my - bw * 1.3, mx + bw, my - bw * 1.05], fill=(150, 104, 58))
        _poly(d, [sh, P("eR"), P("hR")], top, armW)
        _cap(d, P("hR"), armW * 1.1, look["hands"])
        if "flashlight" in acc:
            hx3, hy3 = P("hR")
            ex, ey = P("eR")
            a2 = math.atan2(hy3 - ey, hx3 - ex)
            tip = (hx3 + math.cos(a2) * 0.06 * S, hy3 + math.sin(a2) * 0.06 * S)
            _poly(d, [(hx3, hy3), tip], (70, 72, 80), 0.035 * S)
            if dark and overlay is not None:
                overlay.append(("cone", tip, a2, S))

    def _shoe(self, d, knee, foot, f, S, color):
        x, y = foot
        d.rounded_rectangle([min(x - f * 0.02 * S, x + f * 0.07 * S), y - 0.025 * S,
                             max(x - f * 0.02 * S, x + f * 0.07 * S), y + 0.012 * S], radius=0.015 * S, fill=color)

    def _face(self, d, hx, hy, r, g, S, t, look):
        F = look["feature"]
        face = "zombie" if look["zombie"] else self.face
        ex = hx + g * 0.36 * r
        ey = hy - 0.06 * r
        e1 = (ex - 0.2 * r, ey)
        e2 = (ex + 0.22 * r, ey)
        lw = max(2, int(0.09 * r))
        blink = face not in ("shocked", "zombie") and (t + self.seed * 0.37) % 3.7 < 0.11
        if face == "zombie":
            for e in (e1, e2):
                er = 0.13 * r
                d.ellipse([e[0] - er, e[1] - er, e[0] + er, e[1] + er], fill=(236, 232, 200))
                pr = er * 0.45
                d.ellipse([e[0] - pr + g * er * 0.2, e[1] - pr, e[0] + pr + g * er * 0.2, e[1] + pr], fill=(220, 40, 30))
            my = hy + 0.42 * r
            pts = [(ex - 0.22 * r + k * 0.088 * r, my + (0.05 * r if k % 2 else -0.04 * r)) for k in range(6)]
            d.line(pts, fill=(25, 30, 22), width=lw)
            return
        if blink:
            for e in (e1, e2):
                d.line([(e[0] - 0.09 * r, e[1]), (e[0] + 0.09 * r, e[1])], fill=F, width=lw)
        else:
            if face in ("scared", "shocked"):
                ew, eh = (0.15 * r, 0.19 * r) if face == "scared" else (0.17 * r, 0.21 * r)
            elif face == "determined":
                ew, eh = 0.13 * r, 0.1 * r
            elif face == "whisper":
                ew, eh = 0.1 * r, 0.12 * r
            else:
                ew, eh = 0.11 * r, 0.15 * r
            for e in (e1, e2):
                d.ellipse([e[0] - ew, e[1] - eh, e[0] + ew, e[1] + eh], fill=F)
                pr = min(ew, eh) * (0.4 if face == "shocked" else 0.55)
                px = e[0] + g * ew * 0.25
                d.ellipse([px - pr, e[1] - pr, px + pr, e[1] + pr], fill=look["head"])
            if face == "determined":  # cut the top of the eyes = narrowed
                for e in (e1, e2):
                    d.rectangle([e[0] - ew * 1.2, e[1] - eh * 1.3, e[0] + ew * 1.2, e[1] - eh * 0.25], fill=look["head"])
        by = ey - 0.3 * r
        bw = 0.13 * r
        if face in ("scared", "sad", "whisper"):
            d.line([(e1[0] - bw, by + 0.02 * r), (e1[0] + bw, by - 0.08 * r)], fill=F, width=lw)
            d.line([(e2[0] - bw, by - 0.08 * r), (e2[0] + bw, by + 0.02 * r)], fill=F, width=lw)
        elif face == "determined":
            d.line([(e1[0] - bw, by - 0.02 * r), (e1[0] + bw, by + 0.1 * r)], fill=F, width=lw)
            d.line([(e2[0] - bw, by + 0.1 * r), (e2[0] + bw, by - 0.02 * r)], fill=F, width=lw)
        elif face == "shocked":
            d.arc([e1[0] - bw, by - 0.12 * r, e1[0] + bw, by + 0.04 * r], 200, 340, fill=F, width=lw)
            d.arc([e2[0] - bw, by - 0.12 * r, e2[0] + bw, by + 0.04 * r], 200, 340, fill=F, width=lw)
        mx = ex + g * 0.02 * r
        my = hy + 0.42 * r
        if face == "scared":
            pts = [(mx - 0.16 * r + k * 0.064 * r, my + (0.025 * r if k % 2 else -0.02 * r)) for k in range(6)]
            d.line(pts, fill=F, width=lw)
            dx = hx - g * 0.55 * r  # sweat drop
            d.polygon([(dx, hy - 0.75 * r), (dx - 0.07 * r, hy - 0.52 * r), (dx + 0.07 * r, hy - 0.52 * r)], fill=(120, 190, 255))
            d.ellipse([dx - 0.07 * r, hy - 0.6 * r, dx + 0.07 * r, hy - 0.46 * r], fill=(120, 190, 255))
        elif face == "shocked":
            d.ellipse([mx - 0.12 * r, my - 0.1 * r, mx + 0.12 * r, my + 0.16 * r], outline=F, width=lw)
        elif face == "sad":
            d.arc([mx - 0.17 * r, my, mx + 0.17 * r, my + 0.22 * r], 200, 340, fill=F, width=lw)
        elif face == "relieved":
            d.arc([mx - 0.18 * r, my - 0.18 * r, mx + 0.18 * r, my + 0.1 * r], 20, 160, fill=F, width=lw)
        elif face == "whisper":
            d.ellipse([mx - 0.05 * r, my - 0.03 * r, mx + 0.05 * r, my + 0.06 * r], outline=F, width=max(1, lw - 1))
        elif face == "determined":
            d.line([(mx - 0.12 * r, my + 0.02 * r), (mx + 0.12 * r, my)], fill=F, width=lw)
        else:
            d.arc([mx - 0.13 * r, my - 0.1 * r, mx + 0.13 * r, my + 0.06 * r], 30, 150, fill=F, width=lw)

    def _head_acc(self, d, acc, hx, hy, r, f, S):
        lw = max(2, int(0.08 * r))
        if "glasses" in acc:
            ex = hx + f * 0.36 * r
            ey = hy - 0.06 * r
            gr = 0.2 * r
            for cx in (ex - 0.2 * r, ex + 0.22 * r):
                d.ellipse([cx - gr, ey - gr, cx + gr, ey + gr], outline=(225, 225, 230), width=lw)
        if "bandana" in acc:
            c = acc["bandana"]
            y = hy - 0.55 * r
            d.line([(hx - r * 0.97, y + 0.12 * r), (hx + r * 0.97, y + 0.02 * r)], fill=c, width=max(3, int(0.28 * r)))
            kx = hx - f * r * 0.95
            d.line([(kx, y + 0.1 * r), (kx - f * 0.4 * r, y + 0.5 * r)], fill=c, width=max(2, int(0.13 * r)))
            d.line([(kx, y + 0.1 * r), (kx - f * 0.5 * r, y + 0.18 * r)], fill=c, width=max(2, int(0.13 * r)))
        if "cap" in acc:
            c = acc["cap"]
            d.chord([hx - r * 1.04, hy - r * 1.1, hx + r * 1.04, hy + r * 0.85], 180, 360, fill=c)
            by = hy - 0.14 * r
            d.line([(hx + f * 0.3 * r, by), (hx + f * 1.5 * r, by + 0.05 * r)], fill=shade(c, 0.85), width=max(3, int(0.2 * r)))
        if "hat" in acc:
            c = acc["hat"]
            d.line([(hx - 1.55 * r, hy - 0.55 * r), (hx + 1.55 * r, hy - 0.55 * r)], fill=c, width=max(3, int(0.22 * r)))
            d.rounded_rectangle([hx - 0.78 * r, hy - 1.4 * r, hx + 0.78 * r, hy - 0.58 * r], radius=0.15 * r, fill=c)
        if "headphones" in acc:
            c = acc["headphones"]
            d.arc([hx - r * 1.15, hy - r * 1.18, hx + r * 1.15, hy + r * 0.9], 190, 350, fill=c, width=max(3, int(0.16 * r)))
            ex = hx - f * 0.12 * r
            d.ellipse([ex - 0.24 * r, hy - 0.2 * r, ex + 0.24 * r, hy + 0.32 * r], fill=c)


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def soft_ellipse(img, cx, cy, rx, ry, alpha):
    x0, y0, x1, y1 = int(cx - rx), int(cy - ry), int(cx + rx) + 1, int(cy + ry) + 1
    x0c, y0c = max(0, x0), max(0, y0)
    x1c, y1c = min(img.width, x1), min(img.height, y1)
    if x1c <= x0c or y1c <= y0c:
        return
    mask = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, x1 - x0 - 1, y1 - y0 - 1], fill=int(255 * alpha))
    mask = mask.crop((x0c - x0, y0c - y0, x1c - x0, y1c - y0))
    region = img.crop((x0c, y0c, x1c, y1c))
    dark = Image.new("RGB", region.size, (10, 8, 20))
    img.paste(Image.composite(dark, region, mask), (x0c, y0c))


HEAD = (14, 14, 18)
FEATURE = (244, 236, 218)
PANTS = (44, 46, 58)
SHOES = (228, 228, 232)
DEFAULT_SHIRTS = [(70, 90, 130), (120, 70, 90), (80, 110, 90), (130, 110, 80)]
ZOMBIE_LOOK = dict(head=(78, 102, 72), feature=(236, 232, 200), top=(92, 84, 74), pants=(52, 50, 48),
                   shoes=(40, 38, 36), hands=(78, 102, 72), acc={}, hood=False, zombie=True)


def draw_cone(img, tip, ang, S, strength=70):
    """Soft flashlight beam (only used in dark scenes)."""
    L = 0.9 * S
    spread = 0.32
    p1 = tip
    p2 = (tip[0] + math.cos(ang - spread) * L, tip[1] + math.sin(ang - spread) * L)
    p3 = (tip[0] + math.cos(ang + spread) * L, tip[1] + math.sin(ang + spread) * L)
    xs = [p1[0], p2[0], p3[0]]
    ys = [p1[1], p2[1], p3[1]]
    x0, y0 = int(max(0, min(xs))), int(max(0, min(ys)))
    x1, y1 = int(min(img.width, max(xs))), int(min(img.height, max(ys)))
    if x1 <= x0 or y1 <= y0:
        return
    mask = Image.new("L", (x1 - x0, y1 - y0), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(x - x0, y - y0) for x, y in (p1, p2, p3)], fill=strength)
    region = img.crop((x0, y0, x1, y1))
    light = Image.new("RGB", region.size, (255, 236, 170))
    region = Image.composite(light, region, mask)
    img.paste(region, (x0, y0))
