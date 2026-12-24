# Layers card inside a Tooly Box: an AE-style layer timeline
# Map: [LOOK] [STATE] [DATA] [LAYOUT] [DRAW] [KEYS] [SELECT] [MOUSE] [TYPING]
# Every object is a layer row with a layer bar (gaps where Tooly Hide hides it). Twirl a layer open
# to see Position / Rotation / Scale + everything else it animates, with stopwatches and AE key
# shapes (ease = hourglass, linear = diamond, hold = square). Drag keys or whole bars in time.
# Key selection IS Blender's key selection: select here, then Ctrl+E (Tooly wheel) or the Graph card eases it.
# Unlike the Graph / Bouncy cards it does not scale as one picture: it fills the editor like AE's timeline.
import math
import time
import bpy
from . import easing, stopwatch
from .graphbox import grow
from .wheel import shapes
from .wheel.shapes import hexc

# ===== [LOOK] =====
CARD_BG = hexc('#0c0c0c')
ROW_A = hexc('#121212')
ROW_B = hexc('#161616')
ROW_SEL = hexc('#232323')
PROP_BG = hexc('#0f0f0f')
RULER = hexc('#1a1a1a')
TICK = hexc('#3a3a36')
ON_CARD = hexc('#FFF4E3')
DIM = (*ON_CARD[:3], .55)
FAINT = (*ON_CARD[:3], .3)
CTI = hexc('#2FA8FF')
KEY = hexc('#e8e4dc')
KEY_SEL = hexc('#ffd23f')
WORK = hexc('#3a3a3a')
CHIP = hexc('#1f1f1f')
CHIP_ON = hexc('#FFF4E3')
RED = hexc('#ff4a4a')
SW_ON = hexc('#2FA8FF')
LABEL = {                        # AE label colours by object type
    'MESH': hexc('#a4c8c8'),     # Aqua
    'CAMERA': hexc('#e5bcc9'),   # Pink
    'LIGHT': hexc('#e4d84c'),    # Yellow
    'EMPTY': hexc('#b53838'),    # Red (AE nulls)
    'FONT': hexc('#f6b07a'),     # Peach (text)
    'ARMATURE': hexc('#a9a9ca'),  # Lavender
}
OTHER = hexc('#8e9a7a')          # Sea foam
CHIPS = (("anim", "Animated"), ("sel", "Selected"), ("MESH", "Mesh"), ("CAMERA", "Camera"),
         ("LIGHT", "Light"), ("EMPTY", "Null"), ("OTHER", "Other"))
TYPES = ("MESH", "CAMERA", "LIGHT", "EMPTY")
SKIP = ("hide_render", "delta_scale")      # Tooly Hide: shown as gaps in the bar, not as rows

# Sizes in UI units (x ui scale)
PADX = 14
TITLE_H = 44
CHIP_H = 22
RULER_H = 26
ROW_H = 28
PROP_H = 24
KEY_R = 5.5


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, 1.0)


# ===== [STATE] =====
def new_state():
    return {"open": set(), "scroll": 0.0, "flt": set(), "drag": None, "box": None, "hover": None,
            "anim": {}, "_shift": False}


# ===== [DATA] Layers, properties, keys =====
def label(ob):
    return LABEL.get(ob.type, OTHER)


def owner(ob, own):
    return ob.data if own == 'd' else ob


def animated(ob):
    return bool(easing.id_fcurves(ob)) or (ob.data is not None and hasattr(ob.data, "animation_data") and bool(easing.id_fcurves(ob.data)))


def layers(context, st):
    out = []
    sel = set(context.selected_objects or [])
    types = st["flt"] & set(TYPES + ("OTHER",))
    for ob in context.view_layer.objects:
        if "anim" in st["flt"] and not animated(ob):
            continue
        if "sel" in st["flt"] and ob not in sel:
            continue
        if types and (ob.type if ob.type in TYPES else "OTHER") not in types:
            continue
        out.append(ob)
    return out


def props(ob):
    """(own, path) rows when twirled open: P R S always, then everything else animated."""
    main = [('o', stopwatch.path_of(ob, 'P')), ('o', stopwatch.path_of(ob, 'R')), ('o', stopwatch.path_of(ob, 'S'))]
    out = list(main)
    for own in ('o', 'd'):
        idb = owner(ob, own)
        if idb is None or not hasattr(idb, "animation_data"):
            continue
        for fc in easing.id_fcurves(idb):
            if fc.data_path in SKIP or (own, fc.data_path) in out:
                continue
            if own == 'o' and fc.data_path.startswith(("rotation_",)) and ('o', fc.data_path) not in main:
                continue
            out.append((own, fc.data_path))
    return out


def keys(idb, path):
    """[(frame, in, out, selected)] with in / out = 'BEZIER' 'LINEAR' 'CONSTANT' (AE key shape halves)."""
    seen, sel = {}, set()
    for fc in stopwatch.curves(idb, path):
        pts = list(fc.keyframe_points)
        for i, k in enumerate(pts):
            f = round(k.co.x, 3)
            if k.select_control_point:
                sel.add(f)
            if f in seen:
                continue
            seen[f] = (pts[i - 1].interpolation if i else 'LINEAR', k.interpolation)
    return [(f, a, b, f in sel) for f, (a, b) in sorted(seen.items())]


def value_text(ob, own, path):
    try:
        v = owner(ob, own).path_resolve(path)
    except Exception:
        return ""
    rot = path.startswith("rotation_euler")
    try:
        vals = list(v)
    except TypeError:
        vals = [v]
    out = []
    for x in vals[:4]:
        if isinstance(x, bool):
            out.append("on" if x else "off")
        elif isinstance(x, (int, float)):
            x = math.degrees(x) if rot else x
            out.append(("%.1f" % x).rstrip('0').rstrip('.') if abs(x) < 1000 else "%d" % x)
    return ", ".join(out) + ("°" if rot and out else "")


def visible(ob, f0, f1):
    """Frame spans where the layer shows (Tooly Hide keys hide_render)."""
    fc = next((c for c in easing.id_fcurves(ob) if c.data_path == "hide_render"), None)
    if fc is None:
        return [] if ob.hide_render else [(f0, f1)]
    out, start = [], None
    for f in range(f0, f1 + 1):
        on = fc.evaluate(f) < .5
        if on and start is None:
            start = f
        if not on and start is not None:
            out.append((start, f - 1))
            start = None
    if start is not None:
        out.append((start, f1))
    return out


# ===== [LAYOUT] =====
class Lay:
    def __init__(self, context, region, st):
        self.u = u = context.preferences.system.dpi / 72            # Blender's own UI scale (retina included)
        self.w, self.h = region.width, region.height
        sc = context.scene
        self.f0, self.f1 = sc.frame_start, sc.frame_end
        self.lw = max(230 * u, min(340 * u, self.w * .32))
        self.tx0 = self.lw + 10 * u
        self.tx1 = self.w - PADX * u
        self.fa, self.fb = self.f0 - .5, self.f1 + .5
        self.ppf = max(.01, (self.tx1 - self.tx0) / max(1.0, self.fb - self.fa))
        self.title_y = self.h - 30 * u
        self.chip_top = self.h - TITLE_H * u - 4 * u
        self.ruler_top = self.chip_top - CHIP_H * u - 10 * u
        self.rows_top = self.ruler_top - RULER_H * u
        self.rows_bot = 8 * u
        self.rows = []
        y = self.rows_top + st["scroll"]
        for i, ob in enumerate(layers(context, st)):
            self.rows.append({"k": "layer", "ob": ob, "i": i + 1, "top": y, "h": ROW_H * u})
            y -= ROW_H * u
            if ob.name in st["open"]:
                for own, path in props(ob):
                    self.rows.append({"k": "prop", "ob": ob, "own": own, "path": path, "top": y, "h": PROP_H * u})
                    y -= PROP_H * u
        self.content = self.rows_top + st["scroll"] - y

    def fx(self, f):
        return self.tx0 + (f - self.fa) * self.ppf

    def xf(self, x):
        return self.fa + (x - self.tx0) / self.ppf

    def shown(self, r):
        return r["top"] <= self.rows_top + .5 and r["top"] - r["h"] >= self.rows_bot - .5

    def chips(self):
        u = self.u
        x = PADX * u
        out = []
        for k, name in CHIPS:
            w = shapes.text_width(name, int(11 * u), "500") + 20 * u
            out.append((k, name, x, w))
            x += w + 6 * u
        return out

    def close(self):
        u = self.u
        return self.w - 24 * u, self.h - 24 * u, 12 * u


# ===== [DRAW] =====
def tri(a, b, c, col):
    shapes.tri(a, b, c, col)


def half(x, y, s, kind, side, col):
    """One half of an AE key shape. side: -1 left, +1 right."""
    if kind == 'CONSTANT':                        # Hold: square half
        e = x + side * s * .85
        tri((x, y - s), (e, y - s), (e, y + s), col)
        tri((x, y - s), (e, y + s), (x, y + s), col)
    elif kind == 'LINEAR':                        # Linear: diamond half
        tri((x, y - s), (x + side * s, y), (x, y + s), col)
    else:                                         # Ease: hourglass half
        tri((x, y), (x + side * s, y + s), (x + side * s, y - s), col)


def key_shape(x, y, s, kin, kout, col):
    half(x, y, s, kin, -1, col)
    half(x, y, s, kout, 1, col)


def fit(words, size, w, key="500"):
    if shapes.text_width(words, size, key) <= w:
        return words
    while words and shapes.text_width(words + "…", size, key) > w:
        words = words[:-1]
    return words + "…"


def ticks(L):
    u = L.u
    for step in (1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000):
        if step * L.ppf >= 46 * u:
            return step
    return 1000


def draw(region, st):
    ctx = bpy.context
    L = Lay(ctx, region, st)
    u = L.u
    sc = ctx.scene
    sel = set(ctx.selected_objects or [])
    act = ctx.active_object
    shapes.capsule(-L.h, L.h / 2, L.w + L.h, L.h / 2, L.h, CARD_BG)
    # Rows
    for n, r in enumerate(L.rows):
        if not L.shown(r):
            continue
        top, h, ob = r["top"], r["h"], r["ob"]
        y = top - h / 2
        if r["k"] == "layer":
            bg = ROW_SEL if ob in sel else (ROW_A if r["i"] % 2 else ROW_B)
            shapes.rrect(0, top - h, L.w, h - 1, 1, bg)
            lab = label(ob)
            spin = grow(st, "tw:" + ob.name, ob.name in st["open"], .18)
            cx, s = PADX * u + 4 * u, 4.5 * u
            a = math.radians(-90 * spin)
            pts = [(s * .9, 0), (-s * .6, s), (-s * .6, -s)]
            pts = [(cx + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a)) for px, py in pts]
            tri(*pts, ON_CARD if animated(ob) else FAINT)
            shapes.rrect(PADX * u + 16 * u, y - 5 * u, 10 * u, 10 * u, 2.5 * u, lab)
            for vs, ve in visible(ob, L.f0, L.f1):
                x0, x1 = L.fx(vs - .5), L.fx(ve + .5)
                shapes.rrect(x0, top - h + 5 * u, max(2 * u, x1 - x0), h - 11 * u, 4 * u,
                             mix(CARD_BG, lab, .8 if ob in sel else .5))
        else:
            shapes.rrect(0, top - h, L.w, h - 1, 1, PROP_BG)
            idb = owner(ob, r["own"])
            on = idb is not None and stopwatch.on(idb, r["path"])
            sx = PADX * u + 26 * u
            shapes.circle(sx, y, 6.5 * u, SW_ON if on else hexc('#3a3a36'))
            shapes.circle(sx, y, 4.6 * u, hexc('#0f0f0f') if not on else SW_ON)
            shapes.line([(sx, y), (sx, y + 3.4 * u)], 1.4 * u, hexc('#0c0c0c') if on else DIM)
            shapes.line([(sx, y), (sx + 2.6 * u, y)], 1.4 * u, hexc('#0c0c0c') if on else DIM)
            if on:
                for f, kin, kout, on_ in keys(idb, r["path"]):
                    x = L.fx(f)
                    if L.tx0 - 6 * u <= x <= L.tx1 + 6 * u:
                        key_shape(x, y, KEY_R * u, kin, kout, KEY_SEL if on_ else KEY)
    shapes.flush()
    # Row words (after the shapes)
    for r in L.rows:
        if not L.shown(r):
            continue
        top, h, ob = r["top"], r["h"], r["ob"]
        y = top - h / 2 - 4 * u
        if r["k"] == "layer":
            size = int(12 * u)
            shapes.text(str(r["i"]), PADX * u + 32 * u, y, int(11 * u), FAINT, key="500", align="left")
            nx = PADX * u + 50 * u
            name = fit(ob.name, size, L.lw - nx - 8 * u, "600")
            shapes.text(name, nx, y, size, ON_CARD if ob in sel else (*ON_CARD[:3], .85), key="600" if ob == act else "500", align="left")
        else:
            size = int(11 * u)
            nx = PADX * u + 40 * u
            nm = stopwatch.nice(r["path"])
            shapes.text(fit(nm, size, 110 * u), nx, y, size, (*ON_CARD[:3], .8), key="500", align="left")
            vt = value_text(ob, r["own"], r["path"])
            vt = fit(vt, size, L.lw - nx - 118 * u)
            shapes.text(vt, L.lw - 6 * u - shapes.text_width(vt, size, "500"), y, size, (*CTI[:3], .9), key="500", align="left")
    # Ruler, work area, CTI
    shapes.rrect(0, L.rows_top, L.w, L.h - L.rows_top, 1, CARD_BG)          # Covers rows scrolled under the top
    shapes.rrect(L.tx0 - 4 * u, L.rows_top + 1, L.tx1 - L.tx0 + 8 * u, RULER_H * u - 2, 4 * u, RULER)
    if sc.use_preview_range:
        a, b = L.fx(sc.frame_preview_start - .5), L.fx(sc.frame_preview_end + .5)
        shapes.rrect(max(L.tx0, a), L.rows_top + 3 * u, min(L.tx1, b) - max(L.tx0, a), 5 * u, 2 * u, WORK)
    step = ticks(L)
    f = int(math.ceil(L.f0 / step) * step)
    labels = []
    while f <= L.f1:
        x = L.fx(f)
        shapes.line([(x, L.rows_top + 3 * u), (x, L.rows_top + 9 * u)], 1 * u, TICK)
        labels.append((f, x))
        f += step
    cx = L.fx(sc.frame_current)
    if L.tx0 - 2 <= cx <= L.tx1 + 2:
        shapes.line([(cx, L.rows_bot), (cx, L.rows_top)], 1.2 * u, CTI)
        shapes.rrect(cx - 15 * u, L.rows_top + 3 * u, 30 * u, RULER_H * u - 6 * u, 5 * u, CTI)
    shapes.flush()
    for f, x in labels:
        if abs(x - cx) > 22 * u:
            shapes.text(str(f), x, L.rows_top + 12 * u, int(10 * u), DIM, key="500")
    if L.tx0 - 2 <= cx <= L.tx1 + 2:
        shapes.text(str(sc.frame_current), cx, L.rows_top + 9 * u, int(11 * u), hexc('#0c0c0c'), key="600")
    # Left header: column names
    shapes.text("#", PADX * u + 32 * u, L.rows_top + 9 * u, int(10 * u), FAINT, key="500", align="left")
    shapes.text("Layer Name", PADX * u + 50 * u, L.rows_top + 9 * u, int(10 * u), FAINT, key="500", align="left")
    # Title, filters, close
    shapes.text("Layers", PADX * u, L.title_y, int(24 * u), ON_CARD, align="left")
    n = len([r for r in L.rows if r["k"] == "layer"])
    shapes.text("%d layers" % n, PADX * u + shapes.text_width("Layers", int(24 * u), "600") + 10 * u, L.title_y, int(11 * u), DIM, key="500", align="left")
    for k, name, x, w in L.chips():
        on = k in st["flt"]
        hot = st["hover"] == ("chip", k)
        shapes.rrect(x, L.chip_top - CHIP_H * u, w, CHIP_H * u, CHIP_H * u / 2, CHIP_ON if on else (hexc('#2a2a2a') if hot else CHIP))
    shapes.flush()
    for k, name, x, w in L.chips():
        on = k in st["flt"]
        shapes.text(name, x + w / 2, L.chip_top - CHIP_H * u + 7 * u, int(11 * u), hexc('#0c0c0c') if on else ON_CARD, key="500")
    cx, cy, r = L.close()
    shapes.circle(cx, cy, r, RED if st["hover"] == ("close",) else hexc('#242422'))
    d = r * .32
    shapes.line([(cx - d, cy - d), (cx + d, cy + d)], 2 * u, ON_CARD)
    shapes.line([(cx - d, cy + d), (cx + d, cy - d)], 2 * u, ON_CARD)
    # Box select
    b = st["box"]
    if b:
        x0, x1 = sorted((b[0], b[2]))
        y0, y1 = sorted((b[1], b[3]))
        c = (*CTI[:3], 1.0)
        for ax, ay, bx, by in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
            shapes.line([(ax, ay), (bx, by)], 1.2 * u, c)
    # Scroll bar
    view = L.rows_top - L.rows_bot
    if L.content > view + 1:
        frac = view / L.content
        bh = max(20 * u, view * frac)
        by = L.rows_top - (view - bh) * (st["scroll"] / max(1.0, L.content - view)) - bh
        shapes.capsule(L.w - 5 * u, by + 3 * u, L.w - 5 * u, by + bh - 3 * u, 2 * u, hexc('#3a3a36'))
    shapes.flush()


# ===== [KEYS] Select, move, delete =====
def kps_at(idb, path, f):
    out = []
    for fc in stopwatch.curves(idb, path):
        for k in fc.keyframe_points:
            if abs(k.co.x - f) < .01:
                out.append((fc, k))
    return out


def shift_points(pts, d):
    """Move keys in time. No re-sort here: that would break the held key references mid-drag
    (release() sorts once at the end)."""
    for fc, k in pts:
        k.co.x += d
        k.handle_left.x += d
        k.handle_right.x += d


def sel_points(context, L=None):
    """Selected keys. With L: only on rows you can see (twirled open), so keys Blender left
    selected somewhere else (camera lens, Hide keys...) never move or get deleted by surprise."""
    pts = []
    if L is not None:
        for r in L.rows:
            if r["k"] == "prop":
                idb = owner(r["ob"], r["own"])
                for fc in stopwatch.curves(idb, r["path"]) if idb is not None else []:
                    if not fc.lock:
                        pts += [(fc, k) for k in fc.keyframe_points if k.select_control_point]
        return pts
    for ob in context.view_layer.objects:
        for idb in (ob, ob.data):
            if idb is None or not hasattr(idb, "animation_data"):
                continue
            for fc in easing.id_fcurves(idb):
                pts += [(fc, k) for k in fc.keyframe_points if k.select_control_point]
    return pts


def merge_same_frames(fcs, moved):
    """After a move: a moved key lands on another key = the other goes (AE replaces it)."""
    for fc in fcs:
        pts = list(fc.keyframe_points)
        byf = {}
        for k in pts:
            byf.setdefault(round(k.co.x, 3), []).append(k)
        for f, ks in byf.items():
            if len(ks) > 1:
                for k in ks:
                    if (fc.data_path, fc.array_index, f) not in moved:
                        fc.keyframe_points.remove(k)
                        break
        fc.update()


def delete_keys(context, L):
    """Selected keys on the rows you can see."""
    n = 0
    for r in L.rows:
        if r["k"] != "prop":
            continue
        idb = owner(r["ob"], r["own"])
        if idb is None:
            continue
        for fc in stopwatch.curves(idb, r["path"]):
            if fc.lock:
                continue
            for k in reversed([k for k in fc.keyframe_points if k.select_control_point]):
                fc.keyframe_points.remove(k)
                n += 1
        stopwatch.drop_empty(idb, r["path"])
    return n


# ===== [SELECT] Card selection = Blender's key selection (the wheel and Graph card use it) =====
def select_keys(context, ids, add=False, toggle=False):
    """ids: (object name, own, path, frame). add: keep what is selected (Shift). toggle: flip them (Shift-click)."""
    if not add:
        for fc, k in sel_points(context):
            k.select_control_point = k.select_left_handle = k.select_right_handle = False
    for name, own, path, f in ids:
        ob = bpy.data.objects.get(name)
        idb = owner(ob, own) if ob else None
        if idb is None:
            continue
        pts = kps_at(idb, path, f)
        to = not all(k.select_control_point for _, k in pts) if toggle else True
        for fc, k in pts:
            k.select_control_point = k.select_left_handle = k.select_right_handle = to
        if to and not ob.select_get():
            try:
                ob.select_set(True)                       # The wheel eases keys of selected objects
            except Exception:
                pass


def in_box(context, region, st, b):
    L = Lay(context, region, st)
    x0, x1 = sorted((b[0], b[2]))
    y0, y1 = sorted((b[1], b[3]))
    out = []
    for r in L.rows:
        if r["k"] != "prop" or not L.shown(r):
            continue
        yc = r["top"] - r["h"] / 2
        if not (y0 - 4 * L.u <= yc <= y1 + 4 * L.u):
            continue
        idb = owner(r["ob"], r["own"])
        if idb is None:
            continue
        for f, _, _, _ in keys(idb, r["path"]):
            if x0 <= L.fx(f) <= x1:
                out.append((r["ob"].name, r["own"], r["path"], f))
    return out


def all_points(ob):
    pts = []
    for idb in (ob, ob.data):
        if idb is None or not hasattr(idb, "animation_data"):
            continue
        for fc in easing.id_fcurves(idb):
            pts += [(fc, k) for k in fc.keyframe_points]
    return pts


def undo(words):
    try:
        bpy.ops.ed.undo_push(message="Tooly " + words)
    except Exception:
        pass


# ===== [MOUSE] =====
def hit(context, region, st, px, py):
    L = Lay(context, region, st)
    u = L.u
    cx, cy, r = L.close()
    if math.hypot(px - cx, py - cy) <= r * 1.3:
        return ("close",), L
    for k, name, x, w in L.chips():
        if x <= px <= x + w and L.chip_top - CHIP_H * u <= py <= L.chip_top:
            return ("chip", k), L
    if L.rows_top <= py <= L.rows_top + RULER_H * u and px >= L.tx0 - 6 * u:
        return ("ruler",), L
    if py > L.rows_top or py < L.rows_bot:
        return None, L
    for r in L.rows:
        if not (r["top"] - r["h"] <= py <= r["top"]):
            continue
        ob = r["ob"]
        if r["k"] == "layer":
            if px < PADX * u + 14 * u:
                return ("twirl", ob.name), L
            if px < L.lw:
                return ("layer", ob.name), L
            return ("bar", ob.name), L
        sx = PADX * u + 26 * u
        if abs(px - sx) <= 9 * u:
            return ("sw", ob.name, r["own"], r["path"]), L
        if px >= L.tx0 - 8 * u:
            idb = owner(ob, r["own"])
            if idb is not None:
                best = None
                for f, _, _, _ in keys(idb, r["path"]):
                    d = abs(L.fx(f) - px)
                    if d <= 8 * u and (best is None or d < best[0]):
                        best = (d, f)
                if best:
                    return ("key", ob.name, r["own"], r["path"], best[1]), L
            return ("lane", ob.name), L
        return ("prop", ob.name), L
    return None, L


def hover(region, st, px, py):
    h, _ = hit(bpy.context, region, st, px, py)
    changed = h != st["hover"]
    st["hover"] = h
    return changed


def select_layer(context, name, shift):
    ob = bpy.data.objects.get(name)
    if ob is None:
        return
    if not shift:
        for o in context.selected_objects:
            o.select_set(False)
    try:
        ob.select_set(not (shift and ob.select_get() and context.view_layer.objects.active == ob))
        context.view_layer.objects.active = ob
    except Exception:
        pass


def press(context, region, st, px, py):
    h, L = hit(context, region, st, px, py)
    st["hover"] = h
    shift = st.get("_shift", False)
    if not h or h[0] == "lane":
        if py <= L.rows_top and px >= L.tx0 - 8 * L.u:   # Timeline area: box select
            st["drag"] = {"kind": "box", "x0": px, "y0": py, "add": shift, "region": region}
            st["box"] = (px, py, px, py)
            return "drag"
        if not h and not shift:
            select_keys(context, [])
        return None
    k = h[0]
    if k == "close":
        return "close"
    if k == "chip":
        st["flt"] ^= {h[1]}
        st["scroll"] = 0.0
        return None
    if k == "ruler":
        st["drag"] = {"kind": "scrub"}
        drag(region, st, px, py)
        return "drag"
    if k == "twirl":
        st["open"] ^= {h[1]}
        return None
    if k == "layer":
        select_layer(context, h[1], shift)
        return None
    if k == "bar":
        select_layer(context, h[1], shift)
        ob = bpy.data.objects.get(h[1])
        st["drag"] = {"kind": "bar", "ob": h[1], "x0": px, "done": 0, "pts": all_points(ob) if ob else []}
        return "drag"
    if k == "sw":
        ob = bpy.data.objects.get(h[1])
        idb = owner(ob, h[2])
        if idb is not None:
            if stopwatch.on(idb, h[3]):
                stopwatch.stop(idb, h[3])
            else:
                stopwatch.key(idb, h[3], context.scene.frame_current)
            undo("stopwatch")
        return None
    if k == "key":
        kid = h[1:]
        if shift:
            select_keys(context, [kid], add=True, toggle=True)
            return None
        pts = kps_at(owner(bpy.data.objects[kid[0]], kid[1]), kid[2], kid[3])
        if not all(k.select_control_point for _, k in pts):
            select_keys(context, [kid])
        st["drag"] = {"kind": "keys", "x0": px, "done": 0, "pts": sel_points(context, L), "kid": kid}
        return "drag"
    if k == "prop":
        if not shift:
            select_keys(context, [])
        return None
    return None


def rpress(context, region, st, px, py):
    return None


def drag(region, st, px, py):
    d = st["drag"]
    if not d:
        return
    L = Lay(bpy.context, region, st)
    if d["kind"] == "box":
        st["box"] = (d["x0"], d["y0"], px, py)
        return
    if d["kind"] == "scrub":
        f = int(round(L.xf(px)))
        f = max(L.f0, min(L.f1, f))
        if f != bpy.context.scene.frame_current:
            bpy.context.scene.frame_set(f)
        return
    want = int(round((px - d["x0"]) / L.ppf))
    step = want - d["done"]
    if not step:
        return
    shift_points(d["pts"], step)
    d["done"] = want


def release(st):
    d = st["drag"]
    st["drag"] = None
    if d and d["kind"] == "box":
        b, st["box"] = st["box"], None
        ctx = bpy.context
        region = d["region"]
        if b and (abs(b[2] - b[0]) > 3 or abs(b[3] - b[1]) > 3):
            select_keys(ctx, in_box(ctx, region, st, b), add=d["add"])
        elif not d["add"]:
            select_keys(ctx, [])
        return
    if d and d["kind"] == "keys" and not d.get("done"):
        select_keys(bpy.context, [d["kid"]])              # Clicked, not dragged: just this key (like AE)
        return
    if not d or d["kind"] == "scrub" or not d.get("done"):
        return
    fcs, moved = [], set()
    for fc, k in d["pts"]:
        try:
            moved.add((fc.data_path, fc.array_index, round(k.co.x, 3)))
            if fc not in fcs:
                fcs.append(fc)
        except Exception:
            pass
    for fc in fcs:
        fc.update()
    merge_same_frames(fcs, moved)
    undo("move keys" if d["kind"] == "keys" else "move layer")


def wheel(region, st, dy, event):
    L = Lay(bpy.context, region, st)
    view = L.rows_top - L.rows_bot
    st["scroll"] = max(0.0, min(max(0.0, L.content - view), st["scroll"] + dy * L.u))


# ===== [TYPING] =====
def key(context, st, ch, event):
    if event.type in ('DEL', 'BACK_SPACE') or ch == 'x':
        if delete_keys(context, Lay(context, context.region, st)):
            undo("delete keys")
        return True
    if ch == 'u':                                  # AE U: twirl open what is animated (selected layers, or all)
        obs = [o for o in (context.selected_objects or context.view_layer.objects) if animated(o)]
        names = {o.name for o in obs}
        if names and names <= st["open"]:
            st["open"] -= names
        else:
            st["open"] |= names
        return True
    return False
