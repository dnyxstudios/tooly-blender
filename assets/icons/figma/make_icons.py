import re, os, subprocess, json
SRC = "fig_dock"
OUT = "icon_render"
S, PAD = 12, 3          # Render scale, padding (Figma units)
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

def svg(name):
    return open(os.path.join(SRC, name)).read()

def drop_group(s, gid):
    return re.sub(r'<g id="%s">.*?</g>\s*' % re.escape(gid), '', s, flags=re.S)

def drop_path(s, pid):
    return re.sub(r'<path id="%s"[^>]*/>\s*' % re.escape(pid), '', s, flags=re.S)

def white(s):
    s = s.replace('#E8E8E8', '#FFFFFF')
    s = re.sub(r'\s(fill|stroke)-opacity="[^"]*"', '', s)
    return s

parts = {
    "undo": svg("a0.svg"),
    "snap_body": drop_group(drop_group(svg("a2.svg"), "Vector_2"), "Vector_3"),
    "snap_tips": drop_group(svg("a2.svg"), "Vector"),
    "flip_ghost": drop_group(svg("a4.svg"), "Vector_2"),
    "flip_solid": drop_path(svg("a4.svg"), "Vector"),
    "speed": svg("a6.svg"),
    "share": svg("a9.svg"),
    "copy": svg("a7.svg"),
    "saved": svg("a3.svg"),
    "fav": svg("a8.svg"),
}
meta = {}
for name, s in parts.items():
    s = white(s)
    vw, vh = [float(v) for v in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', s).groups()]
    W, H = round((vw + 2 * PAD) * S), round((vh + 2 * PAD) * S)
    s = re.sub(r'width="[\d.]+" height="[\d.]+"', 'width="%g" height="%g"' % (vw * S, vh * S), s, count=1)
    s = s.replace('style="display: block;"', 'style="display:block;position:absolute;left:%dpx;top:%dpx"' % (PAD * S, PAD * S))
    html = os.path.abspath(os.path.join(OUT, name + ".html"))
    open(html, "w").write('<!doctype html><html><body style="margin:0;background:transparent;overflow:hidden">%s</body></html>' % s)
    png = os.path.abspath(os.path.join(OUT, name + ".png"))
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--default-background-color=00000000", "--window-size=%d,%d" % (W, H), "--screenshot=" + png, "file://" + html],
                   capture_output=True, timeout=60)
    meta[name] = {"vb": [vw, vh], "pad": PAD, "scale": S, "size": [W, H], "ok": os.path.exists(png)}
json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1)
print(json.dumps({k: (v["size"], v["ok"]) for k, v in meta.items()}))
