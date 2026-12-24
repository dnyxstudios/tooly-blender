# Graph page: the curves, read from Tooly's library like Smoothy does
# Map: [BACKUP] [LIBRARY]
# Item: [name, x1, y1, x2, y2, color]  (color '' = plain ball)
import json
import os

MAX = 12   # 12 to a page, like Smoothy

# ===== [BACKUP] Dnyx's row from graph-presets.json (10 Dec 2026), used if the file is missing =====
BACKUP = [
    ['In Eas', 0, 0.75, 0.25, 1, '#8FE87F'],
    ['In Med', 0, 1, 0.5, 1, '#8FE87F'],
    ['In Har', 0, 1, 0, 1, '#8FE87F'],
    ['Out Eas', 0.75, 0, 1, 0.25, '#C896FF'],
    ['Out Med', 0.875, 0, 1, 0, '#C896FF'],
    ['Out Har', 1, 0, 1, 0, '#C896FF'],
    ['S Eas', 0.75, 0, 0.25, 1, '#FFE07A'],
    ['S Med', 0.875, 0, 0.125, 1, '#FFE07A'],
    ['S Har', 1, 0, 0, 1, '#FFE07A'],
    ['S For', 0.375, 0, 0.125, 1, '#FFB07A'],
    ['S Bac', 0.875, 0, 0.75, 1, '#FFB07A'],
    ['S Bounce', 0.375, 0, 0.125, 0.75, ''],
]

# ===== [LIBRARY] Tooly's file: the collection picked for the wheel, else the row =====
LIB_FILE = os.path.expanduser("~/Library/Application Support/Tooly/graph-presets.json")
_cache = {"stamp": None, "items": None}


def _valid(p):
    return (isinstance(p, list) and len(p) >= 5 and isinstance(p[0], str)
            and all(isinstance(v, (int, float)) for v in p[1:5]))


def _clean(p):
    col = p[5] if len(p) > 5 and isinstance(p[5], str) and p[5].startswith('#') and len(p[5]) == 7 else ''
    return [p[0][:18], float(p[1]), float(p[2]), float(p[3]), float(p[4]), col]


def items():
    """The 12 curves on the Graph page. Re-reads the file only when it changed."""
    try:
        stamp = os.path.getmtime(LIB_FILE)
    except OSError:
        return [list(p) for p in BACKUP]
    if stamp == _cache["stamp"] and _cache["items"]:
        return _cache["items"]
    out = []
    try:
        with open(LIB_FILE, encoding="utf-8") as f:
            lib = json.load(f)
        src = lib.get("wheel") if isinstance(lib.get("wheel"), str) else ""
        if src:
            for c in lib.get("collections") or []:
                if isinstance(c, dict) and str(c.get("name")) == src:
                    out = [_clean(p) for p in (c.get("items") or []) if _valid(p)]
                    break
        if not out:
            out = [_clean(p) for p in (lib.get("row") or []) if _valid(p)]
    except Exception:
        out = []
    if not out:
        out = [list(p) for p in BACKUP]
    _cache["stamp"], _cache["items"] = stamp, out[:MAX]
    return _cache["items"]
