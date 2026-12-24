# Graph card inside a Tooly Box: Tooly's Graph panel, redrawn
# Map: [LOOK] [STATE] [MOTION] [FIT] [GRAPH] [DOCK] [TILES] [APPLY] [TOAST] [DRAW] [ACTIONS] [MOUSE]
# Sizes and colours are Tooly's (css/graph/mochi-graph.css). Design units: the card is 288 wide,
# y goes down, and the whole card scales to fit the box.
# Feel numbers: [MOTION]. Toolbar buttons: DOCK list. Tile size: COLS / TILE_H / ICON.
import math
import re
import time
import bpy
from . import easing
from .pages import graph as library
from .pages import saved
from . import texicons
from .wheel import shapes
from .wheel.motion import SPRING
from .wheel.shapes import hexc

# ===== [LOOK] =====
CARD_BG = hexc('#0c0c0c')        # DNYX mode: black card
ON_CARD = hexc('#FFF4E3')        # DNYX mode: cream words
BOX_BG = hexc('#1d1d1d')
BAND_BG = hexc('#252525')        # #1d1d1d + 3.5% white
BAND_LINE = hexc('#383833')
GRID = hexc('#2b2b28')
DIAG = hexc('#4a4a45')
PINK = hexc('#ff9fcf')
BLUE = hexc('#2FA8FF')
CURVE = hexc('#f4f1ea')
TRACK = hexc('#d9d9d9')
WHITE = hexc('#ffffff')
TILE = hexc('#fff5fa')
TILE_LIP = hexc('#d27aa6')
INK = hexc('#1b1b1a')
BLACK = hexc('#000000')
GREEN = hexc('#59DF47')
GREEN_LIP = hexc('#4e9d33')
RED = hexc('#ff4a4a')
RED_LIP = hexc('#a82f2f')
DOCK_BG = hexc('#2a2a2a')
DOCK_HOVER = hexc('#3b3b3b')     # #2a2a2a + 8% white
DOCK_INK = hexc('#e8e8e8')
DOCK_OFF = hexc('#6a6a6a')       # Nothing to undo / redo

W = 288                                   # Card width
PAD, TOP = 12, 84                         # Around the card, room for the title
GH = 178                                  # Graph drawing height
X0, X1, Y0, Y1, TY = 12, 276, 12, 148, 164   # Graph frame, preview track
DOCK_Y, DOCK_H = GH, 36
BOX_H = GH + DOCK_H + 12
COLS, TILE_H, GAP = 6, 38, 6              # Tooly has 8 x 30: bigger here
TILE_W = (W - GAP * (COLS - 1)) / COLS
ICON = (30, 22, 3.2)                      # Tile curve: wide, high, line
AP_H = 42
FLASH = 1.1                               # APPLIED / error shows this long (s)
LOOP, REST = 1.1, .45                     # Preview: run, wait (s)

# ===== [MOTION] Feel =====
GLIDE = .30          # Curve glides to a new one (s), ease out
HOVER = .30          # Handle grows 1.25x (s), spring
PRESS = .16          # Tile / button dips and comes back (s)
ZOOM = 12.0          # Overshoot zoom speed (higher = faster)
RISE = .42           # Card parts rise in (s), spring
RISE_FROM = 18       # ... from this far below
RISE_AT = (.04, .15, .26)   # Graph box, tiles, APPLY start (s), like Tooly
TOAST = 1.3          # Toast stays (s)


# ===== [STATE] One per box (not saved) =====
def new_state():
    now = time.monotonic()
    return {"c": [.25, .75, .5, 1.0], "tw": None, "hist": [], "redo": [],
            "lo": 0.0, "hi": 1.0, "dlo": 0.0, "dhi": 1.0, "drag": -1, "hover": None,
            "flash": None, "flash_t": 0.0, "t0": now, "born": now, "last": now,
            "view": "lib", "mir": False, "sm": 0.0, "gm": 0.0, "spd": False, "gh": False, "slo": 0.0, "shi": 2.0, "dsl": 0.0, "dsh": 2.0, "anim": {}, "pulse": {}, "toast": None, "copied": 0.0}


def goal(st):
    return list(st["tw"]["to"]) if st["tw"] else list(st["c"])


def same(a, b):
    return all(abs(x - y) < 1e-4 for x, y in zip(a, b))


def bz(a, b, s):
    u = 1 - s
    return 3 * u * u * s * a + 3 * u * s * s * b + s * s * s


def ease(c, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lo, hi, s = 0.0, 1.0, x
    for _ in range(24):
        s = (lo + hi) / 2
        if bz(c[0], c[2], s) < x:
            lo = s
        else:
            hi = s
    return bz(c[1], c[3], s)


def fit_range(st):
    """Zoom out so overshoot and handles stay inside. While dragging: never zoom back in."""
    c = st["c"]
    a, b = 0.0, 1.0
    pd = .2 if st["drag"] >= 0 else .1
    for i in range(1, 24):
        v = bz(c[1], c[3], i / 24)
        a, b = min(a, v), max(b, v)
    a, b = min(a, c[1], c[3]), max(b, c[1], c[3])
    lo = a - pd if a < -.02 else 0.0
    hi = b + pd if b > 1.02 else 1.0
    if st["drag"] >= 0:
        lo, hi = min(st["lo"], lo), max(st["hi"], hi)
    st["lo"], st["hi"] = lo, hi


# ===== [MOTION] helpers =====
def push(st, c):
    h = st["hist"]
    if h and same(h[-1], c):
        return
    h.append(list(c))
    del h[:-80]
    st["redo"].clear()


def go_to(st, c, rec=True):
    """Glide the curve to c."""
    g = goal(st)
    if same(g, c) and same(st["c"], c):
        return
    if rec:
        push(st, g)
    st["tw"] = {"from": list(st["c"]), "to": [float(v) for v in c], "t0": time.monotonic()}


def step(st):
    """Once per draw: glide, zoom."""
    now = time.monotonic()
    dt = min(.1, now - st["last"])
    st["last"] = now
    tw = st["tw"]
    if tw:
        u = min(1.0, (now - tw["t0"]) / GLIDE)
        e = 1 - (1 - u) ** 3
        st["c"] = [a + (b - a) * e for a, b in zip(tw["from"], tw["to"])]
        if u >= 1:
            st["c"] = list(tw["to"])
            st["tw"] = None
            st["t0"] = now          # Preview starts over
        fit_range(st)
    st["sm"], st["gm"] = speed_amounts(st)
    step_speed(st, st["sm"])
    k = min(1.0, dt * ZOOM)
    st["dlo"] += (st["lo"] - st["dlo"]) * k
    st["dhi"] += (st["hi"] - st["dhi"]) * k


def grow(st, key, on, dur=HOVER):
    """0..1 value that springs to 1 while on."""
    a = st["anim"].get(key)
    now = time.monotonic()
    to = 1.0 if on else 0.0
    if a is None:
        a = st["anim"][key] = {"from": to, "to": to, "t0": now - dur}
    cur = a["from"] + (a["to"] - a["from"]) * SPRING(min(1.0, (now - a["t0"]) / dur))
    if a["to"] != to:
        a["from"], a["to"], a["t0"] = cur, to, now
    return cur


def pulse(st, key):
    st["pulse"][key] = time.monotonic()


def dip(st, key):
    """0 -> 1 -> 0 right after a click."""
    t = st["pulse"].get(key)
    if t is None:
        return 0.0
    u = (time.monotonic() - t) / PRESS
    if u >= 1:
        del st["pulse"][key]
        return 0.0
    return math.sin(u * math.pi)


def rise(st, i):
    """Design units below its place, or None = not shown yet."""
    u = (time.monotonic() - st["born"] - RISE_AT[i]) / RISE
    if u <= 0:
        return None
    return (1 - SPRING(min(1.0, u))) * RISE_FROM


# ===== [SPEED] Speed graph (right-click the speed key) and speed ghost (click) =====
# Speed = how fast the value moves at each moment, 1 = steady. Tooly: mochi-graph.js "Speed graph".
SPEED_FILL = hexc('#ff9fcf', .22)
GHOST_FILL = hexc('#ff9fcf', .16)
GHOST_LINE = hexc('#ff9fcf', .55)


def dbz(a, b, t):
    u = 1 - t
    return 3 * u * u * a + 6 * u * t * (b - a) + 3 * t * t * (1 - b)


def v_at(c, t):
    dx = dbz(c[0], c[2], t)
    return max(-60.0, min(60.0, dbz(c[1], c[3], t) / (dx if abs(dx) >= 1e-4 else 1e-4)))


def sv0(c):
    return c[1] / c[0] if c[0] > 1e-3 else v_at(c, .002)


def sv1(c):
    return (1 - c[3]) / (1 - c[2]) if c[2] < 1 - 1e-3 else v_at(c, .998)


def s_fit(c):
    a, b = min(0.0, sv0(c), sv1(c)), max(1.0, sv0(c), sv1(c))
    for i in range(1, 48):
        v = v_at(c, i / 48)
        a, b = min(a, v), max(b, v)
    return (a * 1.12 if a < 0 else 0.0), b * 1.12


def ys(st, v):
    return Y1 - (v - st["slo"]) / (st["shi"] - st["slo"]) * (Y1 - Y0)


def morph(st, key, on, dur, kind):
    """0..1 that eases to 1 while on. kind: 'io' = cubic in-out, 'lin' = straight."""
    a = st["anim"].get(key)
    now = time.monotonic()
    to = 1.0 if on else 0.0
    if a is None:
        a = st["anim"][key] = {"from": to, "to": to, "t0": now - 9}
    u = min(1.0, (now - a["t0"]) / a.get("dur", dur))
    if kind == 'io':
        e = 4 * u ** 3 if u < .5 else 1 - (-2 * u + 2) ** 3 / 2
    else:
        e = u
    cur = a["from"] + (a["to"] - a["from"]) * e
    if a["to"] != to:
        a.update({"from": cur, "to": to, "t0": now, "dur": dur})
    return cur


def speed_amounts(st):
    sm = morph(st, "spd", st["spd"], .46, 'io')
    gm = morph(st, "gh", st["gh"], .62 if st["gh"] else .24, 'lin')
    return sm, gm


def step_speed(st, sm):
    """Ease the speed scale toward the curve's fit. While dragging: only grow."""
    if sm <= .001:
        return
    lo, hi = s_fit(st["c"])
    if st["drag"] >= 0:
        lo, hi = min(st["slo"], lo), max(st["shi"], hi)
    st["slo"] += (lo - st["slo"]) * .22
    st["shi"] += (hi - st["shi"]) * .22


def mix(a, b, m):
    return a + (b - a) * m


# ===== [FIT] Card -> box pixels =====
def tiles_of(st):
    return saved.items() if st["view"] == "saved" else library.items()


def room():
    """Tile slots the card keeps: the same in both views, so the card never jumps size."""
    return max(len(library.items()), len(saved.items()), COLS)


def rows(n):
    return max(1, -(-n // COLS))


def card_h(n):
    return BOX_H + 10 + rows(n) * TILE_H + (rows(n) - 1) * GAP + 13 + AP_H + 5


class Fit:
    def __init__(self, region, n):
        w, h = region.width, region.height
        self.rw, self.rh = w, h
        self.n = n
        self.u = max(.2, min(w / (W + 2 * PAD), h / (TOP + card_h(n) + PAD)))
        self.ox = (w - W * self.u) / 2
        self.oy = h - TOP * self.u            # Card top, in region px (y up)
        self.sy = 0.0                         # Section slides in from below

    def x(self, dx):
        return self.ox + dx * self.u

    def y(self, dy):
        return self.oy - (dy + self.sy) * self.u

    def back(self, px, py):
        return (px - self.ox) / self.u, (self.oy - py) / self.u

    def tile(self, i):
        return (i % COLS) * (TILE_W + GAP), BOX_H + 10 + (i // COLS) * (TILE_H + GAP)

    def apply_y(self):
        return BOX_H + 10 + rows(self.n) * TILE_H + (rows(self.n) - 1) * GAP + 13

    def close(self):
        return self.rw - 24 * self.u, self.rh - 24 * self.u, 12 * self.u


def gx(t):
    return X0 + t * (X1 - X0)


def gy(st, v):
    return Y1 - (v - st["dlo"]) / (st["dhi"] - st["dlo"]) * (Y1 - Y0)


def handles(st):
    c = st["c"]
    m = st.get("sm", 0.0)
    if m <= .001:
        return [(gx(c[0]), gy(st, c[1])), (gx(c[2]), gy(st, c[3]))]
    return [(gx(c[0]), mix(gy(st, c[1]), ys(st, sv0(c)), m)), (gx(c[2]), mix(gy(st, c[3]), ys(st, sv1(c)), m))]


def rr(F, dx, dy, w, h, r, color):
    shapes.rrect(F.x(dx), F.y(dy + h), w * F.u, h * F.u, r * F.u, color)


def ln(F, pts, width, color):
    shapes.line([(F.x(a), F.y(b)) for a, b in pts], width * F.u, color)


# ===== [GRAPH] =====
def area(F, pts, z, color):
    """Fill between a line (x going right) and the floor z. Strips do not overlap."""
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        A, B, C_, D = (F.x(ax), F.y(z)), (F.x(ax), F.y(ay)), (F.x(bx), F.y(by)), (F.x(bx), F.y(z))
        shapes.tri(A, B, C_, color)
        shapes.tri(A, C_, D, color)


def draw_ghost(F, st, gm):
    """Speed shape, scaled to fit, behind the value curve. Left side rises first, small overshoot."""
    c = st["c"]
    raw, pk = [], 1e-3
    for i in range(49):
        t = i / 48
        v = max(0.0, v_at(c, t))
        pk = max(pk, v)
        raw.append((bz(c[0], c[2], t), v))
    z = gy(st, 0)
    pts = []
    for x, v in raw:
        l = max(0.0, min(1.0, gm * 1.6 - x * .6))
        e = 1 + 2.70158 * (l - 1) ** 3 + 1.70158 * (l - 1) ** 2
        pts.append((gx(x), z + (gy(st, v / pk * .86) - z) * e))
    area(F, pts, z, GHOST_FILL)
    ln(F, pts, 1.5, GHOST_LINE)


def draw_speed_fill(F, st, sm):
    """Pink area under the speed curve, and pills on its top 2 bumps."""
    c = st["c"]
    z = ys(st, 0)
    S = []
    for i in range(65):
        t = i / 64
        S.append((gx(bz(c[0], c[2], t)), v_at(c, t)))
    a = sm * sm
    area(F, [(x, ys(st, v)) for x, v in S], z, (SPEED_FILL[0], SPEED_FILL[1], SPEED_FILL[2], SPEED_FILL[3] * a))
    pk = []
    for i in range(65):
        lft = S[i - 1][1] if i else -1e9
        rgt = S[i + 1][1] if i < 64 else -1e9
        if S[i][1] > lft and S[i][1] >= rgt and S[i][1] > .05:
            pk.append(S[i])
    pk.sort(key=lambda q: -q[1])
    for x, v in pk[:2]:
        py = ys(st, v)
        px, ty = max(X0 + 20, min(X1 - 20, x)), max(Y0 + 2, py - 14)
        shapes.dashed((F.x(x), F.y(py)), (F.x(x), F.y(z)), 1.3 * F.u, (PINK[0], PINK[1], PINK[2], .5 * a), 3 * F.u, 4 * F.u)
        shapes.circle(F.x(x), F.y(py), 3 * F.u, (1, 1, 1, a))
        shapes.capsule(F.x(px - 11.5), F.y(ty), F.x(px + 11.5), F.y(ty), 7.5 * F.u, (PINK[0], PINK[1], PINK[2], a))
        shapes.flush()
        word = ("%d" % round(v) if v >= 10 else "%.1f" % v) + "x"
        shapes.text(word, F.x(px), F.y(ty + 3.4), int(9.5 * F.u), (0.086, 0.086, 0.086, a), key="600")


def draw_graph(F, st):
    u = F.u
    c = st["c"]
    rr(F, 0, 0, W, BOX_H, 20, BOX_BG)
    rr(F, X0 - .65, Y0 - .65, X1 - X0 + 1.3, Y1 - Y0 + 1.3, 8.65, BAND_LINE)
    rr(F, X0 + .65, Y0 + .65, X1 - X0 - 1.3, Y1 - Y0 - 1.3, 7.35, BAND_BG)
    for t in (.25, .5, .75):
        ln(F, [(gx(t), Y0 + 1), (gx(t), Y1 - 1)], 1, GRID)
        yy = Y1 - t * (Y1 - Y0)
        ln(F, [(X0 + 1, yy), (X1 - 1, yy)], 1, GRID)
    y0, y1 = gy(st, 0), gy(st, 1)
    if st["dlo"] < -1e-3 or st["dhi"] > 1 + 1e-3:        # Overshoot: mark 0 and 1
        ln(F, [(X0, y0), (X1, y0)], 1.2, hexc('#7a5066'))
        ln(F, [(X0, y1), (X1, y1)], 1.2, hexc('#7a5066'))
    sm, gm = st["sm"], st["gm"]
    if sm < .999:
        shapes.dashed((F.x(gx(0)), F.y(y0)), (F.x(gx(1)), F.y(y1)), 1.5 * u, (DIAG[0], DIAG[1], DIAG[2], 1 - sm), 3 * u, 6 * u)
    if gm > .001:                                          # Ghost: speed shape behind the curve, rises left first
        draw_ghost(F, st, gm)
    if sm > .001:
        draw_speed_fill(F, st, sm)
    h = handles(st)
    if st["drag"] >= 0:                                    # Drag guides. Pink: snapped
        i = st["drag"]
        hx, hy = h[i]
        t, v = c[i * 2], c[i * 2 + 1]
        sn = saved.snap()
        on_x = t in (0, 1) or (sn and abs(t * 8 - round(t * 8)) < 1e-6)
        on_y = sm < .5 and (v in (0, 1) or (sn and abs(v * 8 - round(v * 8)) < 1e-6))
        shapes.dashed((F.x(hx), F.y(Y0)), (F.x(hx), F.y(Y1)), (1.4 if on_x else 1) * u, PINK if on_x else hexc('#6b6b6b'), 3 * u, 4 * u)
        shapes.dashed((F.x(X0), F.y(hy)), (F.x(X1), F.y(hy)), (1.4 if on_y else 1) * u, PINK if on_y else hexc('#6b6b6b'), 3 * u, 4 * u)
    l1 = (gx(0), mix(y0, ys(st, sv0(c)), sm) if sm > .001 else y0)
    l2 = (gx(1), mix(y1, ys(st, sv1(c)), sm) if sm > .001 else y1)
    ln(F, [l1, h[0]], 2, PINK)
    ln(F, [l2, h[1]], 2, BLUE)
    if sm > .001:
        pts = []
        for i in range(57):
            t = i / 56
            pts.append((gx(bz(c[0], c[2], t)), mix(gy(st, bz(c[1], c[3], t)), ys(st, v_at(c, t)), sm)))
        ln(F, pts, 4, blend(PINK, CURVE, sm))
    else:
        ln(F, shapes.bezier((gx(0), y0), h[0], h[1], (gx(1), y1), 56), 4, CURVE)
    for i, col in ((0, PINK), (1, BLUE)):
        big = 1 + .25 * grow(st, "h%d" % i, st["drag"] == i or st["hover"] == "h%d" % i)
        shapes.circle(F.x(h[i][0]), F.y(h[i][1]), 10.5 * u * big, BOX_BG)
        shapes.circle(F.x(h[i][0]), F.y(h[i][1]), 7.5 * u * big, col)
    # Preview track: runs the curve, waits, again
    ph = ((time.monotonic() - st["t0"]) % (LOOP + REST)) / LOOP
    p = ease(c, min(1.0, ph))
    px = X0 + max(-.04, min(1.04, p)) * (X1 - X0)
    ln(F, [(X0, TY), (X1, TY)], 4, TRACK)
    ln(F, [(X0, TY), (px, TY)], 4, BLUE)
    s = 6.5
    tri = [(px + s, TY), (px - s * .8, TY - s), (px - s * .8, TY + s)]
    ln(F, tri + [tri[0]], 4.5, WHITE)
    ln(F, [(px - s * .3, TY), (px + s * .2, TY)], 6, WHITE)


# ===== [DOCK] Toolbar: the Figma icons (texicons.py). Places and sizes from Figma's "Dock Buttons" =====
# Figma dock is 384.98 wide, ours is W - 24: everything scales by FIG.
FIG = (W - 24) / 384.98
FIG_X0 = 6.84                    # "Dock Buttons" left edge, from the dock's left edge (Figma units)
DOCK = {                         # name: Figma middle x (from "Dock Buttons" left), y nudge
    'undo': (13.5, 0), 'redo': (56.5, 0),
    'snap': (100.5, 0), 'flip': (143.5, 0), 'speed': (184.0, 0),
    'share': (229.0, 0), 'copy': (271.0, 0),
    'saved': (314.5, 1.96), 'fav': (357.0, 0),
}
SEPS = (77.7, 205.5, 293.4)      # "Dock Line Cuts"
TIPS = {'undo': 'Undo', 'redo': 'Redo', 'snap': 'Snap', 'flip': 'Mirror', 'speed': 'Speed preview. Right-click: speed graph', 'share': 'Copy values. Right-click: paste values',
        'copy': 'Copy graph from keys', 'saved': 'Saved curves', 'fav': 'Favourite'}
YELLOW = hexc('#ffd23f')         # Saved: fills yellow
HEART = hexc('#ff4a4a')          # Heart: fills red
CHECK = [(5, 12.5), (9.5, 17), (19, 7.5)]


def blend(c, bg, a):
    return (bg[0] + (c[0] - bg[0]) * a, bg[1] + (c[1] - bg[1]) * a, bg[2] + (c[2] - bg[2]) * a, 1)


def dock_spots():
    """name -> middle x (design units), separator xs."""
    out = {k: 12 + (FIG_X0 + v[0]) * FIG for k, v in DOCK.items()}
    return out, [12 + (FIG_X0 + x) * FIG for x in SEPS]


def draw_dock(F, st):
    y = DOCK_Y
    u = F.u
    rr(F, 12, y, W - 24, DOCK_H, 13, DOCK_BG)
    spots, seps = dock_spots()
    for sx in seps:
        ln(F, [(sx, y + 9), (sx, y + DOCK_H - 9)], 2, DIAG)
    cy = y + DOCK_H / 2
    for k, x in spots.items():
        if st["hover"] == "d:" + k:
            rr(F, x - 16, cy - 16, 32, 32, 10, DOCK_HOVER)
    shapes.flush()                                         # Icons go on top
    g = goal(st)
    now = time.monotonic()
    unit = FIG * u
    for k, x in spots.items():
        hov = st["hover"] == "d:" + k
        bg = DOCK_HOVER if hov else DOCK_BG
        s = (1 + .12 * grow(st, "d:" + k, hov, .3)) * (1 - .28 * dip(st, "d:" + k))     # Hover 1.12, pressed .84
        X, Y = F.x(x), F.y(cy + DOCK[k][1] * FIG)
        ink = DOCK_INK
        if k == 'undo':
            texicons.draw('undo', X, Y, unit, ink if st["hist"] else blend(ink, bg, .5), s)
        elif k == 'redo':
            texicons.draw('undo', X, Y, unit, ink if st["redo"] else blend(ink, bg, .5), s, sx=-1)
        elif k == 'snap':                                  # Magnet turns over, tips go white
            on = saved.snap()
            t = grow(st, "snapturn", on, .4)
            col = blend(PINK, ink, min(1.0, max(0.0, t)))
            texicons.draw('snap_body', X, Y, unit, col, s, rot=-90 + 180 * t)
            texicons.draw('snap_tips', X, Y, unit, WHITE if on else col, s, rot=-90 + 180 * t)
        elif k == 'flip':                                  # Solid and dashed halves swap sides
            t = grow(st, "mirturn", st["mir"], .35)
            m = 1 - 2 * min(1.0, max(0.0, t))
            texicons.draw('flip_ghost', X, Y, unit, blend(ink, bg, .5), s, sx=m)
            texicons.draw('flip_solid', X, Y, unit, ink, s, sx=m)
        elif k == 'speed':                                 # Blue: speed graph. Pink: preview
            col = BLUE if st["spd"] else (PINK if st["gh"] else ink)
            texicons.draw('speed', X, Y, unit, col, s)
        elif k == 'share':
            texicons.draw('share', X, Y, unit, ink, s)
        elif k == 'copy':                                  # Done: green check draws in
            age = now - st["copied"]
            if age < 1.1:
                texicons.stroke(CHECK, X, Y, 19 * u, 24, 3, GREEN, s, part=min(1.0, age / .25))
            else:
                texicons.draw('copy', X, Y, unit, ink, s)
        elif k == 'saved':
            texicons.draw('saved', X, Y, unit, YELLOW if st["view"] == "saved" else ink, s)
        elif k == 'fav':
            f = max(0.0, grow(st, "favfill", saved.find(g) >= 0, .4))
            texicons.draw('fav', X, Y, unit, ink, s)
            if f > .003:
                texicons.draw('fav', X, Y, unit, HEART, s * f)


# ===== [TILES] Library curves, or your saved ones: click to load =====
def tile_colors(p, on, hover):
    if on:
        return INK, BLACK, PINK
    if p[5]:
        t = hexc(p[5])
        k = 1.08 if hover else 1.0
        return (min(1, t[0] * k), min(1, t[1] * k), min(1, t[2] * k), 1), (t[0] * .62, t[1] * .62, t[2] * .62, 1), INK
    return (WHITE if hover else TILE), TILE_LIP, INK


def draw_tiles(F, st, items):
    g = goal(st)
    if not items:
        shapes.flush()
        shapes.text("No saved curves yet. Tap the heart.", F.x(W / 2), F.y(BOX_H + 10 + TILE_H / 2 + 4), int(13 * F.u),
                    (ON_CARD[0], ON_CARD[1], ON_CARD[2], .6), key="500")
        return
    iw, ih, lw = ICON
    for i, p in enumerate(items):
        key = "t%d" % i
        on = same(p[1:5], g)
        bg, lip, ink = tile_colors(p, on, st["hover"] == key)
        x, y = F.tile(i)
        d = 3 * dip(st, key)                              # Dips 3 like :active
        rr(F, x, y + 4, TILE_W, TILE_H, 11, lip)
        rr(F, x, y + d, TILE_W, TILE_H, 11, bg)
        ix, iy = x + (TILE_W - iw) / 2, y + d + (TILE_H - ih) / 2
        lo, hi = min(0, p[2], p[4]), max(1, p[2], p[4])
        P = lambda t, v: (ix + t * iw, iy + ih - (v - lo) / (hi - lo) * ih)
        ln(F, shapes.bezier(P(0, 0), P(p[1], p[2]), P(p[3], p[4]), P(1, 1), 20), lw, ink)


# ===== [APPLY] =====
def draw_apply(F, st):
    y = F.apply_y()
    bg, lip, ink, word = INK, BLACK, PINK, "APPLY"
    if st["flash"]:
        if time.monotonic() - st["flash_t"] > FLASH:
            st["flash"] = None
        elif st["flash"].startswith("OK"):
            bg, lip, ink, word = GREEN, GREEN_LIP, INK, "APPLIED"
        else:
            bg, lip, ink, word = RED, RED_LIP, WHITE, st["flash"][4:].upper()
    if st["hover"] == "apply" and not st["flash"]:
        bg = hexc('#262624')
    d = 4 * dip(st, "apply")
    rr(F, 0, y + 5, W, AP_H, 16, lip)
    rr(F, 0, y + d, W, AP_H, 16, bg)
    shapes.flush()
    shapes.text(word, F.x(W / 2), F.y(y + d + AP_H / 2 + 6), int(17 * F.u), ink)


# ===== [TOAST] Cream pill at the top of the graph =====
def toast(st, words):
    st["toast"] = (words, time.monotonic())


def draw_toast(F, st):
    if not st["toast"]:
        return
    words, t0 = st["toast"]
    age = time.monotonic() - t0
    if age > TOAST:
        st["toast"] = None
        return
    k = min(1.0, age / .25, (TOAST - age) / .2)
    size = int(12 * F.u)
    tw = shapes.text_width(words, size, "500") / F.u
    y = 10 - 6 * (1 - k) - 30 * (1 - min(1.0, (TOAST - age) / .2))
    rr(F, W / 2 - tw / 2 - 12, y, tw + 24, 24, 12, CURVE)
    shapes.flush()
    shapes.text(words, F.x(W / 2), F.y(y + 16.5), size, INK, key="500")


# ===== [DRAW] =====
def r3(v):
    s = ("%.3f" % v).rstrip('0').rstrip('.')
    return s if s not in ("-0", "") else "0"


def draw(region, st):
    step(st)
    items = tiles_of(st)
    F = Fit(region, room())
    u = F.u
    shapes.capsule(-F.rh, F.rh / 2, F.rw + F.rh, F.rh / 2, F.rh, CARD_BG)      # Covers the editor
    cx, cy, r = F.close()
    shapes.circle(cx, cy, r * (1 + .12 * grow(st, "close", st["hover"] == "close", .25)), RED if st["hover"] == "close" else hexc('#242422'))
    d = r * .32
    shapes.line([(cx - d, cy - d), (cx + d, cy + d)], 2 * u, ON_CARD)
    shapes.line([(cx - d, cy + d), (cx + d, cy - d)], 2 * u, ON_CARD)
    for i, part in enumerate((lambda: (draw_graph(F, st), draw_dock(F, st), draw_toast(F, st)),
                              lambda: draw_tiles(F, st, items), lambda: draw_apply(F, st))):
        off = rise(st, i)
        if off is None:
            continue
        F.sy = off
        part()
        shapes.flush()
    F.sy = 0.0
    shapes.text("Graph", F.x(4), F.y(-TOP + 46), int(30 * u), ON_CARD, align="left")
    sub = (ON_CARD[0], ON_CARD[1], ON_CARD[2], .6)
    shapes.text("SAVED" if st["view"] == "saved" else "EASING", F.x(5), F.y(-TOP + 64), int(11 * u), sub, key="500", align="left")
    tip = TIPS.get(st["hover"][2:]) if st["hover"] and st["hover"].startswith("d:") else None
    words = tip or ", ".join(r3(v) for v in st["c"])
    shapes.text(words, F.x(W - 4) - shapes.text_width(words, int(12 * u), "500"), F.y(-TOP + 64), int(12 * u), sub, key="500", align="left")
    shapes.flush()


# ===== [ACTIONS] =====
def do_apply(context, st):
    try:
        n = easing.apply(context, goal(st))
    except Exception as e:
        print("Tooly graph box:", repr(e))
        n = -1
    st["flash"] = "OK" if n > 0 else "ERR:Select 2+ keys"
    st["flash_t"] = time.monotonic()
    if n > 0:
        bpy.ops.ed.undo_push(message="Tooly: Ease %d" % n)


def from_keys(context):
    """Curve between the first two selected neighbouring keys, or None."""
    obs = list(context.selected_objects or [])
    if not obs and context.active_object:
        obs = [context.active_object]
    for ob in obs:
        for fc in easing.object_fcurves(ob):
            ks = fc.keyframe_points
            for i in range(len(ks) - 1):
                a, b = ks[i], ks[i + 1]
                df, dv = b.co.x - a.co.x, b.co.y - a.co.y
                if a.select_control_point and b.select_control_point and a.interpolation == 'BEZIER' and df > 0 and abs(dv) > 1e-9:
                    c = [(a.handle_right.x - a.co.x) / df, (a.handle_right.y - a.co.y) / dv,
                         (b.handle_left.x - a.co.x) / df, (b.handle_left.y - a.co.y) / dv]
                    return [round(min(1.0, max(0.0, c[0])), 3), round(c[1], 3), round(min(1.0, max(0.0, c[2])), 3), round(c[3], 3)]
    return None


def paste_values(context, st):
    nums = re.findall(r'-?\d*\.?\d+', context.window_manager.clipboard or '')
    if len(nums) < 4:
        toast(st, "No values to paste")
        return
    c = [float(v) for v in nums[:4]]
    c[0], c[2] = min(1.0, max(0.0, c[0])), min(1.0, max(0.0, c[2]))
    go_to(st, c)
    toast(st, "Pasted")


def dock_click(context, st, k):
    pulse(st, "d:" + k)
    g = goal(st)
    if k == 'undo' and st["hist"]:
        st["redo"].append(g)
        c = st["hist"].pop()
        go_to(st, c, rec=False)
    elif k == 'redo' and st["redo"]:
        st["hist"].append(g)
        go_to(st, st["redo"].pop(), rec=False)
    elif k == 'snap':
        saved.set_snap(not saved.snap())
    elif k == 'flip':
        st["mir"] = not st["mir"]
        go_to(st, [1 - g[2], 1 - g[3], 1 - g[0], 1 - g[1]])
    elif k == 'speed':                     # Click: preview. Right-click: speed graph
        st["spd"] = False
        st["gh"] = not st["gh"]
    elif k == 'share':
        context.window_manager.clipboard = ", ".join(r3(v) for v in g)
        toast(st, "Copied")
    elif k == 'copy':
        c = from_keys(context)
        if c is None:
            toast(st, "Select 2+ keys")
        else:
            go_to(st, c)
            st["copied"] = time.monotonic()
    elif k == 'saved':
        st["view"] = "lib" if st["view"] == "saved" else "saved"
    elif k == 'fav':
        r = saved.toggle(g)
        toast(st, "Saved" if r else ("Library is full" if r is None else "Removed"))


# ===== [MOUSE] x, y in region px =====
def hit(region, st, px, py):
    items = tiles_of(st)
    F = Fit(region, room())
    cx, cy, r = F.close()
    if (px - cx) ** 2 + (py - cy) ** 2 <= (r * 1.3) ** 2:
        return "close"
    x, y = F.back(px, py)
    h = handles(st)
    best, bd = None, 15 ** 2
    for i in (0, 1):
        d = (x - h[i][0]) ** 2 + (y - h[i][1]) ** 2
        if d < bd:
            best, bd = "h%d" % i, d
    if best:
        return best
    if DOCK_Y <= y <= DOCK_Y + DOCK_H:
        for k, bx in dock_spots()[0].items():
            if abs(x - bx) <= 16:
                return "d:" + k
    for i in range(len(items)):
        tx, ty = F.tile(i)
        if tx <= x <= tx + TILE_W and ty <= y <= ty + TILE_H + 4:
            return "t%d" % i
    ay = F.apply_y()
    if 0 <= x <= W and ay <= y <= ay + AP_H + 5:
        return "apply"
    return None


def hover(region, st, px, py):
    h = hit(region, st, px, py)
    changed = h != st["hover"]
    st["hover"] = h
    return changed


def press(context, region, st, px, py):
    """Returns 'close', 'drag' or None."""
    h = hit(region, st, px, py)
    st["hover"] = h
    if h == "close":
        return "close"
    if h in ("h0", "h1"):
        if st["tw"]:                       # Grabbed mid-glide: stop where it is
            st["tw"] = None
        push(st, st["c"])
        st["drag"] = int(h[1])
        st["dsl"], st["dsh"] = st["slo"], st["shi"]       # Speed scale locked while dragging
        return "drag"
    if h and h[0] == "t":
        pulse(st, h)
        go_to(st, tiles_of(st)[int(h[1:])][1:5])
    elif h and h.startswith("d:"):
        dock_click(context, st, h[2:])
    elif h == "apply":
        pulse(st, "apply")
        do_apply(context, st)
    return None


def rpress(context, region, st, px, py):
    """Right click. Values button: paste. Saved tile: remove."""
    h = hit(region, st, px, py)
    if h == "d:share":
        pulse(st, h)
        paste_values(context, st)
    elif h == "d:speed":
        pulse(st, h)
        st["gh"] = False
        st["spd"] = not st["spd"]
        if st["spd"]:
            st["slo"], st["shi"] = s_fit(st["c"])
    elif h and h[0] == "t" and st["view"] == "saved":
        saved.remove(int(h[1:]))
        toast(st, "Removed")


def drag(region, st, px, py):
    i = st["drag"]
    if i < 0:
        return
    F = Fit(region, room())
    x, y = F.back(px, py)
    if st["spd"]:                          # Speed graph: AE's influence + speed
        sn = (lambda q: round(q * 8) / 8) if saved.snap() else (lambda q: q)
        tx = sn((x - X0) / (X1 - X0))
        v = sn(st["dsl"] + (Y1 - y) / (Y1 - Y0) * (st["dsh"] - st["dsl"]))
        c = st["c"]
        if i == 0:
            c[0] = round(max(.01, min(1.0, tx)), 3)
            c[1] = round(v * c[0], 3)
        else:
            c[2] = round(max(0.0, min(.99, tx)), 3)
            c[3] = round(1 - v * (1 - c[2]), 3)
        fit_range(st)
        return
    t = min(1.0, max(0.0, (x - X0) / (X1 - X0)))
    v = st["dlo"] + (Y1 - y) / (Y1 - Y0) * (st["dhi"] - st["dlo"])
    v = min(3.0, max(-2.0, v))
    if saved.snap():
        t, v = round(t * 8) / 8, round(v * 8) / 8
    else:                                  # Always: stick to the frame edges
        if abs(v) < .02:
            v = 0.0
        elif abs(v - 1) < .02:
            v = 1.0
    st["c"][i * 2], st["c"][i * 2 + 1] = round(t, 3), round(v, 3)
    fit_range(st)


def release(st):
    st["drag"] = -1
    st["t0"] = time.monotonic()
    if st["hist"] and same(st["hist"][-1], st["c"]):   # Clicked, did not move
        st["hist"].pop()
    fit_range(st)
