# Toolbar icons from Figma, drawn smooth at any size
# Map: [LOAD] [SHADER] [DRAW] [STROKE] [IMAGE]
# assets/icons/dock.npz holds each icon part as a 12x alpha picture (made from the Figma SVGs,
# see assets/icons/figma/README.txt). The shader averages 36 samples per screen pixel, so the
# edges stay clean when it is drawn small, turned or squeezed.
import json
import math
import os
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader
from .wheel import shapes

ASSETS = os.path.join(os.path.dirname(__file__), "assets")
DIR = os.path.join(ASSETS, "icons")
PACKS = {"dock": os.path.join(DIR, "dock"),                    # Alpha masks (one colour)
         "modes": os.path.join(ASSETS, "bouncy", "modes"),
         "bouncy": os.path.join(ASSETS, "bouncy", "bouncy")}   # Full colour pictures

# ===== [LOAD] Parts -> GPU textures, made on first use =====
_info = {}
_tex = {}


def info(pack="dock"):
    if pack not in _info:
        with open(PACKS[pack] + ".json", encoding="utf-8") as f:
            _info[pack] = json.load(f)
    return _info[pack]


def texture(name, pack="dock"):
    key = pack + ":" + name
    if key not in _tex:
        with np.load(PACKS[pack] + ".npz") as z:
            a = z[name]
        h, w = a.shape[:2]
        rgba = a.ndim == 3
        a = a.astype(np.float32) / 255.0
        buf = gpu.types.Buffer('FLOAT', a.size, a.ravel())
        tex = gpu.types.GPUTexture((w, h), format='RGBA16F' if rgba else 'R16F', data=buf)
        tex.filter_mode(True)
        _tex[key] = tex
    return _tex[key]


def unload():
    _tex.clear()


# ===== [SHADER] Alpha picture, 6 x 6 samples per pixel =====
_shader = None


def shader():
    global _shader
    if _shader is None:
        iface = gpu.types.GPUStageInterfaceInfo("tooly_icon_iface")
        iface.smooth('VEC2', "v_uv")
        info_ = gpu.types.GPUShaderCreateInfo()
        info_.push_constant('MAT4', "ModelViewProjectionMatrix")
        info_.push_constant('VEC4', "color")
        info_.sampler(0, 'FLOAT_2D', "image")
        info_.vertex_in(0, 'VEC2', "pos")
        info_.vertex_in(1, 'VEC2', "uv")
        info_.vertex_out(iface)
        info_.fragment_out(0, 'VEC4', "FragColor")
        info_.vertex_source(
            "void main() {"
            "  v_uv = uv;"
            "  gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0);"
            "}"
        )
        info_.fragment_source(
            "void main() {"
            "  vec2 dx = dFdx(v_uv), dy = dFdy(v_uv);"
            "  float a = 0.0;"
            "  for (int i = 0; i < 6; i++) {"
            "    for (int j = 0; j < 6; j++) {"
            "      vec2 o = dx * ((float(i) + 0.5) / 6.0 - 0.5) + dy * ((float(j) + 0.5) / 6.0 - 0.5);"
            "      a += texture(image, v_uv + o).r;"
            "    }"
            "  }"
            "  a /= 36.0;"
            "  FragColor = vec4(color.rgb, color.a * a);"
            "}"
        )
        _shader = gpu.shader.create_from_info(info_)
        del info_, iface
    return _shader


# ===== [DRAW] =====
def draw(name, cx, cy, unit, color, k=1.0, rot=0.0, sx=1.0, sy=1.0, pack="dock"):
    """Icon part centred on cx, cy (px, y up).
    unit: px per Figma unit. k: whole scale. rot: degrees clockwise (CSS). sx / sy: squeeze, -1 = mirror."""
    if color[3] <= 0 or abs(sx) < .003 or abs(sy) < .003:
        return
    m = info(pack)[name]
    vw, vh = m["vb"]
    pad = m["pad"]
    hw = (vw / 2 + pad) * unit * k
    hh = (vh / 2 + pad) * unit * k
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for x, y in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
        x, y = x * sx, y * sy
        pts.append((cx + x * ca + y * sa, cy - x * sa + y * ca))
    uv = [(0, 0), (1, 0), (1, 1), (0, 1)]       # Picture rows start at the bottom
    sh = shader()
    batch = batch_for_shader(sh, 'TRIS', {"pos": [pts[i] for i in (0, 1, 2, 0, 2, 3)],
                                         "uv": [uv[i] for i in (0, 1, 2, 0, 2, 3)]})
    gpu.state.blend_set('ALPHA')
    sh.bind()
    sh.uniform_sampler("image", texture(name, pack))
    sh.uniform_float("color", shapes.rgba(color))
    batch.draw(sh)


# ===== [STROKE] Line icon (the green check). part 0..1 = how much is drawn =====
def stroke(pts, cx, cy, size, vb, width, color, k=1.0, part=1.0):
    s = size / vb * k
    sp = [(cx + (p[0] - vb / 2) * s, cy - (p[1] - vb / 2) * s) for p in pts]
    if part < 1:
        left, out = sum(math.dist(sp[i], sp[i + 1]) for i in range(len(sp) - 1)) * max(0.0, part), [sp[0]]
        for i in range(len(sp) - 1):
            seg = math.dist(sp[i], sp[i + 1])
            if seg >= left:
                t = left / seg if seg else 0
                out.append((sp[i][0] + (sp[i + 1][0] - sp[i][0]) * t, sp[i][1] + (sp[i + 1][1] - sp[i][1]) * t))
                break
            out.append(sp[i + 1])
            left -= seg
        sp = out
    if len(sp) > 1:
        shapes.line(sp, width * s, color)
        shapes.flush()


# ===== [IMAGE] Full colour picture (Bouncy panel parts), 6 x 6 samples =====
_ishader = None


def image_shader():
    global _ishader
    if _ishader is None:
        iface = gpu.types.GPUStageInterfaceInfo("tooly_img_iface")
        iface.smooth('VEC2', "v_uv")
        i = gpu.types.GPUShaderCreateInfo()
        i.push_constant('MAT4', "ModelViewProjectionMatrix")
        i.push_constant('VEC4', "tint")
        i.sampler(0, 'FLOAT_2D', "image")
        i.vertex_in(0, 'VEC2', "pos")
        i.vertex_in(1, 'VEC2', "uv")
        i.vertex_out(iface)
        i.fragment_out(0, 'VEC4', "FragColor")
        i.vertex_source(
            "void main() {"
            "  v_uv = uv;"
            "  gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0);"
            "}"
        )
        i.fragment_source(
            "void main() {"
            "  vec2 dx = dFdx(v_uv), dy = dFdy(v_uv);"
            "  vec4 c = vec4(0.0);"
            "  for (int a = 0; a < 6; a++) {"
            "    for (int b = 0; b < 6; b++) {"
            "      vec2 o = dx * ((float(a) + 0.5) / 6.0 - 0.5) + dy * ((float(b) + 0.5) / 6.0 - 0.5);"
            "      vec4 s = texture(image, v_uv + o);"
            "      c += vec4(s.rgb * s.a, s.a);"
            "    }"
            "  }"
            "  c /= 36.0;"
            "  FragColor = vec4(c.rgb * tint.rgb, c.a) * tint.a;"
            "}"
        )
        _ishader = gpu.shader.create_from_info(i)
        del i, iface
    return _ishader


def image(name, quad, tint=(1, 1, 1, 1), pack="bouncy"):
    """quad: 4 corners in px (y up): bottom-left, bottom-right, top-right, top-left.
    tint: rgb multiplies (darker on press), a = see-through."""
    if tint[3] <= 0:
        return
    uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    sh = image_shader()
    batch = batch_for_shader(sh, 'TRIS', {"pos": [quad[i] for i in (0, 1, 2, 0, 2, 3)],
                                         "uv": [uv[i] for i in (0, 1, 2, 0, 2, 3)]})
    gpu.state.blend_set('ALPHA_PREMULT')
    sh.bind()
    sh.uniform_sampler("image", texture(name, pack))
    sh.uniform_float("tint", tint)
    batch.draw(sh)
    gpu.state.blend_set('ALPHA')
