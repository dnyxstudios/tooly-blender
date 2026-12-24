# Tooly for Blender
# Map: [INFO] [KEYS] [REGISTER]
# The wheel lives in wheel/: operator.py (input), draw.py (look), shapes.py (circles), motion.py (easing).
# box.py is the docked Tooly Box. graphbox.py / bouncybox.py / layerbox.py are the cards inside it. bouncy.py does Bouncy.
# aekeys.py: AE keys on the timeline editors (A / D frames, B / N work area, Cmd+A select all).
# stopwatch.py: AE stopwatches (auto-key per animated property, Alt+Shift+P/S/R, Tooly sidebar tab).
# easing.py puts a curve on keys. pages/graph.py is the curve list. pages/tools.py is the Quick Tools.

# ===== [INFO] Version (keep the same as blender_manifest.toml) =====
bl_info = {
    "name": "Tooly for Blender",
    "author": "DNYX Studios",
    "version": (0, 17, 0),
    "blender": (5, 0, 0),
    "location": "Ctrl+E in 3D Viewport, Graph Editor, Dope Sheet",
    "description": "Graph Wheel, Quick Tools, and Tooly Box cards (Graph, Bouncy)",
    "category": "Animation",
}

import bpy
from .wheel import operator, shapes
from . import box, bouncy, aekeys, stopwatch

# ===== [KEYS] Ctrl+E opens the wheel =====
KEYMAPS = [
    ("3D View", 'VIEW_3D'),
    ("Graph Editor", 'GRAPH_EDITOR'),
    ("Dopesheet", 'DOPESHEET_EDITOR'),
    ("Text", 'TEXT_EDITOR'),             # Only works over a Tooly Box (wheel poll)
]
_keys = []


def register_keys():
    kc = bpy.context.window_manager.keyconfigs.addon
    if not kc:   # Blender run without UI
        return
    for name, space in KEYMAPS:
        km = kc.keymaps.new(name=name, space_type=space)
        kmi = km.keymap_items.new(operator.TOOLY_OT_wheel.bl_idname, 'E', 'PRESS', ctrl=True)
        _keys.append((km, kmi))


def unregister_keys():
    for km, kmi in _keys:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _keys.clear()


# ===== [REGISTER] =====
def register():
    bpy.utils.register_class(operator.TOOLY_OT_wheel)
    register_keys()
    box.register()
    bouncy.register()
    aekeys.register()
    stopwatch.register()


def unregister():
    stopwatch.unregister()
    aekeys.unregister()
    bouncy.unregister()
    box.unregister()
    unregister_keys()
    bpy.utils.unregister_class(operator.TOOLY_OT_wheel)
    shapes.unload_fonts()
