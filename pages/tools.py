# Quick Tools page
# Map: [LIST] [HELPERS] [NUL] [CAM] [LGT] [PAR] [POS] [ANC] [CTR] [HID] [RUN]
# Each tool takes the context and answers 'OK:what happened' or 'ERR:why not' (max ~22 letters,
# it is shown in the red hub).
import math
import bpy
from mathutils import Euler, Matrix, Vector
from .. import easing

# ===== [LIST] Ball label, hub words, tool key. Order = clockwise from the top =====
TOOLS = [
    ['NUL', 'Add null', 'nul'],
    ['CAM', 'Add camera', 'cam'],
    ['LGT', 'Add light', 'lgt'],
    ['PAR', 'Parent', 'par'],
    ['POS', 'Position parent', 'pos'],
    ['ANC', 'Centre anchor', 'anc'],
    ['CTR', 'Centre in world', 'ctr'],
    ['HID', 'Hide from here', 'hid'],
]


# ===== [HELPERS] =====
def selected(context):
    obs = list(context.selected_objects or [])
    act = context.active_object
    if not obs and act is not None:
        obs = [act]
    return obs


def parent_space(ob):
    """Matrix that turns the object's own values (location / rotation / scale) into world space."""
    if ob.parent is None:
        return Matrix.Identity(4)
    if ob.parent_type == 'OBJECT':
        return ob.parent.matrix_world @ ob.matrix_parent_inverse
    return ob.matrix_world @ ob.matrix_basis.inverted()   # Bone / vertex parent


def size_of(ob):
    d = max(ob.dimensions) if ob.type != 'EMPTY' else ob.empty_display_size * 2 * max(abs(v) for v in ob.scale)
    return d if d > 1e-6 else 1.0


def main_object(context, obs):
    """The one names come from: the active object if it is selected, else the first."""
    act = context.active_object
    return act if act in obs else obs[0]


def bounds(obs):
    """World centre and radius of everything in obs (bounding boxes)."""
    pts = []
    for ob in obs:
        mw = ob.matrix_world
        pts += [mw @ Vector(c) for c in ob.bound_box] or [mw.translation.copy()]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (lo + hi) / 2
    r = max((p - c).length for p in pts)
    return c, (r if r > 1e-6 else .5), pts


def view_rotation(context):
    """Which way the 3D Viewport looks (the one under the wheel, else any). None: no viewport."""
    sp = context.space_data
    if sp is not None and sp.type == 'VIEW_3D' and sp.region_3d is not None:
        return sp.region_3d.view_rotation.copy()
    win = context.window
    for a in (win.screen.areas if win else []):
        if a.type == 'VIEW_3D' and a.spaces.active.region_3d is not None:
            return a.spaces.active.region_3d.view_rotation.copy()
    return None


def home_collection(context, ob):
    return ob.users_collection[0] if ob.users_collection else context.scene.collection


def add_aim(context, name, at, r, coll):
    """The aim empty for an object. One per object: the camera and the light share it."""
    aim = context.scene.objects.get(name)
    if aim is not None and aim.type == 'EMPTY':
        return aim
    aim = bpy.data.objects.new(name, None)
    aim.empty_display_type = 'SPHERE'
    aim.empty_display_size = r * .15
    aim.location = at
    coll.objects.link(aim)
    return aim


def track(ob, aim):
    """Track To: -Z looks at the aim, Y up (cameras and lights both point down -Z)."""
    con = ob.constraints.new('TRACK_TO')
    con.name = "Tooly Aim"
    con.target = aim
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    return con


def select_only(context, ob):
    for o in context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    context.view_layer.objects.active = ob


# ===== [NUL] Add Null: empty at the object, object parented to it, "<object>_NULL" =====
# The object's own location / rotation / scale values (and its keys) stay exactly as they are:
# only the parent link changes. The null is clean: no rotation, scale 1. If the object had a
# parent, the null takes that place in the chain.
def add_null(context):
    obs = selected(context)
    if not obs:
        return 'ERR:Select an object'
    context.view_layer.update()
    made = []
    for ob in obs:
        space = parent_space(ob)                                # Where the object's values live now
        at = Matrix.Translation(ob.matrix_world.translation)    # Null: object's spot, world-straight
        nul = bpy.data.objects.new(ob.name + "_NULL", None)
        nul.empty_display_type = 'PLAIN_AXES'
        nul.empty_display_size = size_of(ob) * .6
        (ob.users_collection[0] if ob.users_collection else context.scene.collection).objects.link(nul)

        if ob.parent is not None:   # Null goes where the object was in the chain
            nul.parent = ob.parent
            nul.parent_type = ob.parent_type
            if ob.parent_type == 'BONE':
                nul.parent_bone = ob.parent_bone
            nul.matrix_parent_inverse = ob.matrix_parent_inverse.copy()
            nul.matrix_basis = space.inverted() @ at
        else:
            nul.matrix_basis = at

        ob.parent = nul
        ob.parent_type = 'OBJECT'
        ob.matrix_parent_inverse = at.inverted() @ space   # Object does not move
        made.append((ob, nul))

    for o in context.selected_objects:
        o.select_set(False)
    for ob, nul in made:   # Like AE: the new null is what you have selected
        nul.select_set(True)
    act = context.view_layer.objects.active
    for ob, nul in made:
        if ob == act or act is None:
            context.view_layer.objects.active = nul
            break
    else:
        context.view_layer.objects.active = made[-1][1]
    return 'OK:%d null%s' % (len(made), '' if len(made) == 1 else 's')


# ===== [CAM] Add Camera: "CAM_<object>" looking at "AIM_<object>" (Track To) =====
# The camera sits along the viewport's current angle, just far enough back to fit the selection.
# Lens 35 mm, like the AE "35mm" preset. It becomes the scene camera only if there is none.
CAM_LENS = 35.0
CAM_ROOM = 1.15                        # A little air around the object
CAM_ANGLE = (math.radians(65), 0, math.radians(35))   # No viewport: front, a bit right and above


def add_camera(context):
    obs = selected(context)
    if not obs:
        return 'ERR:Select an object'
    context.view_layer.update()
    main = main_object(context, obs)
    centre, r, pts = bounds(obs)
    coll = home_collection(context, main)
    scene = context.scene

    data = bpy.data.cameras.new("CAM_" + main.name)
    data.lens = CAM_LENS
    cam = bpy.data.objects.new("CAM_" + main.name, data)
    coll.objects.link(cam)

    # Start far enough for a ball around the selection, then move in until its corners fill the frame
    rx, ry = scene.render.resolution_x * scene.render.pixel_aspect_x, scene.render.resolution_y * scene.render.pixel_aspect_y
    wide = data.sensor_width / 2 / data.lens                 # tan of half the wide angle
    tx, ty = (wide, wide * ry / rx) if rx >= ry else (wide * rx / ry, wide)
    dist = r / math.sin(math.atan(min(tx, ty))) * CAM_ROOM
    rot = view_rotation(context) or Euler(CAM_ANGLE, 'XYZ').to_quaternion()
    inv = rot.inverted()
    for _ in range(6):
        eye = centre + rot @ Vector((0, 0, dist))
        fill = 0.0                                           # 1 = touches the frame edge
        for p in pts:
            q = inv @ (p - eye)
            if q.z < -1e-6:
                fill = max(fill, abs(q.x) / (-q.z * tx), abs(q.y) / (-q.z * ty))
        if fill < 1e-4:                                      # A single point: keep the ball distance
            break
        dist = max(dist * fill * CAM_ROOM, r * 1.05)         # Never inside the selection
    cam.rotation_euler = rot.to_euler('XYZ')
    cam.location = centre + rot @ Vector((0, 0, dist))   # A camera looks down its -Z
    data.clip_end = max(data.clip_end, dist * 4)
    data.clip_start = min(data.clip_start, max(dist / 500, .001))

    aim = add_aim(context, "AIM_" + main.name, centre, r, coll)
    track(cam, aim)
    if scene.camera is None:
        scene.camera = cam
    select_only(context, cam)
    return 'OK:%s' % cam.name


# ===== [LGT] Add Light: area light "LGT_<object>_key" aimed at the selection (Track To) =====
# Up and to the left of how the viewport looks at it: a classic key. Uses "AIM_<object>" if the
# camera tool already made one (one aim per object), else makes it.
LGT_FROM = (-1.0, 1.0, 1.0)    # In view space: left, up, toward the viewer
LGT_DIST = 3.0                 # x the selection's radius
LGT_SIZE = 1.5                 # x the selection's radius: big = soft
LGT_POWER = 40.0               # Watts x distance squared (Dnyx's keys: ~10 W at 0.5 m)
LGT_COLOR = '#F7FCFF'          # Cool white, the tech-scene key


def srgb_to_linear(h):
    def lin(c):
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    h = h.lstrip('#')
    return tuple(lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


def add_light(context):
    obs = selected(context)
    if not obs:
        return 'ERR:Select an object'
    context.view_layer.update()
    main = main_object(context, obs)
    centre, r, _ = bounds(obs)
    coll = home_collection(context, main)
    rot = view_rotation(context) or Euler(CAM_ANGLE, 'XYZ').to_quaternion()
    dist = r * LGT_DIST

    data = bpy.data.lights.new("LGT_%s_key" % main.name, 'AREA')
    data.shape = 'SQUARE'
    data.size = r * LGT_SIZE
    data.energy = LGT_POWER * dist * dist
    data.color = srgb_to_linear(LGT_COLOR)
    lgt = bpy.data.objects.new("LGT_%s_key" % main.name, data)
    coll.objects.link(lgt)
    lgt.location = centre + rot @ (Vector(LGT_FROM).normalized() * dist)

    aim = add_aim(context, "AIM_" + main.name, centre, r, coll)
    track(lgt, aim)
    select_only(context, lgt)
    return 'OK:%s' % lgt.name


# ===== [PAR] Parent: everything selected -> child of the active (last clicked) object =====
# Nothing moves, and the children keep their own values and keys (only the parent link changes).
def parent(context):
    act = context.active_object
    obs = list(context.selected_objects or [])
    if act is None or act not in obs:
        return 'ERR:Click the parent last'
    kids = [o for o in obs if o != act]
    if not kids:
        return 'ERR:Select 2+ objects'
    up = set()   # The parent's own parents: none of them may become its child
    p = act
    while p is not None:
        up.add(p)
        p = p.parent
    if any(k in up for k in kids):
        return 'ERR:That makes a loop'
    context.view_layer.update()
    to_parent = act.matrix_world.inverted()
    for k in kids:
        space = parent_space(k)
        k.parent = act
        k.parent_type = 'OBJECT'
        k.matrix_parent_inverse = to_parent @ space
    return 'OK:%d to %s' % (len(kids), act.name)


# ===== [POS] Position-only parent: follow the active object's position, not its rotation or scale =====
# A Child Of constraint with only Location on, and its inverse set so nothing jumps.
# (Copy Location + Offset would need the object's own location changed, which breaks keys.)
POS_NAME = "Tooly Position Parent"


def position_parent(context):
    act = context.active_object
    obs = list(context.selected_objects or [])
    if act is None or act not in obs:
        return 'ERR:Click the parent last'
    kids = [o for o in obs if o != act]
    if not kids:
        return 'ERR:Select 2+ objects'
    up = set()
    p = act
    while p is not None:
        up.add(p)
        p = p.parent
    if any(k in up for k in kids):
        return 'ERR:That makes a loop'
    context.view_layer.update()
    back = Matrix.Translation(-act.matrix_world.translation)   # Undo the parent's spot right now
    for k in kids:
        con = k.constraints.get(POS_NAME)
        keep = Matrix.Identity(4)
        if con is None or con.type != 'CHILD_OF':
            con = k.constraints.new('CHILD_OF')
            con.name = POS_NAME
        elif con.target is not None and not con.mute:
            # Already following something: carry over the offset it has right now, so nothing jumps
            keep = Matrix.Translation(con.target.matrix_world.translation) @ con.inverse_matrix
        con.target = act
        con.mute = False
        con.use_location_x = con.use_location_y = con.use_location_z = True
        con.use_rotation_x = con.use_rotation_y = con.use_rotation_z = False
        con.use_scale_x = con.use_scale_y = con.use_scale_z = False
        con.inverse_matrix = back @ keep
    return 'OK:%d to %s' % (len(kids), act.name)


# ===== [ANC] Centre Anchor: origin to the middle of the object's bounding box =====
# The object does not move on screen. Unlike Blender's own Origin to Geometry:
# - location keys all shift by the same amount (Blender only fixes the current frame)
# - children stay where they are
def local_centre(ob):
    """Middle of the object's own geometry, in its local space. None: nothing to centre on."""
    d = ob.data
    if ob.type == 'MESH':
        if not d.vertices:
            return None
        co = [0.0] * (len(d.vertices) * 3)
        d.vertices.foreach_get("co", co)
        xs, ys, zs = co[0::3], co[1::3], co[2::3]
        return Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2))
    if ob.type in {'CURVE', 'SURFACE', 'FONT'}:
        bb = [Vector(c) for c in ob.bound_box]
        lo = Vector((min(p.x for p in bb), min(p.y for p in bb), min(p.z for p in bb)))
        hi = Vector((max(p.x for p in bb), max(p.y for p in bb), max(p.z for p in bb)))
        c = (lo + hi) / 2
        if ob.type == 'FONT':
            c.z = 0.0   # Text can only shift flat
        return c
    return None


def shift_location(ob, delta):
    """Move the object by delta in its parent's space: its keys if it has them, else the value."""
    keyed = [False, False, False]
    for fc in easing.id_fcurves(ob):
        if fc.data_path == "location" and 0 <= fc.array_index < 3:
            i = fc.array_index
            keyed[i] = True
            for k in fc.keyframe_points:
                k.co.y += delta[i]
                k.handle_left.y += delta[i]
                k.handle_right.y += delta[i]
            fc.update()
    loc = ob.location.copy()
    loc += delta   # Current value too (keyed channels re-read their curve on the next frame change)
    ob.location = loc


def centre_anchor(context):
    if context.mode != 'OBJECT':
        return 'ERR:Object mode only'
    obs = selected(context)
    if not obs:
        return 'ERR:Select an object'
    context.view_layer.update()
    done_data, n = {}, 0
    for ob in obs:
        if ob.data is None or ob.data in done_data:
            continue
        d = local_centre(ob)
        if d is None:
            continue
        done_data[ob.data] = d
        if d.length < 1e-9:
            n += 1
            continue
        if ob.type == 'FONT':
            ob.data.offset_x -= d.x
            ob.data.offset_y -= d.y
        elif ob.type == 'MESH':
            ob.data.transform(Matrix.Translation(-d), shape_keys=True)
            ob.data.update()
        else:
            ob.data.transform(Matrix.Translation(-d))
        # Everything that uses this geometry steps the other way, so nothing moves on screen
        for user in [o for o in bpy.data.objects if o.data == ob.data]:
            shift_location(user, user.matrix_basis.to_3x3() @ d)
            for child in user.children:
                if child.parent_type == 'OBJECT':
                    child.matrix_parent_inverse = Matrix.Translation(-d) @ child.matrix_parent_inverse
        n += 1
    if n == 0:
        return 'ERR:No mesh, text or curve'
    return 'OK:%d centred' % n


# ===== [CTR] Centre in World: move to 0, 0, 0 =====
# With location keys: every key shifts by the same amount, so the object is at 0, 0, 0 on the
# current frame and its move keeps its shape. Works inside parent chains and with constraints.
def depth(ob):
    n = 0
    while ob.parent is not None:
        n += 1
        ob = ob.parent
    return n


def centre_in_world(context):
    obs = selected(context)
    if not obs:
        return 'ERR:Select an object'
    for ob in sorted(obs, key=depth):   # Parents first: a child is measured after its parent moved
        context.view_layer.update()
        off = -ob.matrix_world.translation                       # World step to the middle
        if off.length < 1e-9:
            continue
        shift_location(ob, parent_space(ob).to_3x3().inverted_safe() @ off)   # Same step, in its parent's space
    context.view_layer.update()
    return 'OK:%d centred' % len(obs)


# ===== [HID] Hide From Here: hidden before this frame, visible from it. Again: the other way =====
# CONSTANT keys at the frame before and at this frame, on:
#   hide_render   off in renders
#   delta_scale   0 = gone in the viewport. Not hide_viewport: that deselects the object on hidden
#                 frames and the Timeline then drops its keys, so they can't be moved.
# delta_scale is its own channel, so the object's normal scale and scale keys are never touched.
HID_PATHS = ("hide_render", "delta_scale")


def hide_fcurves(ob, path):
    return [fc for fc in easing.id_fcurves(ob) if fc.data_path == path]


def hide_fcurve(ob, path):
    fcs = hide_fcurves(ob, path)
    return fcs[0] if fcs else None


def key_at(fc, frame):
    for k in fc.keyframe_points:
        if abs(k.co.x - frame) < .01:
            return k
    return None


def shown_size(ob):
    """delta_scale while visible: normally 1, 1, 1."""
    out = []
    for i in range(3):
        v = ob.delta_scale[i]
        for fc in hide_fcurves(ob, "delta_scale"):
            if fc.array_index == i:
                for k in fc.keyframe_points:
                    if abs(k.co.y) > abs(v):
                        v = k.co.y
        out.append(v if abs(v) > 1e-9 else 1.0)
    return out


def drop_old_viewport_keys(ob):
    """v0.9.0 keyed hide_viewport. Same frames as hide_render = ours: remove."""
    old, ren = hide_fcurve(ob, "hide_viewport"), hide_fcurve(ob, "hide_render")
    if old is None or ren is None:
        return
    if sorted(round(k.co.x, 2) for k in old.keyframe_points) != sorted(round(k.co.x, 2) for k in ren.keyframe_points):
        return
    ad = ob.animation_data
    bag = easing.anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    bag.fcurves.remove(old)
    ob.hide_viewport = False


def hide_from_here(context):
    obs = selected(context)
    if not obs:
        return 'ERR:Select an object'
    f = context.scene.frame_current
    shown = 0
    for ob in obs:
        drop_old_viewport_keys(ob)
        # Already "hidden before, visible from here" on this frame? Then flip it
        fc = hide_fcurve(ob, "hide_render")
        a, b = (key_at(fc, f - 1), key_at(fc, f)) if fc else (None, None)
        flip = a is not None and b is not None and a.co.y > .5 and b.co.y < .5
        before, here = (False, True) if flip else (True, False)   # Hidden?
        size = shown_size(ob)
        for frame, hidden in ((f - 1, before), (f, here)):
            ob.hide_render = hidden
            ob.delta_scale = (0, 0, 0) if hidden else size
            for path in HID_PATHS:
                ob.keyframe_insert(path, frame=frame)
        for path in HID_PATHS:
            for fc in hide_fcurves(ob, path):
                for frame in (f - 1, f):
                    k = key_at(fc, frame)
                    if k is not None:
                        k.interpolation = 'CONSTANT'
                fc.update()
        shown += 0 if flip else 1
    if shown == len(obs):
        return 'OK:Visible from %d' % f
    if shown == 0:
        return 'OK:Hidden from %d' % f
    return 'OK:%d shown, %d hidden' % (shown, len(obs) - shown)


# ===== [RUN] =====
RUN = {
    'nul': add_null,
    'cam': add_camera,
    'lgt': add_light,
    'par': parent,
    'pos': position_parent,
    'anc': centre_anchor,
    'ctr': centre_in_world,
    'hid': hide_from_here,
}


def run(context, key):
    fn = RUN.get(key)
    if fn is None:
        return 'ERR:Not built yet'
    return fn(context)
