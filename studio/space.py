"""Coordinate helpers.

Scenes are written in normalized coordinates of the *wide* frame:
u = 0 (left edge) .. 1 (right edge), v = 0 (top) .. 1 (bottom).
The canvas is bigger than the wide frame so the camera can pan and zoom
without ever showing an edge, and it is rendered at higher resolution for
close-ups so they stay sharp.
"""

MARGIN = 1.12  # canvas is 12% bigger than the wide frame


class Space:
    def __init__(self, W, H, zmax=1.0):
        # Output size. Vertical videos are framed from a wide 16:9 world
        # (the camera follows the main character), like a real vertical edit.
        self.outW, self.outH = W, H
        self.vertical = H > W
        if self.vertical:
            W = int(round(H * 16 / 9))
            zmax = min(zmax, 1.8)
        self.W, self.H = W, H
        self.zmax = max(1.0, min(zmax, 2.5))
        R = MARGIN * self.zmax
        self.Cw = int(round(W * R))
        self.Ch = int(round(H * R))
        self.Fw = self.Cw / MARGIN  # wide-frame width in canvas px
        self.Fh = self.Ch / MARGIN
        self.ox = (self.Cw - self.Fw) / 2
        self.oy = (self.Ch - self.Fh) / 2
        self.portrait = H > W
        # Size unit: 1.0 == wide-frame height for landscape, width for portrait
        self.B = self.Fw if self.portrait else self.Fh
        # pixels per "1080p pixel" — use for line widths
        self.px = self.B / 1080.0

    def P(self, u, v):
        return (self.ox + u * self.Fw, self.oy + v * self.Fh)

    def X(self, u):
        return self.ox + u * self.Fw

    def Y(self, v):
        return self.oy + v * self.Fh

    def U(self, x):
        return (x - self.ox) / self.Fw

    def V(self, y):
        return (y - self.oy) / self.Fh

    @property
    def char_height(self):
        return self.B * (0.42 if self.portrait else 0.32)
