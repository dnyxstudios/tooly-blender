# AE keys: After Effects habits on Blender's timeline editors
# Map: [STEP] [WORK] [SELECT] [KEYS] [REGISTER]
# Only over the Timeline, Dope Sheet, Graph Editor, NLA and Tooly cards (the 3D view keeps Blender's keys).
#   A / D      one frame back / forward (hold to keep going). Shift: 10 frames
#   B / N      work area start / end at the playhead (Blender's preview range, the orange band)
#   Alt+B      clear the work area (Blender's Alt+P does too)
#   Cmd+A      select all keys (Blender's A is now frame back here)
# Turn any of them off: Preferences > Keymap, search "Tooly".
import bpy

# ===== [STEP] =====
def step(context, d):
    sc = context.scene
    sc.frame_current = sc.frame_current + d


class TOOLY_OT_frame_step(bpy.types.Operator):
    """One frame back / forward (AE style A / D)"""
    bl_idname = "tooly.frame_step"
    bl_label = "Tooly: Step Frame"
    bl_options = {'INTERNAL'}

    delta: bpy.props.IntProperty(default=1)

    def execute(self, context):
        step(context, self.delta)
        return {'FINISHED'}


# ===== [WORK] Work area = preview range =====
def work(context, side):
    sc = context.scene
    f = sc.frame_current
    if not sc.use_preview_range:
        sc.use_preview_range = True
        sc.frame_preview_start, sc.frame_preview_end = sc.frame_start, sc.frame_end
    if side == 'START':
        if f > sc.frame_preview_end:
            sc.frame_preview_end = f
        sc.frame_preview_start = f
    else:
        if f < sc.frame_preview_start:
            sc.frame_preview_start = f
        sc.frame_preview_end = f
    return "Work area %d–%d" % (sc.frame_preview_start, sc.frame_preview_end)


class TOOLY_OT_work_area(bpy.types.Operator):
    """Work area start / end at the playhead (AE style B / N)"""
    bl_idname = "tooly.work_area"
    bl_label = "Tooly: Set Work Area"
    bl_options = {'UNDO'}

    side: bpy.props.EnumProperty(items=[('START', "Start", ""), ('END', "End", "")])

    def execute(self, context):
        self.report({'INFO'}, work(context, self.side))
        return {'FINISHED'}


# ===== [SELECT] Cmd+A select all, per editor =====
SELECT = {"Dopesheet": "action.select_all", "Graph Editor": "graph.select_all", "NLA Editor": "nla.select_all"}

# ===== [KEYS] =====
EDITORS = (("Dopesheet", 'DOPESHEET_EDITOR'), ("Graph Editor", 'GRAPH_EDITOR'), ("NLA Editor", 'NLA_EDITOR'))
CLASSES = (TOOLY_OT_frame_step, TOOLY_OT_work_area)
_keys = []


def card_key(context, ch, shift=False):
    """Typing over a Tooly card. True = used."""
    if ch in ('a', 'd'):
        step(context, (-1 if ch == 'a' else 1) * (10 if shift else 1))
        return True
    if ch in ('b', 'n'):
        work(context, 'START' if ch == 'b' else 'END')
        return True
    return False


# ===== [REGISTER] =====
def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    kc = bpy.context.window_manager.keyconfigs.addon
    if not kc:
        return
    for name, space in EDITORS:
        km = kc.keymaps.new(name=name, space_type=space)
        for key, d in (('A', -1), ('D', 1)):
            for sh in (False, True):
                kmi = km.keymap_items.new("tooly.frame_step", key, 'PRESS', repeat=True, shift=sh)
                kmi.properties.delta = d * (10 if sh else 1)
                _keys.append((km, kmi))
        for key, side in (('B', 'START'), ('N', 'END')):
            kmi = km.keymap_items.new("tooly.work_area", key, 'PRESS')
            kmi.properties.side = side
            _keys.append((km, kmi))
        _keys.append((km, km.keymap_items.new("anim.previewrange_clear", 'B', 'PRESS', alt=True)))
        kmi = km.keymap_items.new(SELECT[name], 'A', 'PRESS', oskey=True)
        kmi.properties.action = 'SELECT'
        _keys.append((km, kmi))


def unregister():
    for km, kmi in _keys:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _keys.clear()
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
