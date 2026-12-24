# The wheel operator: opens at the mouse, keeps input while open, closes on Esc / right-click / Ctrl+E
# Map: [SPACES] [LAST] [OPEN] [INPUT] [APPLY] [TOOL] [CLOSE]
import time
import bpy
from . import draw
from .. import easing
from ..pages import graph, tools

# ===== [SPACES] =====
# Editors where the shortcut opens the wheel
OPEN_IN = {'VIEW_3D', 'GRAPH_EDITOR', 'DOPESHEET_EDITOR'}
# The wheel is drawn by every region it touches (so it is never cut off): all editors, all region kinds
SPACE_TYPES = [
    'SpaceView3D', 'SpaceGraphEditor', 'SpaceDopeSheetEditor', 'SpaceNLA', 'SpaceImageEditor',
    'SpaceSequenceEditor', 'SpaceClipEditor', 'SpaceTextEditor', 'SpaceNodeEditor', 'SpaceConsole',
    'SpaceInfo', 'SpaceOutliner', 'SpaceProperties', 'SpaceFileBrowser', 'SpaceSpreadsheet',
    'SpacePreferences',
]
REGION_TYPES = [
    'WINDOW', 'HEADER', 'TOOL_HEADER', 'FOOTER', 'CHANNELS', 'UI', 'TOOLS', 'TOOL_PROPS',
    'NAVIGATION_BAR', 'EXECUTE', 'PREVIEW', 'ASSET_SHELF', 'ASSET_SHELF_HEADER',
]
EDGE = draw.R + 70   # Keep the wheel this far from the window edge (CSS px), like Tooly
HOLD = 0.26          # Seconds held before letting go of E picks (flick)
ERR_SHOW = 1.1       # Seconds the red hub stays

PAGE_KEYS = {'ONE': 'ease', 'NUMPAD_1': 'ease', 'TWO': 'tools', 'NUMPAD_2': 'tools'}

# ===== [LAST] Last curve and tool used (this Blender session; saved in preferences later) =====
_last = {"curve": None, "tool": 0}


def last_index(items):
    c = _last["curve"]
    if c:
        for i, p in enumerate(items):
            if p[1:5] == c[1:5] and p[0] == c[0]:
                return i
    return 0


def clamp(v, lo, hi, m):
    return min(max(v, lo + m), hi - m) if hi - lo > 2 * m else (lo + hi) / 2


class TOOLY_OT_wheel(bpy.types.Operator):
    """Open the Tooly wheel at the mouse"""
    bl_idname = "tooly.wheel"
    bl_label = "Tooly Wheel"
    bl_options = {'REGISTER', 'UNDO'}   # One undo step per applied curve

    @classmethod
    def poll(cls, context):
        a, r = context.area, context.region
        if a is not None and a.type == 'TEXT_EDITOR':
            from .. import box                      # Over a Tooly Box (Layers card): eases its selected keys
            return box.is_box(context)
        return a is not None and a.type in OPEN_IN and r is not None and r.type == 'WINDOW'

    # ===== [OPEN] =====
    def invoke(self, context, event):
        win = context.window
        s = context.preferences.system.ui_scale
        m = EDGE * s
        areas = win.screen.areas   # Editors only: not the top bar or status bar
        x0 = min(a.x for a in areas)
        x1 = max(a.x + a.width for a in areas)
        y0 = min(a.y for a in areas)
        y1 = max(a.y + a.height for a in areas)
        # Stay inside this editor when it is big enough (no editor border through the wheel);
        # a small one (the Timeline) lets the wheel hang over its neighbours instead
        a = context.area
        if a.width > 2 * m:
            x0, x1 = a.x, a.x + a.width
        if a.height > 2 * m:
            y0, y1 = a.y, a.y + a.height
        cx = clamp(event.mouse_x, x0, x1, m)
        cy = clamp(event.mouse_y, y0, y1, m)

        items = graph.items()
        pages = {'ease': items, 'tools': tools.TOOLS}
        curs = {'ease': last_index(items), 'tools': _last["tool"]}
        self.st = draw.State(win, cx, cy, s, pages, curs)   # Always opens on Graph
        self.st.pick(event.mouse_x, event.mouse_y)
        self.window = win
        self.err_until = 0.0
        self.handles = []
        for sp in SPACE_TYPES:
            cls = getattr(bpy.types, sp, None)
            if cls is None:
                continue
            for rt in REGION_TYPES:
                try:
                    self.handles.append((cls, rt, cls.draw_handler_add(draw.draw, (self.st,), rt, 'POST_PIXEL')))
                except Exception:   # This editor has no such region
                    pass
        self.timer = context.window_manager.event_timer_add(1 / 60, window=win)
        context.window_manager.modal_handler_add(self)
        self.redraw()
        return {'RUNNING_MODAL'}

    # ===== [INPUT] =====
    def modal(self, context, event):
        if event.type == 'TIMER':
            if self.st.err and time.perf_counter() > self.err_until:
                return self.close(context)
            self.redraw()   # Spring + the hub's running dot
            return {'PASS_THROUGH'}
        if self.st.err:   # Showing the error: wait it out (Esc closes now)
            if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
                return self.close(context)
            return {'RUNNING_MODAL'}
        if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
            self.st.pick(event.mouse_x, event.mouse_y)
            return {'RUNNING_MODAL'}
        if event.value == 'PRESS' and (
            event.type in {'ESC', 'RIGHTMOUSE'}
            or (event.type == 'E' and event.ctrl)   # Same shortcut again: close
        ):
            return self.close(context)
        if event.value == 'PRESS' and event.type in PAGE_KEYS:   # 1: Graph, 2: Quick Tools
            self.st.set_kind(PAGE_KEYS[event.type])
            self.st.pick(event.mouse_x, event.mouse_y)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':   # Click: lit ball, else the last one
            return self.apply(context)
        if event.type == 'E' and event.value == 'RELEASE':   # Hold, flick, let go
            if self.st.hot >= 0 and self.st.age() > HOLD:
                return self.apply(context)
        return {'RUNNING_MODAL'}   # Wheel is open: everything else waits

    # ===== [APPLY] Curve -> keys. Nothing to ease: red hub with AE's words =====
    def apply(self, context):
        st = self.st
        i = st.hot if st.hot >= 0 else st.cur
        if not (0 <= i < len(st.items)):
            return self.close(context)
        p = st.items[i]
        if st.kind == 'tools':
            return self.tool(context, i, p)
        _last["curve"] = list(p)
        try:
            n = easing.apply(context, p[1:5])
        except Exception as e:
            print("Tooly wheel:", repr(e))
            n = -1
        if n <= 0:
            st.err = "Select 2+ keys" if n == 0 else "Could not apply"
            self.err_until = time.perf_counter() + ERR_SHOW
            return {'RUNNING_MODAL'}
        self.report({'INFO'}, "Tooly: %s on %d key pair%s" % (p[0], n, "" if n == 1 else "s"))
        return self.close(context, done=True)

    # ===== [TOOL] Quick Tools: run it. 'ERR:words' -> red hub =====
    def tool(self, context, i, p):
        _last["tool"] = i
        try:
            out = str(tools.run(context, p[2]))
        except Exception as e:
            print("Tooly wheel:", repr(e))
            out = 'ERR:Could not do that'
            self.dirty = True   # It may have got halfway: keep an undo step
        if out.startswith('ERR:'):
            msg = out[4:26]
            self.st.err = msg[:1].upper() + msg[1:]
            self.err_until = time.perf_counter() + ERR_SHOW
            return {'RUNNING_MODAL'}
        self.report({'INFO'}, "Tooly: %s (%s)" % (p[1], out[3:]))
        return self.close(context, done=True)

    # ===== [CLOSE] Gone at once, like Smoothy =====
    def close(self, context, done=False):
        for cls, rt, h in self.handles:
            try:
                cls.draw_handler_remove(h, rt)
            except Exception:
                pass
        self.handles = []
        try:
            context.window_manager.event_timer_remove(self.timer)
        except Exception:
            pass
        self.redraw(everything=True)
        return {'FINISHED'} if done or getattr(self, "dirty", False) else {'CANCELLED'}   # Cancelled: no undo step

    def redraw(self, everything=False):
        """Redraw the editors the wheel touches."""
        st = self.st
        e = draw.REACH * st.s
        try:
            for a in self.window.screen.areas:
                if everything or not (st.cx + e < a.x or st.cx - e > a.x + a.width
                                      or st.cy + e < a.y or st.cy - e > a.y + a.height):
                    a.tag_redraw()
        except ReferenceError:   # Window was closed
            pass

    def cancel(self, context):
        self.close(context)
