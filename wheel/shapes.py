# Smooth circles and lines (one small shader, batched), and text, so edges stay crisp on Retina
# Map: [SHADER] [QUEUE] [CIRCLE] [LINE] [BEZIER] [TEXT] [COLOR]
# Every shape is a "capsule": a segment a->b with a radius. A circle is a capsule with a == b.
# Shapes queue up and draw in one go on flush(); text() flushes first so the order stays right.
import os
import blf
import gpu
from gpu_extras.batch import batch_for_shader

# ===== [SHADER] Distance-field capsule =====
_shader = None


def shader():
    global _shader
    if _shader is None:
        iface = gpu.types.GPUStageInterfaceInfo("tooly_shape_iface")
        iface.smooth('VEC2', "v_pos")
        iface.flat('VEC4', "v_seg")
        iface.flat('VEC2', "v_rad")
        iface.flat('VEC4', "v_col")
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant('MAT4', "ModelViewProjectionMatrix")
        info.vertex_in(0, 'VEC2', "pos")
        info.vertex_in(1, 'VEC4', "seg")   # a.x, a.y, b.x, b.y
        info.vertex_in(2, 'VEC2', "rad")   # radius, soft edge
        info.vertex_in(3, 'VEC4', "col")
        info.vertex_out(iface)
        info.fragment_out(0, 'VEC4', "FragColor")
        info.vertex_source(
            "void main() {"
            "  v_pos = pos; v_seg = seg; v_rad = rad; v_col = col;"
            "  gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0);"
            "}"
        )
        info.fragment_source(
            "void main() {"
            "  vec2 a = v_seg.xy, b = v_seg.zw, pa = v_pos - a, ba = b - a;"
            "  float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);"
            "  float d = length(pa - ba * h) - v_rad.x;"
            "  float k = 1.0 - smoothstep(-v_rad.y, v_rad.y, d);"
            "  FragColor = vec4(v_col.rgb, v_col.a * k);"
            "}"
        )
        _shader = gpu.shader.create_from_info(info)
        del info, iface
    return _shader


# ===== [QUEUE] Collect, then draw in one call =====
_q = {"pos": [], "seg": [], "rad": [], "col": []}


def _add(ax, ay, bx, by, r, color, soft):
    if r <= 0 or color[3] <= 0:
        return
    e = r + soft + 2
    x0, x1 = min(ax, bx) - e, max(ax, bx) + e
    y0, y1 = min(ay, by) - e, max(ay, by) + e
    c = rgba(color)
    for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y0), (x1, y1), (x0, y1)):
        _q["pos"].append(p)
        _q["seg"].append((ax, ay, bx, by))
        _q["rad"].append((r, soft))
        _q["col"].append(c)


def flush():
    if not _q["pos"]:
        return
    sh = shader()
    batch = batch_for_shader(sh, 'TRIS', _q)
    gpu.state.blend_set('ALPHA')   # blf.draw turns blending off: set it again every time
    sh.bind()
    batch.draw(sh)
    clear()


def clear():
    for v in _q.values():
        v.clear()


# ===== [CIRCLE] Disc with soft edge. soft ~0.75 px = crisp, bigger = shadow blur =====
def circle(x, y, r, color, soft=0.75):
    _add(x, y, x, y, r, color, soft)


def capsule(ax, ay, bx, by, r, color, soft=0.75):
    """Pill shape: everything within r of the segment a -> b."""
    _add(ax, ay, bx, by, r, color, soft)


# ===== [LINE] Line through points, round ends and joints (stroke-linecap: round) =====
def line(pts, width, color):
    for i in range(len(pts) - 1):
        _add(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width / 2, color, 0.65)


def dashed(a, b, width, color, dash, gap):
    """stroke-dasharray: dash gap, round ends"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = (dx * dx + dy * dy) ** .5
    if n < 0.5:
        return
    ux, uy = dx / n, dy / n
    d = 0.0
    while d < n:
        e = min(n, d + dash)
        line([(a[0] + ux * d, a[1] + uy * d), (a[0] + ux * e, a[1] + uy * e)], width, color)
        d += dash + gap


# ===== [BEZIER] Points along a cubic bezier =====
def bezier(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                    a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


# ===== [TEXT] Tooly's Fredoka =====
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "fonts")
FONTS = {"500": "Fredoka-500.woff", "600": "Fredoka-600.woff", "chip": "Fredoka-SemiBold.woff"}
_fonts = {}


def font(key):
    if key not in _fonts:
        fid = blf.load(os.path.join(FONT_DIR, FONTS[key]))
        _fonts[key] = fid if fid >= 0 else 0
    return _fonts[key]


def text(s, x, y, size, color, key="600", align="center"):
    """Draw text with its baseline at y. align: center / left."""
    flush()   # Shapes queued so far go under the text
    fid = font(key)
    blf.size(fid, size)
    w = blf.dimensions(fid, s)[0]
    blf.position(fid, x - w / 2 if align == "center" else x, y, 0)
    blf.color(fid, *color)   # Text is never turned linear (it looked too dark in the 3D Viewport)
    blf.draw(fid, s)


def text_width(s, size, key="600"):
    fid = font(key)
    blf.size(fid, size)
    return blf.dimensions(fid, s)[0]


def unload_fonts():
    for fid in _fonts.values():
        if fid:
            try:
                blf.unload(fid)
            except Exception:
                pass
    _fonts.clear()


# ===== [COLOR] '#RRGGBB' + alpha -> (r, g, b, a) =====
# The 3D Viewport draws in linear colour and turns it into screen colour after,
# so hex colours are turned linear there, or dark greys come out light.
LINEAR = False   # Set by draw.py for each editor


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgba(c):
    """Colour as the current editor needs it."""
    if not LINEAR:
        return c
    return (_lin(c[0]), _lin(c[1]), _lin(c[2]), c[3])


def hexc(h, a=1.0):
    h = h.lstrip('#')
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


# ===== [RRECT] Rounded rectangle (border-radius). Opaque colours only: it is built from overlapping pills =====
def rrect(x, y, w, h, r, color):
    """x, y = bottom left."""
    r = max(0.5, min(r, w / 2, h / 2))
    n = max(1, int((h - 2 * r) / max(1.0, r / 4)) + 1)
    for i in range(n + 1):
        cy = y + r + (h - 2 * r) * i / n
        _add(x + r, cy, x + w - r, cy, r, color, 0.75)


# ===== [TRI] Flat triangle (for filled icon shapes). Same queue, so the draw order holds =====
def tri(a, b, c, color):
    col = rgba(color)
    for p in (a, b, c):
        _q["pos"].append(p)
        _q["seg"].append((a[0], a[1], a[0], a[1]))
        _q["rad"].append((1e7, 0.75))    # Huge radius: every pixel of the triangle is inside
        _q["col"].append(col)
