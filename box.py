# Tooly Box: a docked Tooly panel. Cards: graphbox.py (Graph), bouncybox.py (Bouncy)
# Map: [MARK] [STATE] [DRAW] [TICK] [MAKE] [MOUSE] [KEYS] [REGISTER]
# Blender add-ons can't make a new editor type. So a box is a Text Editor that shows the text
# "Tooly Box", with its header hidden. Tooly paints over the whole of it and catches the mouse there.
# Dock, split and resize it like any Blender editor. It is saved with the file / workspace.

import bpy
from .wheel import shapes
from . import graphbox, bouncybox, layerbox, aekeys

# ===== [MARK] Which editors are boxes, and which card =====
MARK = "Tooly Box"
KINDS = {"graph": (MARK, graphbox, "Graph"), "bouncy": (MARK + " Bouncy", bouncybox, "Bouncy"),
         "layers": (MARK + " Layers", layerbox, "Layers")}


def card(area):
    name = area.spaces.active.text.name
    for kind, (text, mod, _) in KINDS.items():
        if name == text:
            return kind, mod
    return "graph", graphbox


def is_box(context):
    sp = context.space_data
    return (sp is not None and sp.type == 'TEXT_EDITOR' and sp.text is not None
            and sp.text.name.startswith(MARK) and context.region is not None and context.region.type == 'WINDOW')


# ===== [STATE] One per box (not saved) =====
_state = {}
_back = {}   # Area -> editor it was before


def state(area):
    kind, mod = card(area)
    k = (area.as_pointer(), kind)
    if k not in _state:
        _state[k] = mod.new_state()
    return _state[k]


# ===== [DRAW] =====
def draw():
    ctx = bpy.context
    if not is_box(ctx):
        return
    shapes.LINEAR = False
    try:
        card(ctx.area)[1].draw(ctx.region, state(ctx.area))
    except Exception as e:   # Never break Blender's own drawing
        shapes.clear()
        print("Tooly box draw:", repr(e))


# ===== [TICK] Redraw boxes ~30x a second (preview runs) =====
def boxes():
    out = []
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'TEXT_EDITOR':
                sp = area.spaces.active
                if sp.text is not None and sp.text.name.startswith(MARK):
                    out.append(area)
    return out


def tick():
    try:
        for area in boxes():
            area.tag_redraw()
    except Exception:
        pass
    return 1 / 30


# ===== [MAKE] Turn the editor under the mouse into a box, and back =====
class TOOLY_OT_box_make(bpy.types.Operator):
    """Turn the editor under the mouse into a Tooly box"""
    bl_idname = "tooly.box_make"
    bl_label = "Tooly: Make This Editor a Tooly Box"

    kind: bpy.props.EnumProperty(items=[(k, v[2], "") for k, v in KINDS.items()], default="graph")

    @classmethod
    def poll(cls, context):
        return context.area is not None

    def execute(self, context):
        area = context.area
        text = KINDS[self.kind][0]
        is_box_now = area.type == 'TEXT_EDITOR' and area.spaces.active.text and area.spaces.active.text.name.startswith(MARK)
        if not is_box_now:
            _back[area.as_pointer()] = area.ui_type
            area.type = 'TEXT_EDITOR'
        sp = area.spaces.active
        sp.text = bpy.data.texts.get(text) or bpy.data.texts.new(text)
        sp.text.use_fake_user = True
        sp.show_region_header = False
        sp.show_region_footer = False
        sp.show_region_ui = False
        sp.show_line_numbers = False
        area.tag_redraw()
        return {'FINISHED'}


def unmake(area):
    sp = area.spaces.active
    sp.show_region_header = True
    sp.show_region_footer = True
    sp.text = None
    back = _back.pop(area.as_pointer(), None)
    if back:
        try:
            area.ui_type = back
        except Exception:
            pass
    for k in [k for k in _state if k[0] == area.as_pointer()]:
        del _state[k]
    area.tag_redraw()


class TOOLY_MT_box(bpy.types.Menu):
    bl_label = "Tooly Box"
    bl_idname = "TOOLY_MT_box"

    def draw(self, context):
        for k, v in KINDS.items():
            self.layout.operator("tooly.box_make", text=v[2]).kind = k


# ===== [MOUSE] Hover, click, drag inside a box =====
class TOOLY_OT_box_hover(bpy.types.Operator):
    bl_idname = "tooly.box_hover"
    bl_label = "Tooly Box Hover"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return is_box(context)

    def invoke(self, context, event):
        if card(context.area)[1].hover(context.region, state(context.area), event.mouse_region_x, event.mouse_region_y):
            context.area.tag_redraw()
        return {'PASS_THROUGH'}


class TOOLY_OT_box_mouse(bpy.types.Operator):
    bl_idname = "tooly.box_mouse"
    bl_label = "Tooly Box Click"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return is_box(context)

    def invoke(self, context, event):
        st = state(context.area)
        st["_shift"] = event.shift
        mod = card(context.area)[1]
        if mod is bouncybox:
            what = mod.press(context, context.region, st, event.mouse_region_x, event.mouse_region_y, event.value == 'DOUBLE_CLICK')
        else:
            what = mod.press(context, context.region, st, event.mouse_region_x, event.mouse_region_y)
        if what == "close":
            unmake(context.area)
            return {'FINISHED'}
        context.area.tag_redraw()
        if what == "drag":
            context.window_manager.modal_handler_add(self)
            return {'RUNNING_MODAL'}
        return {'FINISHED'}   # Always eaten: a click never reaches the text editor

    def modal(self, context, event):
        st = state(context.area)
        if event.type == 'MOUSEMOVE':
            card(context.area)[1].drag(context.region, st, event.mouse_region_x, event.mouse_region_y)
            context.area.tag_redraw()
        elif event.type in {'LEFTMOUSE', 'ESC', 'RIGHTMOUSE'}:
            card(context.area)[1].release(st)
            context.area.tag_redraw()
            return {'FINISHED'}
        return {'RUNNING_MODAL'}


class TOOLY_OT_box_rmouse(bpy.types.Operator):
    bl_idname = "tooly.box_rmouse"
    bl_label = "Tooly Box Right Click"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return is_box(context)

    def invoke(self, context, event):
        card(context.area)[1].rpress(context, context.region, state(context.area), event.mouse_region_x, event.mouse_region_y)
        context.area.tag_redraw()
        return {'FINISHED'}


class TOOLY_OT_box_eat(bpy.types.Operator):
    """Typing in a box: A / D step frames, B / N set the work area. Bouncy card: P S R press its keys"""
    bl_idname = "tooly.box_eat"
    bl_label = "Tooly Box"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return is_box(context)

    def invoke(self, context, event):
        ch = (event.unicode or "").lower()
        mod = card(context.area)[1]
        plain = not (event.ctrl or event.oskey or event.alt)
        if plain and aekeys.card_key(context, ch, event.shift):
            context.area.tag_redraw()
        elif hasattr(mod, "key") and mod.key(context, state(context.area), ch, event):
            context.area.tag_redraw()
        elif card(context.area)[1] is bouncybox and ch in bouncybox.TYPED and not (event.ctrl or event.oskey or event.alt):
            bouncybox.tap(context, state(context.area), ch)
            context.area.tag_redraw()
        return {'FINISHED'}


class TOOLY_OT_box_wheel(bpy.types.Operator):
    """Scroll a box (mouse wheel or trackpad)"""
    bl_idname = "tooly.box_wheel"
    bl_label = "Tooly Box Scroll"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return is_box(context)

    def invoke(self, context, event):
        mod = card(context.area)[1]
        if not hasattr(mod, "wheel"):
            return {'FINISHED'}
        if event.type == 'WHEELUPMOUSE':
            dy = -40
        elif event.type == 'WHEELDOWNMOUSE':
            dy = 40
        else:
            dy = event.mouse_prev_y - event.mouse_y
        mod.wheel(context.region, state(context.area), dy, event)
        context.area.tag_redraw()
        return {'FINISHED'}


# ===== [KEYS] =====
CLASSES = (TOOLY_MT_box, TOOLY_OT_box_make, TOOLY_OT_box_hover, TOOLY_OT_box_mouse, TOOLY_OT_box_rmouse, TOOLY_OT_box_eat,
           TOOLY_OT_box_wheel)
_keys = []
_handle = None


def register():
    global _handle
    for c in CLASSES:
        bpy.utils.register_class(c)
    _handle = bpy.types.SpaceTextEditor.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')
    bpy.app.timers.register(tick, first_interval=1.0, persistent=True)
    kc = bpy.context.window_manager.keyconfigs.addon
    if not kc:
        return
    km = kc.keymaps.new(name="Window", space_type='EMPTY')
    kmi = km.keymap_items.new("wm.call_menu", 'E', 'PRESS', ctrl=True, shift=True)
    kmi.properties.name = TOOLY_MT_box.bl_idname
    _keys.append((km, kmi))
    km = kc.keymaps.new(name="Text", space_type='TEXT_EDITOR')
    _keys.append((km, km.keymap_items.new("tooly.box_mouse", 'LEFTMOUSE', 'PRESS')))
    _keys.append((km, km.keymap_items.new("tooly.box_mouse", 'LEFTMOUSE', 'PRESS', shift=True)))
    for t in ('WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'TRACKPADPAN'):
        _keys.append((km, km.keymap_items.new("tooly.box_wheel", t, 'ANY')))
    for t in ('DEL', 'BACK_SPACE'):
        _keys.append((km, km.keymap_items.new("tooly.box_eat", t, 'PRESS')))
    _keys.append((km, km.keymap_items.new("tooly.box_mouse", 'LEFTMOUSE', 'DOUBLE_CLICK')))
    _keys.append((km, km.keymap_items.new("tooly.box_hover", 'MOUSEMOVE', 'ANY', any=True)))
    _keys.append((km, km.keymap_items.new("tooly.box_rmouse", 'RIGHTMOUSE', 'PRESS')))
    _keys.append((km, km.keymap_items.new("tooly.box_eat", 'TEXTINPUT', 'ANY', any=True)))


def unregister():
    global _handle
    for km, kmi in _keys:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _keys.clear()
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)
    if _handle is not None:
        bpy.types.SpaceTextEditor.draw_handler_remove(_handle, 'WINDOW')
        _handle = None
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
    _state.clear()
    _back.clear()
    graphbox.texicons.unload()
