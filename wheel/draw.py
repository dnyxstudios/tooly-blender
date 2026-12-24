# The wheel's look, matched to Tooly's wheel page (native/wheel/page/index.html)
# Map: [SIZES] [COLORS] [STATE] [PICK] [HUB] [PREVIEW] [TOOL] [BALLS] [PILL] [DRAW]
# CSS px x ui_scale = Blender px. CSS y goes down, Blender y goes up: "5px down" = y - 5.
# The wheel lives in WINDOW px and is drawn by every region it touches, so it sits on top of
# headers and neighbouring editors (one region alone would clip it).
import math
import time
import bpy
import gpu
from . import shapes
from .motion import SPRING, cubic_bezier, tween

hexc = shapes.hexc

# ===== [SIZES] From the wheel page =====
R = 124          # --R ring radius
B = 50           # --B ball size
C = 144          # --C hub size
DEAD = 44        # No pick this close to the middle
LINEAR_SPACES = {'VIEW_3D'}   # Editors whose main region draws in linear colour (see shapes.py [COLOR])
REACH = R + B + 70            # How far from the middle anything is drawn (CSS px)

# ===== [COLORS] Tooly's 'dnyx' colorway: blue keys, cream when lit =====
DNYX = {
    "acc": hexc('#f4f1ea'), "accLip": hexc('#b3afa3'),
    "ball": hexc('#7F9CF0'), "lip": hexc('#4D63AD'),
    "mid": hexc('#7F9CF0'), "out": hexc('#f4f1ea'),
}
INK = hexc('#1b1b1a')
HUB_BG = hexc('#141413')
RED = hexc('#ff4a4a')           # --red: could not apply
WHITE = (1, 1, 1, 1)


def deep(c):
    """Darker shade, for a tinted ball's edge (x .72, like the page)."""
    return (c[0] * .72, c[1] * .72, c[2] * .72, c[3])


def fade(c, a):
    return (c[0], c[1], c[2], c[3] * a)


# ===== [STATE] One open wheel =====
class State:
    KINDS = ('ease', 'tools')                    # Page 1, page 2
    NAMES = {'ease': 'Graph', 'tools': 'Tools'}

    def __init__(self, window, cx, cy, scale, pages, curs):
        self.win_ptr = window.as_pointer()
        self.cx = cx          # Middle, in window px
        self.cy = cy
        self.s = scale
        self.pages = pages    # 'ease': [name, x1, y1, x2, y2, color]   'tools': [code, name, key]
        self.curs = curs      # Last one used on each page: ring + shown in the hub
        self.kind = 'ease'
        self.hot = -1         # Ball under the mouse direction
        self.pal = DNYX
        self.t0 = time.perf_counter()
        self.ball0 = self.t0  # Balls fly out again on a new page
        self.run0 = self.t0   # Preview dot restarts on a new curve
        self.eases = {}       # Curve -> easing function, for the dot
        self.grow = {}        # Ball -> (start time, from, to): hot pop, .22s spring
        self.err = None       # Error words: red hub (.sw.err)

    @property
    def items(self):
        return self.pages[self.kind]

    @property
    def cur(self):
        return self.curs.get(self.kind, 0)

    def age(self):
        return time.perf_counter() - self.t0

    def set_kind(self, kind):
        """Other page: new balls, from the middle (the page's build())."""
        if kind == self.kind or kind not in self.pages:
            return
        self.kind = kind
        self.hot = -1
        self.grow = {}
        self.ball0 = self.run0 = time.perf_counter()

    def shown(self):
        """What the hub shows: hovered, else the last one used."""
        i = self.hot if self.hot >= 0 else self.cur
        return self.items[i] if 0 <= i < len(self.items) else None

    # ===== [PICK] Angle pick, like the page's pick() =====
    def pick(self, mx, my):
        """Mouse in window px -> hot ball. Inside 44px of the middle: none."""
        dx, dy = mx - self.cx, self.cy - my   # CSS y down
        n = len(self.items)
        if n == 0 or (dx * dx + dy * dy) ** .5 < DEAD * self.s:
            return self.set_hot(-1)
        deg = math.degrees(math.atan2(dy, dx)) + 90
        self.set_hot(int(round(deg / (360 / n))) % n)

    def set_hot(self, i):
        if i == self.hot:
            return
        now = time.perf_counter()
        for k, to in ((self.hot, 1.0), (i, 1.16)):   # Old one shrinks, new one grows
            if k >= 0:
                self.grow[k] = (now, self.ball_scale(k, now), to)
        self.hot = i
        self.run0 = now   # Restart the hub preview

    def ball_scale(self, i, now=None):
        g = self.grow.get(i)
        if not g:
            return 1.16 if i == self.hot else 1.0
        return tween(now or time.perf_counter(), g[0], .22, SPRING, g[1], g[2])


# ===== [HUB] Middle disc =====
# box-shadow: 0 5px 0 #000, 0 0 0 1.5px rgba(255,255,255,.07), 0 18px 40px rgba(0,0,0,.45)
# open: scale .4 -> 1 over .42s spring, opacity 0 -> 1 over .1s
def draw_hub(st, t):
    k = tween(t, 0, .42, SPRING, .4, 1.0)
    op = min(1.0, t / .1)
    s = st.s * k
    r = C / 2 * s
    x, y = st.cx, st.cy
    shapes.circle(x, y - 18 * s, r, (0, 0, 0, .45 * op), soft=20 * s)   # Soft shadow
    shapes.circle(x, y - 5 * s, r, (0, 0, 0, op))                        # Lip
    shapes.circle(x, y, r + 1.5 * s, (1, 1, 1, .07 * op))                # Faint ring
    if st.err:   # .sw.err: red disc, only the words (top 62px, 14px, ink)
        shapes.circle(x, y, r, fade(RED, op))
        shapes.text(st.err, x, y + (C / 2 - 75.6) * s, 14 * s, fade(INK, op), "600")
        return
    shapes.circle(x, y, r, fade(HUB_BG, op))                             # Disc
    if st.kind == 'tools':
        draw_tool(st, s, op)
    else:
        draw_preview(st, t, s, op)


# ===== [PREVIEW] Curve + handles, name, running dot (hub box is 144 x 144) =====
def draw_preview(st, t, s, op):
    p = st.shown()
    if not p:
        return
    pal = st.pal

    def P(hx, hy):   # Hub box px -> region px
        return (st.cx + (hx - C / 2) * s, st.cy + (C / 2 - hy) * s)

    ox, oy, w, h = 44, 34, 56, 44   # showCurve()

    def G(x, y):
        return P(ox + x * w, oy + (1 - y) * h)

    a, b = G(0, 0), G(1, 1)
    h1, h2 = G(p[1], p[2]), G(p[3], p[4])
    shapes.dashed(a, h1, 1.5 * s, fade(pal["mid"], .8 * op), 3 * s, 3 * s)   # .swArm.in
    shapes.dashed(b, h2, 1.5 * s, fade(pal["out"], .8 * op), 3 * s, 3 * s)   # .swArm.out
    shapes.line(shapes.bezier(a, h1, h2, b), 4.5 * s, fade(pal["mid"], op))  # .swCurve
    shapes.circle(h1[0], h1[1], 4.5 * s, fade(pal["mid"], op))               # .swDot.in
    shapes.circle(h2[0], h2[1], 4.5 * s, fade(pal["out"], op))               # .swDot.out

    nx, ny = P(C / 2, 106.6)   # .swName: top 92px, 15px -> baseline
    shapes.text(p[0], nx, ny, 15 * s, fade(pal["mid"], op), "600")

    # .swTrack 44 x 2 at top 120, .swRun 7px dot, 1.5s loop: hold 12%, move to 72%, hold
    tx, ty = P(C / 2, 121)
    tl, tr = tx - 22 * s + 1 * s, tx + 22 * s - 1 * s
    shapes.line([(tl, ty), (tr, ty)], 2 * s, (1, 1, 1, .13 * op))
    u = ((time.perf_counter() - st.run0) % 1.5) / 1.5
    key = tuple(p[1:5])
    ease = st.eases.get(key)
    if ease is None:
        ease = st.eases[key] = cubic_bezier(*key)
    v = 0.0 if u < .12 else (ease((u - .12) / .6) if u < .72 else 1.0)
    shapes.circle(tx - 22 * s + v * 44 * s, ty, 3.5 * s, fade(pal["mid"], op))


# ===== [TOOL] Middle of the tools page: big code, then mouse icon + what a click does =====
# .swCode 600 25px Fredoka Chip in --mid. .swRow.on 500 11.5px #f4f1ea, its icon in --mid
ROW_ON = hexc('#f4f1ea')


def draw_tool(st, s, op):
    p = st.shown()
    if not p:
        return
    pal = st.pal

    def P(hx, hy):   # Hub box px -> window px
        return (st.cx + (hx - C / 2) * s, st.cy + (C / 2 - hy) * s)

    x, y = P(C / 2, 69.7)   # Column of 25 + 5 + 4 + 14, centred: code baseline
    shapes.text(p[0], x, y, 25 * s, fade(pal["mid"], op), "chip")

    size = 11.5 * s
    w = shapes.text_width(p[1], size, "500")
    left = st.cx - (10 * s + 6 * s + w) / 2   # Icon 10 + gap 6 + words
    ix, iy = left + 5 * s, P(0, 89)[1]        # Icon middle
    mid = fade(pal["mid"], op)
    # Mouse: 8.6 x 12.6 outline, rx 4, stroke 1.4, left button filled
    shapes.capsule(ix, iy + 2.3 * s, ix, iy - 2.3 * s, 5 * s, mid)
    shapes.capsule(ix, iy + 2.3 * s, ix, iy - 2.3 * s, 3.6 * s, fade(HUB_BG, op))
    shapes.circle(ix - 1.7 * s, iy + 3.4 * s, 1.9 * s, mid)
    shapes.text(p[1], left + 16 * s, P(0, 93.2)[1], size, fade(ROW_ON, op), "500", align="left")


# ===== [BALLS] Ring of 12 =====
# .swB: 50px, from the middle at scale .2 to its spot at scale 1, .46s spring, 16ms apart
# .swBi: --ball with 0 4px 0 --lip. Hot: --acc, x1.16. Tinted: own colour, edge x.72
def draw_balls(st, t):
    n = len(st.items)
    pal = st.pal
    tools = st.kind == 'tools'
    t = time.perf_counter() - st.ball0
    for i, p in enumerate(st.items):
        d = i * .016
        if t < d:
            continue
        k = tween(t, d, .46, SPRING, 0.0, 1.0)
        op = min(1.0, (t - d) / .08)
        a = math.radians(i * 360 / n - 90)
        bx = st.cx + math.cos(a) * R * st.s * k
        by = st.cy - math.sin(a) * R * st.s * k   # CSS y down
        hot, cur = i == st.hot, i == st.cur
        sc = st.s * (.2 + .8 * k) * st.ball_scale(i)
        r = B / 2 * sc
        tint = hexc(p[5]) if not tools and p[5] else None

        if tint:
            bg, lip = tint, deep(tint)
            ring = (WHITE, 3) if hot else ((pal["acc"], 2.5) if cur else None)
        elif hot:
            bg, lip, ring = pal["acc"], pal["accLip"], None
        else:
            bg, lip = pal["ball"], pal["lip"]
            ring = (pal["acc"], 2.5) if cur else None

        if ring:   # Listed last in box-shadow = drawn under
            shapes.circle(bx, by, r + ring[1] * sc, fade(ring[0], op))
        shapes.circle(bx, by - 4 * sc, r, fade(lip, op))
        shapes.circle(bx, by, r, fade(bg, op))
        if tools:   # .swBi label: 600 12.5px Fredoka Chip, ink
            shapes.text(p[0], bx, by - 4.5 * sc, 12.5 * sc, fade(INK, op), "chip")
        else:
            draw_icon(p, bx, by, sc, fade(INK, op))


def draw_icon(p, x, y, s, color):
    """Curve icon: svg 26 x 22, path(p, 3, 3, 20, 16), ink stroke 2.8, round caps."""
    def G(cx, cy):
        X, Y = 3 + cx * 20, 3 + (1 - cy) * 16
        return (x + (X - 13) * s, y + (11 - Y) * s)
    shapes.line(shapes.bezier(G(0, 0), G(p[1], p[2]), G(p[3], p[4]), G(1, 1), 28), 2.8 * s, color)


# ===== [PILL] Page label under the ring: "Graph · 1/2" =====
# .swPg: top R + 42, 500 12px #d6d6cf. span: padding 3px 10px, #141413, 0 3px 0 #000 + faint ring
# Fades in over .2s after .15s
PILL_INK = hexc('#d6d6cf')


def draw_pill(st, t):
    op = min(1.0, max(0.0, (t - .15) / .2))
    if op <= 0 or st.err:
        return
    s = st.s
    n = st.KINDS.index(st.kind) + 1
    words = "%s  \u00b7  %d/%d" % (st.NAMES[st.kind], n, len(st.KINDS))
    size = 12 * s
    w = shapes.text_width(words, size, "500")
    r = 10.25 * s                          # Half of 12px line + 3px padding each side
    y = st.cy - (R + 42) * s - r           # Middle of the pill
    a, b = st.cx - w / 2 - 10 * s + r, st.cx + w / 2 + 10 * s - r
    shapes.capsule(a, y - 3 * s, b, y - 3 * s, r, (0, 0, 0, op))            # Lip
    shapes.capsule(a, y, b, y, r + 1.5 * s, (1, 1, 1, .07 * op))            # Faint ring
    shapes.capsule(a, y, b, y, r, fade(HUB_BG, op))
    shapes.text(words, st.cx, y - 4.3 * s, size, fade(PILL_INK, op), "500")


# ===== [DRAW] Draw handler: runs in every region of the window, each draws its own piece =====
def draw(st):
    ctx = bpy.context
    reg, win = ctx.region, ctx.window
    if reg is None or win is None or win.as_pointer() != st.win_ptr:
        return
    e = REACH * st.s
    if (st.cx + e < reg.x or st.cx - e > reg.x + reg.width
            or st.cy + e < reg.y or st.cy - e > reg.y + reg.height):
        return   # Wheel does not reach this region
    t = st.age()
    shapes.LINEAR = reg.type == 'WINDOW' and ctx.area is not None and ctx.area.type in LINEAR_SPACES
    gpu.matrix.push()
    gpu.matrix.translate((-reg.x, -reg.y))   # Window px -> this region's px
    gpu.state.blend_set('ALPHA')
    try:
        draw_hub(st, t)
        draw_balls(st, t)
        draw_pill(st, t)
        shapes.flush()
    finally:
        shapes.clear()
        gpu.state.blend_set('NONE')
        gpu.matrix.pop()
