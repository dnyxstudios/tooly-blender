# Stopwatches: AE keyframing in Blender
# Map: [PROPS] [KEYS] [AUTO] [OPS] [PANEL] [REGISTER]
# Like AE, a property is "stopwatch on" when it has keys. Change it at any frame (drag, type a
# number, rotate a bone) and a key is made there, for that property only. Others are left alone.
#   Alt+Shift+P / S / R   key Position / Scale / Rotation at the playhead (turns the stopwatch on)
#   3D View sidebar (N) > Tooly: stopwatches + AE key navigator  < diamond >  per property
# Stopwatch off = all keys of that property deleted (AE does the same). Ctrl+Z brings them back.
import time
import bpy
from bpy.app.handlers import persistent
from . import easing

# ===== [PROPS] What a stopwatch is for =====
PROPS = {'P': ("Position", "location"), 'S': ("Scale", "scale"), 'R': ("Rotation", None)}
CHECK = .15          # Wait this long after a change before keying (s)
EPS = 1e-5


def path_of(ob, k):
    if k == 'R':
        return {'QUATERNION': "rotation_quaternion", 'AXIS_ANGLE': "rotation_axis_angle"}.get(ob.rotation_mode, "rotation_euler")
    return PROPS[k][1]


# ===== [KEYS] =====
def curves(idb, path):
    return [fc for fc in easing.id_fcurves(idb) if fc.data_path == path]


def frames(idb, path):
    out = set()
    for fc in curves(idb, path):
        out.update(round(k.co.x, 3) for k in fc.keyframe_points)
    return sorted(out)


def on(idb, path):
    return bool(curves(idb, path))


def key(idb, path, f):
    idb.keyframe_insert(path, frame=f)


def unkey(idb, path, f):
    for fc in curves(idb, path):
        for k in reversed(list(fc.keyframe_points)):
            if abs(k.co.x - f) < .01:
                fc.keyframe_points.remove(k)
    drop_empty(idb, path)


def drop_empty(idb, path):
    bag = easing_bag(idb)
    for fc in curves(idb, path):
        if not len(fc.keyframe_points) and bag:
            bag.fcurves.remove(fc)


def easing_bag(idb):
    from bpy_extras import anim_utils
    ad = idb.animation_data
    if not ad or not ad.action or not ad.action_slot:
        return None
    return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)


def stop(idb, path):
    """Stopwatch off: every key of the property goes. The value stays where it is now."""
    bag = easing_bag(idb)
    if bag:
        for fc in curves(idb, path):
            bag.fcurves.remove(fc)


# ===== [AUTO] Changed while the stopwatch is on: key it =====
_busy = False
_skip = False


def owners(ob):
    out = [ob]
    if ob.data is not None and hasattr(ob.data, "animation_data"):
        out.append(ob.data)
    return out


def changed(idb, f):
    """Paths whose value differs from their curve at frame f (the user moved them)."""
    out = []
    for fc in easing.id_fcurves(idb):
        if fc.data_path in out or fc.mute or fc.lock:
            continue
        try:
            v = idb.path_resolve(fc.data_path)
            v = v[fc.array_index] if hasattr(v, "__len__") else v
            v = float(v)
        except Exception:
            continue
        if abs(v - fc.evaluate(f)) > EPS * max(1.0, abs(v)):
            out.append(fc.data_path)
    return out


def check():
    global _busy, _skip
    if _skip:                        # Curves themselves were edited (Graph Editor, Tooly): not a move
        _skip = False
        return None
    _busy = True
    made = 0
    try:
        ctx = bpy.context
        f = ctx.scene.frame_current
        for ob in list(ctx.selected_objects or []):
            for idb in owners(ob):
                for path in changed(idb, f):
                    key(idb, path, f)
                    made += 1
    except Exception as e:
        print("Tooly stopwatch:", repr(e))
    finally:
        _busy = False
    return None


@persistent
def on_update(scene, depsgraph):
    global _skip
    if _busy:
        return
    for u in depsgraph.updates:
        if isinstance(u.id, bpy.types.Action):
            _skip = True
    if bpy.app.timers.is_registered(check):
        bpy.app.timers.unregister(check)          # Still changing: wait until it settles
    bpy.app.timers.register(check, first_interval=CHECK)


@persistent
def on_frame(scene, depsgraph=None):
    if bpy.app.timers.is_registered(check):       # Frame changed: the curves set the values, not the user
        bpy.app.timers.unregister(check)


# ===== [OPS] =====
def targets(context):
    obs = list(context.selected_objects or [])
    if not obs and context.active_object:
        obs = [context.active_object]
    return obs


class TOOLY_OT_key_prop(bpy.types.Operator):
    """Key this property at the playhead (AE Alt+Shift+P / S / R)"""
    bl_idname = "tooly.key_prop"
    bl_label = "Tooly: Key Property"
    bl_options = {'REGISTER', 'UNDO'}

    prop: bpy.props.EnumProperty(items=[(k, v[0], "") for k, v in PROPS.items()])

    def execute(self, context):
        obs = targets(context)
        if not obs:
            self.report({'WARNING'}, "Select an object first")
            return {'CANCELLED'}
        f = context.scene.frame_current
        for ob in obs:
            key(ob, path_of(ob, self.prop), f)
        self.report({'INFO'}, "%s key at %d" % (PROPS[self.prop][0], f))
        return {'FINISHED'}


class TOOLY_OT_stopwatch(bpy.types.Operator):
    """Stopwatch: on = key it now. Off = delete all its keys (like AE)"""
    bl_idname = "tooly.stopwatch"
    bl_label = "Tooly: Stopwatch"
    bl_options = {'REGISTER', 'UNDO'}

    path: bpy.props.StringProperty()
    data: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        f = context.scene.frame_current
        for ob in targets(context):
            idb = ob.data if self.data else ob
            if idb is None:
                continue
            if on(context.active_object.data if self.data else context.active_object, self.path):
                stop(idb, self.path)
            else:
                key(idb, self.path, f)
        return {'FINISHED'}


class TOOLY_OT_key_nav(bpy.types.Operator):
    """AE key navigator: previous key, add / remove a key here, next key"""
    bl_idname = "tooly.key_nav"
    bl_label = "Tooly: Key Navigator"
    bl_options = {'REGISTER', 'UNDO'}

    path: bpy.props.StringProperty()
    data: bpy.props.BoolProperty(default=False)
    go: bpy.props.EnumProperty(items=[('PREV', "Previous", ""), ('HERE', "Here", ""), ('NEXT', "Next", "")])

    def execute(self, context):
        sc = context.scene
        f = sc.frame_current
        ob = context.active_object
        idb = ob.data if self.data else ob
        fs = frames(idb, self.path)
        if self.go == 'PREV':
            before = [x for x in fs if x < f - .01]
            if before:
                sc.frame_current = int(round(before[-1]))
        elif self.go == 'NEXT':
            after = [x for x in fs if x > f + .01]
            if after:
                sc.frame_current = int(round(after[0]))
        else:
            for o in targets(context):
                i = o.data if self.data else o
                if i is None:
                    continue
                if any(abs(x - f) < .01 for x in frames(i, self.path)):
                    unkey(i, self.path, f)
                else:
                    key(i, self.path, f)
        return {'FINISHED'}


# ===== [PANEL] AE-style property rows =====
NAMES = {"location": "Position", "scale": "Scale", "rotation_euler": "Rotation", "rotation_quaternion": "Rotation",
         "rotation_axis_angle": "Rotation", "lens": "Focal Length", "energy": "Power", "color": "Color"}


def nice(path):
    if path in NAMES:
        return NAMES[path]
    tail = path.split(".")[-1].split("[")[0]
    return path.split('"')[1] + " " + tail.replace("_", " ").title() if '"' in path else tail.replace("_", " ").title()


def row(layout, idb, path, data=False, show=None):
    f = bpy.context.scene.frame_current
    is_on = on(idb, path)
    r = layout.row(align=True)
    op = r.operator("tooly.stopwatch", text="", icon='TIME', depress=is_on, emboss=True)
    op.path, op.data = path, data
    r.label(text=nice(path))
    if is_on:
        fs = frames(idb, path)
        here = any(abs(x - f) < .01 for x in fs)
        for go, icon in (('PREV', 'TRIA_LEFT'), ('HERE', 'KEYFRAME_HLT' if here else 'KEYFRAME'), ('NEXT', 'TRIA_RIGHT')):
            op = r.operator("tooly.key_nav", text="", icon=icon, emboss=False)
            op.path, op.data, op.go = path, data, go
    if show is not False:
        try:
            layout.row(align=True).prop(idb, path, text="")
        except Exception:
            pass


class TOOLY_PT_layer(bpy.types.Panel):
    bl_label = "Layer"
    bl_idname = "TOOLY_PT_layer"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Tooly"

    def draw(self, context):
        ob = context.active_object
        lay = self.layout
        if ob is None:
            lay.label(text="Select an object")
            return
        lay.label(text=ob.name, icon='OBJECT_DATA')
        col = lay.column(align=False)
        for k in ('P', 'R', 'S'):
            row(col, ob, path_of(ob, k))
        other = []
        for idb, data in ((ob, False), (ob.data, True)):
            if idb is None or not hasattr(idb, "animation_data"):
                continue
            for fc in easing.id_fcurves(idb):
                p = fc.data_path
                if (idb, p) in [(i, q) for i, q, _ in other] or (not data and p in ("location", "scale", path_of(ob, 'R'))):
                    continue
                other.append((idb, p, data))
        if other:
            lay.separator()
            lay.label(text="Also animated")
            col = lay.column(align=False)
            for idb, p, data in other:
                row(col, idb, p, data, show=False)


# ===== [REGISTER] =====
CLASSES = (TOOLY_OT_key_prop, TOOLY_OT_stopwatch, TOOLY_OT_key_nav, TOOLY_PT_layer)
EDITORS = (("Object Mode", 'EMPTY'), ("Pose", 'EMPTY'), ("Dopesheet", 'DOPESHEET_EDITOR'), ("Graph Editor", 'GRAPH_EDITOR'))
_keys = []


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    if on_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(on_update)
    if on_frame not in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.append(on_frame)
    kc = bpy.context.window_manager.keyconfigs.addon
    if not kc:
        return
    for name, space in EDITORS:
        km = kc.keymaps.new(name=name, space_type=space)
        for k in PROPS:
            kmi = km.keymap_items.new("tooly.key_prop", k, 'PRESS', alt=True, shift=True)
            kmi.properties.prop = k
            _keys.append((km, kmi))


def unregister():
    for km, kmi in _keys:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _keys.clear()
    if on_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(on_update)
    if on_frame in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(on_frame)
    if bpy.app.timers.is_registered(check):
        bpy.app.timers.unregister(check)
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
