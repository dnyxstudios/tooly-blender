# Bouncy for Blender: overshoot / bounce after keys, like the AE Bouncy panel
# Map: [SET] [MATH] [MARK] [BAKE] [APPLY] [SETTINGS] [REFRESH]
# AE uses expressions. Blender has none, so the wobble is baked into the object's Delta channel
# (Delta Location / Rotation / Scale, Object Properties > Transform > Delta Transform). Your own keys
# are never touched. The baked keys sit in their own action, on an NLA track named "Tooly Bouncy",
# so the Timeline and Dope Sheet only show your keys. They are rebuilt by themselves when your
# keys or the settings change. Same key + same mode again removes it.
# Maths: host.jsx bouncyVelExpr (Overshoot+) and bouncyExpr mode 1 (Bounce Back).
import bisect
import json
import math
import os
import bpy
from bpy.app.handlers import persistent
from bpy_extras import anim_utils
from . import easing

# ===== [SET] =====
MARK = "_tooly_bouncy"           # On the object (hidden from the UI: starts with _)
GROUP = "Tooly Bouncy"           # NLA track + action of the baked channels
CH = {                           # key: (your channel, delta channel, how it adds, name)
    'p': ("location", "delta_location", 'add', "Position"),
    'r': ("rotation_euler", "delta_rotation_euler", 'add', "Rotation"),
    's': ("scale", "delta_scale", 'mul', "Scale"),
}
MODES = ("Overshoot+", "Bounce Back")
DEFAULT = {"a": 90.0, "f": 2.0, "d": 4.0, "fl": 0}   # Amplitude, Frequency, Decay, Floor (AE defaults)
LIMITS = {"a": (0.0, 300.0), "f": (0.1, 10.0), "d": (0.0, 20.0)}
TAIL = 4.0                       # Seconds of wobble after the last key, at most
FILE = os.path.expanduser("~/Library/Application Support/Tooly/blender-bouncy.json")


# ===== [MATH] Offset at frame f, for one F-curve =====
def velocity(fc, x, fps):
    """Units per second just before x (AE: velocityAtTime(key - frameDuration / 10))."""
    t = x - .1
    return (fc.evaluate(t + .005) - fc.evaluate(t - .005)) / .01 * fps


def offsets(fc, mode, s, fps, f0, f1):
    """Offset for every whole frame f0..f1."""
    xs = [k.co.x for k in fc.keyframe_points]
    ys = [k.co.y for k in fc.keyframe_points]
    vel = [velocity(fc, x, fps) for x in xs]
    A, F, D, FL = s["a"], s["f"], s["d"], bool(s["fl"])
    out = []
    for f in range(f0, f1 + 1):
        n = bisect.bisect_right(xs, f + 1e-6) - 1       # Last key at or before f
        off = 0.0
        if n >= 0:
            t = (f - xs[n]) / fps
            if mode == 0:                                # Overshoot+: swings past, settles
                sn = math.sin(F * t * 2 * math.pi)
                if FL:
                    sn = -abs(sn)
                off = vel[n] * (A / 1000) * sn / math.exp(D * t)
            elif n >= 1:                                 # Bounce Back: hops back toward where it came from
                delta = ys[n] - ys[n - 1]
                T = 1 / (2 * max(F, .1))
                r = min(.95, math.exp(-D * T / 2))
                H = .3 * (A / 100)
                tt, Tn, Hn, i = t, T, H, 0
                while tt > Tn and i < 15:
                    tt -= Tn
                    Tn *= r
                    Hn *= r * r
                    i += 1
                off = 0.0 if tt > Tn else -delta * Hn * 4 * (tt / Tn) * (1 - tt / Tn)
        out.append(off)
    return out


# ===== [MARK] What is on, stored on the object =====
def mark(ob):
    try:
        return json.loads(ob.get(MARK, "")) if MARK in ob else {}
    except Exception:
        return {}


def set_mark(ob, m):
    if m.get("ch"):
        ob[MARK] = json.dumps(m)
    elif MARK in ob:
        del ob[MARK]


def bag_of(ob):
    ad = ob.animation_data
    if not ad or not ad.action or not ad.action_slot:
        return None
    return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)


def sources(ob, path):
    return [fc for fc in easing.id_fcurves(ob) if fc.data_path == path and len(fc.keyframe_points) >= 2]


def track_of(ob):
    ad = ob.animation_data
    return ad.nla_tracks.get(GROUP) if ad else None


def our_bag(ob, make=False):
    """Channelbag of the baked keys (own action on the NLA track)."""
    tr = track_of(ob)
    if tr and tr.strips and tr.strips[0].action and tr.strips[0].action_slot:
        st = tr.strips[0]
        return anim_utils.action_get_channelbag_for_slot(st.action, st.action_slot)
    if not make:
        return None
    act = bpy.data.actions.new(GROUP + " " + ob.name)
    slot = act.slots.new('OBJECT', ob.name)
    bag = anim_utils.action_ensure_channelbag_for_slot(act, slot)
    _strip(ob, act, slot)
    return bag


def _strip(ob, act, slot):
    """(Re)make the strip so it covers the action's keys."""
    ad = ob.animation_data
    tr = track_of(ob)
    if tr is None:
        tr = ad.nla_tracks.new(prev=ad.nla_tracks[0] if len(ad.nla_tracks) else None)
        tr.name = GROUP
        tr.lock = True
    for s in list(tr.strips):
        tr.strips.remove(s)
    st = tr.strips.new(GROUP, int(math.floor(act.frame_range[0])), act)
    st.action_slot = slot
    st.extrapolation = 'HOLD'
    st.blend_type = 'REPLACE'
    return st


def ours(ob, dpath):
    bag = our_bag(ob)
    return [fc for fc in bag.fcurves if fc.data_path == dpath] if bag else []


def theirs(ob, dpath):
    return [fc for fc in easing.id_fcurves(ob) if fc.data_path == dpath]


def signature(ob, m, fps):
    parts = [fps, json.dumps(m.get("set"), sort_keys=True), json.dumps(m.get("ch"), sort_keys=True), ob.rotation_mode]
    for ch in sorted(m.get("ch", {})):
        for fc in sources(ob, CH[ch][0]):
            parts.append((fc.array_index, tuple(round(v, 6) for k in fc.keyframe_points
                                                for v in (k.co.x, k.co.y, k.handle_left.x, k.handle_left.y, k.handle_right.x, k.handle_right.y)),
                          tuple(k.interpolation for k in fc.keyframe_points)))
    return str(hash(str(parts)))


# ===== [BAKE] One channel of one object =====
def fps_of(scene):
    return scene.render.fps / scene.render.fps_base


def bake(ob, ch, m, fps):
    """Writes the delta channel. Returns how many axes wobble."""
    path, dpath, how, _ = CH[ch]
    mode = m["ch"][ch]
    base = m["base"][ch]
    bag = our_bag(ob, make=True)
    have = {fc.array_index: fc for fc in ours(ob, dpath)}
    used = set()
    for fc in sources(ob, path):
        i = fc.array_index
        if i > 2:
            continue
        xs = [k.co.x for k in fc.keyframe_points]
        f0, f1 = math.floor(xs[0]), math.ceil(xs[-1] + TAIL * fps)
        offs = offsets(fc, mode, m["set"], fps, f0, f1)
        if max(abs(o) for o in offs) < 1e-7:
            continue
        co = []
        for j, off in enumerate(offs):
            f = f0 + j
            if how == 'add':
                v = base[i] + off
            else:
                s = fc.evaluate(f)
                v = base[i] * ((s + off) / s if abs(s) > 1e-6 else 1.0)
            co += (f, v)
        dfc = have.get(i)
        if dfc is None:
            dfc = bag.fcurves.new(dpath, index=i)
        dfc.keyframe_points.clear()
        dfc.keyframe_points.add(len(offs))
        dfc.keyframe_points.foreach_set("co", co)
        for k in dfc.keyframe_points:
            k.interpolation = 'LINEAR'
        dfc.update()
        used.add(i)
    for i, dfc in have.items():                          # Axis stopped moving: drop its curve
        if i not in used:
            bag.fcurves.remove(dfc)
    for i in range(3):
        if i not in used:
            getattr(ob, dpath)[i] = base[i]
    tidy(ob)
    return len(used)


def tidy(ob):
    """Strip covers the keys again. No keys left: track + action go."""
    tr = track_of(ob)
    if tr is None:
        return
    st = tr.strips[0] if tr.strips else None
    act = st.action if st else None
    bag = our_bag(ob)
    if bag is None or not len(bag.fcurves):
        ob.animation_data.nla_tracks.remove(tr)
        if act is not None and act.users == 0:
            bpy.data.actions.remove(act)
        return
    _strip(ob, act, st.action_slot)


def unbake(ob, ch, m):
    _, dpath, _, _ = CH[ch]
    bag = our_bag(ob)
    for fc in ours(ob, dpath):
        bag.fcurves.remove(fc)
    tidy(ob)
    for i, v in enumerate(m["base"].get(ch, [])):
        getattr(ob, dpath)[i] = v


def rebake(ob, scene):
    m = mark(ob)
    if not m.get("ch"):
        return
    fps = fps_of(scene)
    for ch in list(m["ch"]):
        bake(ob, ch, m, fps)
    m["sig"] = signature(ob, m, fps)
    set_mark(ob, m)


# ===== [APPLY] A key press on the card. key: p s r a. mode: 0 Overshoot+, 1 Bounce Back =====
def targets(context):
    obs = list(context.selected_objects or [])
    if not obs and context.active_object:
        obs = [context.active_object]
    return obs


def apply(context, key, mode):
    """Returns 'OK:...' or 'ERR:...' (AE Bouncy's words)."""
    obs = targets(context)
    if not obs:
        return "ERR:Select an object first"
    scene = context.scene
    fps = fps_of(scene)
    added = removed = 0
    why = None
    for ob in obs:
        m = mark(ob)
        m.setdefault("ch", {})
        m.setdefault("base", {})
        m.setdefault("set", dict(settings()))
        chans = [key] if key != 'a' else [c for c in ('p', 's', 'r') if sources(ob, CH[c][0]) or c in m["ch"]]
        for ch in chans:
            path, dpath, _, name = CH[ch]
            if m["ch"].get(ch) == mode:                  # Same key, same mode: off
                unbake(ob, ch, m)
                del m["ch"][ch]
                removed += 1
                continue
            if not sources(ob, path):
                why = why or "ERR:Needs 2+ keyframes on the property"
                continue
            if ch == 'r' and ob.rotation_mode in ('QUATERNION', 'AXIS_ANGLE'):
                why = "ERR:Rotation must be Euler"
                continue
            if theirs(ob, dpath):
                why = "ERR:Delta %s is already animated" % name
                continue
            if ch not in m["ch"]:
                m["base"][ch] = list(getattr(ob, dpath))
            m["ch"][ch] = mode
            if bake(ob, ch, m, fps):
                added += 1
            else:
                why = why or "ERR:Keys too slow to wobble"
        m["sig"] = signature(ob, m, fps)
        set_mark(ob, m)
    if added == 0 and removed == 0:
        return why or "ERR:Needs 2+ keyframes on the property"
    if removed and not added:
        return "OK:Removed from %d" % removed
    return "OK:%s on %d" % (MODES[mode], added) + (" (removed %d)" % removed if removed else "")


def status(ob):
    """{key: mode} that is on for this object."""
    return mark(ob).get("ch", {}) if ob else {}


# ===== [SETTINGS] Amplitude, Frequency, Decay, Floor =====
_set = None


def settings():
    global _set
    if _set is None:
        _set = dict(DEFAULT)
        try:
            with open(FILE, encoding="utf-8") as f:
                d = json.load(f)
            for k in DEFAULT:
                if isinstance(d.get(k), (int, float)):
                    _set[k] = d[k]
        except Exception:
            pass
    return _set


def save_settings():
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        tmp = FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(settings(), f)
        os.replace(tmp, FILE)
    except Exception as e:
        print("Tooly Bouncy:", repr(e))


def shown(context):
    """Settings the card shows: the active object's, else the ones the next press uses."""
    ob = context.active_object
    m = mark(ob) if ob else {}
    return m.get("set") or settings()


def set_value(context, k, v):
    """Change a setting: for the next press and for every selected object that has Bouncy."""
    if k in LIMITS:
        lo, hi = LIMITS[k]
        v = max(lo, min(hi, v))
    s = settings()
    s[k] = v
    for ob in targets(context):
        m = mark(ob)
        if m.get("ch"):
            m.setdefault("set", dict(s))
            m["set"][k] = v
            set_mark(ob, m)
            _due.add(ob.name)                            # Rebuilt a moment later
    if _due and not bpy.app.timers.is_registered(_later):
        bpy.app.timers.register(_later, first_interval=.12)


# ===== [REFRESH] Keys or settings changed: rebuild (a moment later, after the change) =====
_busy = False
_due = set()


def _later():
    global _busy
    _busy = True
    try:
        scene = bpy.context.scene
        fps = fps_of(scene)
        for name in list(_due):
            ob = scene.objects.get(name)
            if ob is not None:
                m = mark(ob)
                if m.get("ch") and signature(ob, m, fps) != m.get("sig"):
                    rebake(ob, scene)
    except Exception as e:
        print("Tooly Bouncy refresh:", repr(e))
    finally:
        _due.clear()
        _busy = False
    return None


@persistent
def on_update(scene, depsgraph):
    if _busy:
        return
    fps = fps_of(scene)
    for ob in scene.objects:
        if MARK in ob:
            m = mark(ob)
            if m.get("ch") and signature(ob, m, fps) != m.get("sig"):
                _due.add(ob.name)
    if _due and not bpy.app.timers.is_registered(_later):
        bpy.app.timers.register(_later, first_interval=.12)


def register():
    if on_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(on_update)


def unregister():
    if on_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(on_update)
    if bpy.app.timers.is_registered(_later):
        bpy.app.timers.unregister(_later)
