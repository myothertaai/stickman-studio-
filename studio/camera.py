"""Camera moves. Every move returns (center_u, center_v, zoom) for a time t."""
import math

from .stickman import ease

ZMAX = {
    "wide": 1.04, "push_in": 1.22, "pull_out": 1.22, "pan_left": 1.06, "pan_right": 1.06,
    "close_up": 2.0, "extreme_close_up": 2.5, "shake": 1.08, "handheld": 1.07,
    "crash_zoom": 1.65, "tilt_up": 1.15,
}


def _noise(t, seed, freq):
    return (math.sin(t * freq * 1.7 + seed) * 0.5 + math.sin(t * freq * 2.9 + seed * 2.1) * 0.3
            + math.sin(t * freq * 5.3 + seed * 0.7) * 0.2)


def camera_at(move, t, dur, focus, seed=0):
    """focus = (u, v) of the main character's head."""
    k = ease(t / max(dur, 0.01))
    lin = max(0.0, min(1.0, t / max(dur, 0.01)))
    fu, fv = focus
    cu, cv, z = 0.5, 0.5, 1.0
    if move == "wide":
        z = 1.0 + 0.035 * lin
        cu = 0.5 + 0.01 * (lin - 0.5)
    elif move == "push_in":
        z = 1.0 + 0.2 * k
        cu = 0.5 + (fu - 0.5) * 0.6 * k
        cv = 0.5 + (fv + 0.1 - 0.5) * 0.6 * k
    elif move == "pull_out":
        z = 1.2 - 0.2 * k
        cu = 0.5 + (fu - 0.5) * 0.6 * (1 - k)
        cv = 0.5 + (fv + 0.1 - 0.5) * 0.6 * (1 - k)
    elif move == "pan_left":
        z = 1.05
        cu = 0.54 - 0.08 * k
    elif move == "pan_right":
        z = 1.05
        cu = 0.46 + 0.08 * k
    elif move == "close_up":
        z = 1.9 + 0.08 * lin
        cu, cv = fu, fv + 0.12
    elif move == "extreme_close_up":
        z = 2.4 + 0.08 * lin
        cu, cv = fu, fv + 0.03
    elif move == "shake":
        z = 1.07
        amp = 0.006
        cu = 0.5 + amp * _noise(t, seed, 9)
        cv = 0.5 + amp * _noise(t, seed + 3, 11)
    elif move == "handheld":
        z = 1.06
        cu = 0.5 + 0.005 * _noise(t, seed, 0.8)
        cv = 0.5 + 0.004 * _noise(t, seed + 5, 0.7)
    elif move == "crash_zoom":
        kk = ease(t / 0.35)
        z = 1.0 + 0.6 * kk
        cu = 0.5 + (fu - 0.5) * kk
        cv = 0.5 + (fv + 0.08 - 0.5) * kk
    elif move == "tilt_up":
        z = 1.12
        cv = 0.55 - 0.1 * k
    return cu, cv, z


def crop_box(space, cu, cv, z):
    """Canvas-pixel crop box for the camera (always inside the canvas)."""
    from .space import MARGIN
    h = space.Ch / (MARGIN * z)
    w = h * space.outW / space.outH
    cx, cy = space.X(cu), space.Y(cv)
    x0 = min(max(0.0, cx - w / 2), space.Cw - w)
    y0 = min(max(0.0, cy - h / 2), space.Ch - h)
    return x0, y0, x0 + w, y0 + h
