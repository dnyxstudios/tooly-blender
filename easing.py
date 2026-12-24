# Puts a cubic-bezier (x1, y1, x2, y2) on keys, the same way Tooly does in After Effects
# Map: [PAIR] [FCURVES] [GRAPH] [OBJECTS] [APPLY]
# Keys never move. Only the two handles inside each pair of keys change (FREE handles).
from bpy_extras import anim_utils

FRAME_EPS = 0.01   # Keys this close in time count as the same frame


# ===== [PAIR] One segment a -> b =====
def ease_pair(a, b, c):
    df = b.co.x - a.co.x
    dv = b.co.y - a.co.y
    if df <= 0:
        return False
    # The outer handles (a's left, b's right) must stay put. An auto / aligned handle moves by itself
    # when its other side turns free, so both sides go FREE and the outer one is put back.
    a_left = tuple(a.handle_left)
    b_right = tuple(b.handle_right)
    a.interpolation = 'BEZIER'
    a.handle_left_type = a.handle_right_type = 'FREE'
    b.handle_left_type = b.handle_right_type = 'FREE'
    a.handle_left = a_left
    b.handle_right = b_right
    a.handle_right = (a.co.x + c[0] * df, a.co.y + c[1] * dv)
    b.handle_left = (a.co.x + c[2] * df, a.co.y + c[3] * dv)
    return True


def ease_fcurve(fc, c, picked):
    """Ease every pair of neighbouring keys that are both picked. picked(key) -> bool."""
    if fc.lock or (fc.group and fc.group.lock):
        return 0
    keys = fc.keyframe_points
    n = 0
    for i in range(len(keys) - 1):
        if picked(keys[i]) and picked(keys[i + 1]) and ease_pair(keys[i], keys[i + 1], c):
            n += 1
    if n:
        fc.update()
    return n


# ===== [FCURVES] All F-curves of an object (Blender 5 layered actions) =====
def id_fcurves(idb):
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action or not ad.action_slot:
        return []
    bag = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return list(bag.fcurves) if bag else []


def object_fcurves(ob):
    """Object (bones included), its data (camera lens, light power...) and shape keys."""
    out = id_fcurves(ob)
    data = ob.data
    if data is not None:
        out += id_fcurves(data)
        sk = getattr(data, "shape_keys", None)
        if sk:
            out += id_fcurves(sk)
    return out


# ===== [GRAPH] Graph Editor: the selected keys on the curves you can see =====
def apply_graph(context, c):
    fcs = getattr(context, "editable_fcurves", None)
    if fcs is None:
        return None   # Not a Graph Editor context
    n = 0
    for fc in fcs:
        n += ease_fcurve(fc, c, lambda k: k.select_control_point)
    return n


# ===== [OBJECTS] Dope Sheet / 3D Viewport: every curve of the selected objects, =====
# between the frames that have a selected key
def apply_objects(context, c):
    obs = list(context.selected_objects or [])
    if context.active_object and context.active_object not in obs and not obs:
        obs = [context.active_object]
    fcs = []
    for ob in obs:
        fcs += object_fcurves(ob)
    n = 0                                   # First: curves with 2+ selected keys, just those (Layers card, Dope Sheet channels)
    for fc in fcs:
        n += ease_fcurve(fc, c, lambda k: k.select_control_point)
    if n:
        return n
    frames = set()
    for fc in fcs:
        for k in fc.keyframe_points:
            if k.select_control_point:
                frames.add(round(k.co.x / FRAME_EPS))
    if len(frames) < 2:
        return 0
    n = 0
    for fc in fcs:
        n += ease_fcurve(fc, c, lambda k: round(k.co.x / FRAME_EPS) in frames)
    return n


# ===== [APPLY] Returns how many segments were eased (0 = nothing to do) =====
def apply(context, c):
    if context.area and context.area.type == 'GRAPH_EDITOR':
        n = apply_graph(context, c)
        if n is not None:
            return n
    return apply_objects(context, c)
