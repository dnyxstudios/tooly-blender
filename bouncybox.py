# Bouncy card inside a Tooly Box: the AE Bouncy panel, redrawn
# Map: [LOOK] [STATE] [MOTION] [FIT] [SWITCH] [KEYS] [SLIDERS] [MSG] [DRAW] [MOUSE]
# The panel, switch and keys are pictures of the AE panel (assets/bouncy, made by Chrome from
# Bouncy's own SVG + CSS). Panel units = AE CSS px at k=1. Design units: card is 288 wide, y down.
# The work is done by bouncy.py. Feel numbers: [MOTION].
import json
import math
import os
import time
import bpy
from . import bouncy
from . import texicons
from .wheel import shapes
from .wheel.motion import SPRING, cubic_bezier
from .wheel.shapes import hexc

# ===== [LOOK] =====
CARD_BG = hexc('#0c0c0c')
ON_CARD = hexc('#FFF4E3')
ORANGE = hexc('#f58a2c')
CELL_INK = hexc('#050505')
WELL = hexc('#1c1a19')            # Switch track colour, used for the sliders
WELL_HI = hexc('#26231f')
MSG_BG = (0, 0, 0, .78)
MSG_INK = hexc('#9a948c')
RED = hexc('#ff4a4a')

W = 288
PAD = 12
TOP = 84
PANEL = (1170.98, 335.745)
P = W / PANEL[0]                  # Design units per panel unit
PANEL_H = PANEL[1] * P
SW = (70, 70, 110, 195.745)       # Switch, panel units
CELL = (195.745 - 8) / 2          # Thumb travel
KB = 195.745
KEYS = ('p', 's', 'r', 'a')
TYPED = ('p', 's', 'r')              # Typing A over the card steps a frame instead
NAMES = {'p': "Position", 's': "Scale", 'r': "Rotation", 'a': "Any animated"}
ORIGIN = {0: (107, 98, -9.298, -.49), 3: (103, 98, -5, -.5)}   # Key press origin + svg offset
SL_Y = PANEL_H + 18               # First slider
SL_H = 30
SL_GAP = 8
SLIDERS = (('a', "Amplitude", "%d"), ('f', "Frequency", "%.1f"), ('d', "Decay", "%.1f"))
FL_Y = SL_Y + 3 * (SL_H + SL_GAP)
FL_H = 28
CARD_H = FL_Y + FL_H + 40         # Room for the message

# ===== [MOTION] =====
DOWN = .07                        # Key goes down (s)
UP = .32                          # Key springs back (s)
EASE_DOWN = cubic_bezier(.3, 0, .8, 1)
EASE_UP = cubic_bezier(.3, 1.2, .5, 1)
STIFF, DAMP = 900.0, 60.0         # Switch spring (AE numbers)
RISE = .42
RISE_FROM = 18
RISE_AT = (.04, .15)              # Panel, sliders
MSG_TIME = 2.6
MSG_FADE = .3


# ===== [STATE] One per box (not saved) =====
def new_state():
    now = time.monotonic()
    return {"mode": 0, "pos": 0.0, "vel": 0.0, "last": now, "born": now, "hover": None,
            "drag": None, "tw": {}, "msg": None, "taps": {}}


def tween(st, key, to, dur, curve):
    cur = value(st, key)
    st["tw"][key] = {"from": cur, "to": to, "t0": time.monotonic(), "dur": dur, "curve": curve}


def value(st, key):
    a = st["tw"].get(key)
    if a is None:
        return 0.0
    u = min(1.0, (time.monotonic() - a["t0"]) / a["dur"])
    return a["from"] + (a["to"] - a["from"]) * a["curve"](u)


def step(st):
    now = time.monotonic()
    dt = min(.032, now - st["last"])
    st["last"] = now
    d = st["drag"]
    if not (d and d.get("kind") == "thumb" and not d.get("lock")):
        for _ in range(4):                      # Spring to the picked mode
            h = dt / 4
            st["vel"] += (-STIFF * (st["pos"] - st["mode"]) - DAMP * st["vel"]) * h
            st["pos"] = max(0.0, min(1.0, st["pos"] + st["vel"] * h))
        if abs(st["pos"] - st["mode"]) < .002 and abs(st["vel"]) < .02:
            st["pos"], st["vel"] = float(st["mode"]), 0.0
    for k, t in list(st["taps"].items()):        # Keyboard taps: up again
        if now - t > DOWN + .03:
            del st["taps"][k]
            tween(st, "k" + k, 0.0, UP, EASE_UP)


def rise(st, i):
    u = (time.monotonic() - st["born"] - RISE_AT[i]) / RISE
    if u <= 0:
        return None
    return (1 - SPRING(min(1.0, u))) * RISE_FROM


# ===== [FIT] =====
class Fit:
    def __init__(self, region):
        w, h = region.width, region.height
        self.rw, self.rh = w, h
        self.u = max(.2, min(w / (W + 2 * PAD), h / (TOP + CARD_H + PAD)))
        self.ox = (w - W * self.u) / 2
        self.oy = h - TOP * self.u
        self.sy = 0.0

    def x(self, dx):
        return self.ox + dx * self.u

    def y(self, dy):
        return self.oy - (dy + self.sy) * self.u

    def back(self, px, py):
        return (px - self.ox) / self.u, (self.oy - py) / self.u

    def close(self):
        return self.rw - 24 * self.u, self.rh - 24 * self.u, 12 * self.u


def quad(F, rect, chain=()):
    """Panel-unit rect -> 4 px corners. chain: (ox, oy, scale) in panel units, inner first."""
    x, y, w, h = rect
    out = []
    for cx, cy in ((x, y + h), (x + w, y + h), (x + w, y), (x, y)):
        for ox, oy, s in chain:
            cx, cy = ox + (cx - ox) * s, oy + (cy - oy) * s
        out.append((F.x(cx * P), F.y(cy * P)))
    return out


_rects = None


def rects():
    global _rects
    if _rects is None:
        with open(texicons.PACKS["bouncy"] + ".json", encoding="utf-8") as f:
            _rects = json.load(f)
    return _rects


def rr(F, dx, dy, w, h, r, color):
    shapes.rrect(F.x(dx), F.y(dy + h), w * F.u, h * F.u, r * F.u, color)


# ===== [SWITCH] Overshoot+ / Bounce Back =====
def thumb_rect(st):
    return (74, 74 + st["pos"] * CELL, 102, CELL)


def draw_switch(F, st):
    R = rects()
    texicons.image("track", quad(F, R["track"]["rect"]))
    unit = 50 / 20 * P * F.u                         # Icon 50 panel units wide
    for i, name in enumerate(("overshoot", "bounce")):
        texicons.draw(name, F.x(125 * P), F.y((74 + CELL * (i + .5)) * P), unit, CELL_INK, pack="modes")
    tx, ty, tw_, th = R["thumb"]["rect"]
    texicons.image("thumb", quad(F, (tx, ty + st["pos"] * CELL, tw_, th)))
    cy = F.y((74 + CELL * (.5 + st["pos"])) * P)
    a = max(0.0, min(1.0, 1 - st["pos"]))
    texicons.draw("overshoot", F.x(125 * P), cy, unit, (*ORANGE[:3], a), pack="modes")
    texicons.draw("bounce", F.x(125 * P), cy, unit, (*ORANGE[:3], 1 - a), pack="modes")


def snap(st, to, v=0.0):
    st["mode"] = to
    st["vel"] = v


# ===== [KEYS] P S R and the orange any key =====
def key_rect(i):
    return (240 + i * 221.745, 70, KB, KB)


def draw_keys(F, st, on):
    R = rects()
    for i, k in enumerate(KEYS):
        dn = value(st, "k" + k)
        kx, ky = key_rect(i)[:2]
        ox, oy, sx, sy = ORIGIN[3] if i == 3 else ORIGIN[0]
        o = (kx + sx + ox, ky + sy + oy)
        kb = (kx + KB / 2, ky + KB / 2, 1 - .05 * dn)
        tint = (1 - .08 * dn, 1 - .08 * dn, 1 - .08 * dn, 1.0)
        texicons.image("keys_bk%d" % i, quad(F, R["keys_bk%d" % i]["rect"], ((*o, 1 - .015 * dn), kb)), tint)
        texicons.image("keys_fr%d" % i, quad(F, R["keys_fr%d" % i]["rect"], ((*o, 1 - .07 * dn), kb)), tint)
        m = on.get(k) if k != 'a' else (next(iter(on.values())) if on else None)
        if m is not None:                            # On for the active object: a dot, lit for this mode
            c = ORANGE if m == st["mode"] else (*ON_CARD[:3], .55)
            shapes.circle(F.x((kx + KB - 26) * P), F.y((ky + 26) * P), 3.2 * F.u, c)
            shapes.flush()


def fire(context, st, k):
    try:
        r = bouncy.apply(context, k, st["mode"])
    except Exception as e:
        r = "ERR:" + str(e)
    if r.startswith("OK"):
        try:
            bpy.ops.ed.undo_push(message="Tooly Bouncy")
        except Exception:
            pass
    say(st, r.split(":", 1)[1], r.startswith("ERR"))


def tap(context, st, k):
    """Keyboard P / S / R / A over the card."""
    tween(st, "k" + k, 1.0, DOWN, EASE_DOWN)
    st["taps"][k] = time.monotonic()
    fire(context, st, k)


# ===== [SLIDERS] Amplitude, Frequency, Decay + Floor =====
def slider_rect(i):
    return (0, SL_Y + i * (SL_H + SL_GAP), W, SL_H)


def frac(k, v):
    lo, hi = bouncy.LIMITS[k]
    return (v - lo) / (hi - lo)


def draw_sliders(F, st, s):
    sub = (*ON_CARD[:3], .6)
    for i, (k, name, fmt) in enumerate(SLIDERS):
        x, y, w, h = slider_rect(i)
        hot = st["hover"] == "s:" + k or (st["drag"] and st["drag"].get("k") == k)
        rr(F, x, y, w, h, h / 2, WELL_HI if hot else WELL)
        f = max(0.0, min(1.0, frac(k, s[k])))
        fw = h + (w - h) * f
        rr(F, x, y, fw, h, h / 2, (*ORANGE[:3], .9 if hot else .75))
        shapes.flush()
        size = int(12 * F.u)
        shapes.text(name, F.x(x + 14), F.y(y + h / 2 + 4.5), size, ON_CARD, key="500", align="left")
        words = fmt % s[k]
        shapes.text(words, F.x(x + w - 14) - shapes.text_width(words, size, "500"), F.y(y + h / 2 + 4.5), size, sub, key="500", align="left")
    on = bool(s.get("fl"))
    dim = 1.0 if st["mode"] == 0 else .4              # Floor is for Overshoot+ only
    hot = st["hover"] == "floor"
    rr(F, 0, FL_Y, 96, FL_H, FL_H / 2, (*(ORANGE if on else (WELL_HI if hot else WELL))[:3], dim))
    shapes.flush()
    ink = CELL_INK if on else ON_CARD
    shapes.text("Floor", F.x(48), F.y(FL_Y + FL_H / 2 + 4.5), int(12 * F.u), (*ink[:3], dim), key="600")
    hint = "Double-click a slider: default"
    hs = int(10 * F.u)
    shapes.text(hint, F.x(W) - shapes.text_width(hint, hs, "500"), F.y(FL_Y + FL_H / 2 + 4), hs, (*ON_CARD[:3], .35), key="500", align="left")


def set_from_x(context, st, k, dx):
    x, y, w, h = slider_rect(0)
    f = max(0.0, min(1.0, (dx - x - h / 2) / (w - h)))
    lo, hi = bouncy.LIMITS[k]
    v = lo + (hi - lo) * f
    v = round(v) if k == 'a' else round(v, 1)
    bouncy.set_value(context, k, v)


# ===== [MSG] AE-style message pill =====
def say(st, words, bad=False):
    st["msg"] = (words, time.monotonic(), bad)


def draw_msg(F, st):
    if not st["msg"]:
        return
    words, t0, bad = st["msg"]
    age = time.monotonic() - t0
    if age > MSG_TIME + MSG_FADE:
        st["msg"] = None
        return
    a = min(1.0, age / MSG_FADE, (MSG_TIME + MSG_FADE - age) / MSG_FADE)
    size = int(11 * F.u)
    tw = shapes.text_width(words, size, "500") / F.u
    y = CARD_H - 30
    rr(F, W / 2 - tw / 2 - 10, y, tw + 20, 20, 10, (*MSG_BG[:3], MSG_BG[3] * a))
    shapes.flush()
    ink = RED if bad else MSG_INK
    shapes.text(words, F.x(W / 2), F.y(y + 14), size, (*ink[:3], a), key="500")


# ===== [DRAW] =====
def draw(region, st):
    step(st)
    ctx = bpy.context
    ob = ctx.active_object
    on = bouncy.status(ob)
    s = bouncy.shown(ctx)
    F = Fit(region)
    u = F.u
    shapes.capsule(-F.rh, F.rh / 2, F.rw + F.rh, F.rh / 2, F.rh, CARD_BG)
    cx, cy, r = F.close()
    shapes.circle(cx, cy, r, RED if st["hover"] == "close" else hexc('#242422'))
    d = r * .32
    shapes.line([(cx - d, cy - d), (cx + d, cy + d)], 2 * u, ON_CARD)
    shapes.line([(cx - d, cy + d), (cx + d, cy - d)], 2 * u, ON_CARD)
    shapes.flush()
    off = rise(st, 0)
    if off is not None:
        F.sy = off
        texicons.image("panel", quad(F, rects()["panel"]["rect"]))
        draw_switch(F, st)
        draw_keys(F, st, on)
    off = rise(st, 1)
    if off is not None:
        F.sy = off
        draw_sliders(F, st, s)
    F.sy = 0.0
    draw_msg(F, st)
    shapes.flush()
    shapes.text("Bouncy", F.x(4), F.y(-TOP + 46), int(30 * u), ON_CARD, align="left")
    sub = (*ON_CARD[:3], .6)
    shapes.text(bouncy.MODES[st["mode"]].upper(), F.x(5), F.y(-TOP + 64), int(11 * u), sub, key="500", align="left")
    h = st["hover"]
    if h and h.startswith("k:"):
        words = NAMES[h[2:]] + "  ·  " + h[2:].upper()
    elif ob is not None:
        words = ob.name + ("  ·  " + " ".join(sorted(c.upper() for c in on)) if on else "")
    else:
        words = "No object"
    size = int(12 * u)
    shapes.text(words, F.x(W - 4) - shapes.text_width(words, size, "500"), F.y(-TOP + 64), size, sub, key="500", align="left")
    shapes.flush()


# ===== [MOUSE] =====
def hit(region, st, px, py):
    F = Fit(region)
    cx, cy, r = F.close()
    if math.hypot(px - cx, py - cy) <= r * 1.3:
        return "close"
    dx, dy = F.back(px, py)
    ux, uy = dx / P, dy / P                          # Panel units
    x, y, w, h = SW
    if x <= ux <= x + w and y <= uy <= y + h:
        tx, ty, tw_, th = thumb_rect(st)
        return "thumb" if ty <= uy <= ty + th else "track"
    for i, k in enumerate(KEYS):
        x, y, w, h = key_rect(i)
        if x <= ux <= x + w and y <= uy <= y + h:
            return "k:" + k
    for i, (k, _, _) in enumerate(SLIDERS):
        x, y, w, h = slider_rect(i)
        if x <= dx <= x + w and y - 3 <= dy <= y + h + 3:
            return "s:" + k
    if 0 <= dx <= 96 and FL_Y <= dy <= FL_Y + FL_H:
        return "floor"
    return None


def hover(region, st, px, py):
    h = hit(region, st, px, py)
    changed = h != st["hover"]
    st["hover"] = h
    return changed


def press(context, region, st, px, py, dbl=False):
    """Returns 'close', 'drag' or None."""
    h = hit(region, st, px, py)
    st["hover"] = h
    F = Fit(region)
    dx, dy = F.back(px, py)
    if h == "close":
        return "close"
    if h == "thumb":
        st["drag"] = {"kind": "thumb", "y": dy / P, "p": st["pos"], "m": 0.0, "lock": False, "region": region}
        return "drag"
    if h == "track":
        snap(st, 0 if dy / P < SW[1] + SW[3] / 2 else 1)
        return None
    if h and h.startswith("k:"):
        k = h[2:]
        tween(st, "k" + k, 1.0, DOWN, EASE_DOWN)
        st["drag"] = {"kind": "key", "key": k, "over": True}
        return "drag"
    if h and h.startswith("s:"):
        k = h[2:]
        if dbl:
            bouncy.set_value(context, k, bouncy.DEFAULT[k])
            bouncy.save_settings()
            return None
        st["drag"] = {"kind": "slider", "k": k}
        set_from_x(context, st, k, dx)
        return "drag"
    if h == "floor":
        bouncy.set_value(context, "fl", 0 if bouncy.shown(context).get("fl") else 1)
        bouncy.save_settings()
        try:
            bpy.ops.ed.undo_push(message="Tooly Bouncy Floor")
        except Exception:
            pass
    return None


def rpress(context, region, st, px, py):
    return None


def drag(region, st, px, py):
    d = st["drag"]
    if not d:
        return
    F = Fit(region)
    dx, dy = F.back(px, py)
    if d["kind"] == "thumb":
        if d["lock"]:
            return
        np_ = max(0.0, min(1.0, d["p"] + (dy / P - d["y"]) / CELL))
        d["m"] = max(d["m"], abs(np_ - d["p"]))
        st["pos"] = np_
        if st["mode"] == 0 and np_ > .4:
            d["lock"] = True
            snap(st, 1)
        elif st["mode"] == 1 and np_ < .6:
            d["lock"] = True
            snap(st, 0)
    elif d["kind"] == "key":
        d["over"] = hit(region, st, px, py) == "k:" + d["key"]
    elif d["kind"] == "slider":
        set_from_x(bpy.context, st, d["k"], dx)


def release(st):
    d = st["drag"]
    st["drag"] = None
    if not d:
        return
    if d["kind"] == "thumb" and not d["lock"]:
        snap(st, st["mode"] if d["m"] > .06 else 1 - st["mode"])
    elif d["kind"] == "key":
        tween(st, "k" + d["key"], 0.0, UP, EASE_UP)
        if d["over"]:
            fire(bpy.context, st, d["key"])
    elif d["kind"] == "slider":
        bouncy.save_settings()
        try:
            bpy.ops.ed.undo_push(message="Tooly Bouncy Settings")
        except Exception:
            pass
