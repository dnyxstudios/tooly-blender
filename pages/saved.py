# Saved curves made in Blender (the heart in the Graph card)
# Map: [FILE] [API]
# Own file. Tooly's graph-presets.json is written by the AE panel only (it never reads it back),
# so Blender never writes there.
import json
import os

# ===== [FILE] =====
FILE = os.path.expanduser("~/Library/Application Support/Tooly/blender-graphs.json")
MAX = 30
_data = None


def _load():
    global _data
    if _data is None:
        _data = {"saved": [], "snap": False}
        try:
            with open(FILE, encoding="utf-8") as f:
                d = json.load(f)
            for p in d.get("saved") or []:
                if isinstance(p, list) and len(p) >= 5 and all(isinstance(v, (int, float)) for v in p[1:5]):
                    _data["saved"].append([str(p[0])[:18]] + [float(v) for v in p[1:5]] + [p[5] if len(p) > 5 and isinstance(p[5], str) else ''])
            _data["snap"] = bool(d.get("snap"))
        except Exception:
            pass
    return _data


def _write():
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        tmp = FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"v": 1, "saved": _data["saved"], "snap": _data["snap"]}, f)
        os.replace(tmp, FILE)
    except Exception as e:
        print("Tooly saved curves:", repr(e))


# ===== [API] =====
def items():
    return _load()["saved"]


def find(c):
    for i, p in enumerate(items()):
        if all(abs(a - b) < 1e-4 for a, b in zip(p[1:5], c)):
            return i
    return -1


def toggle(c):
    """Save the curve, or remove it if it is saved. Returns True when it is now saved."""
    d = _load()
    i = find(c)
    if i >= 0:
        d["saved"].pop(i)
        _write()
        return False
    if len(d["saved"]) >= MAX:
        return None
    d["saved"].append(["Curve %d" % (len(d["saved"]) + 1)] + [round(float(v), 3) for v in c] + [''])
    _write()
    return True


def remove(i):
    d = _load()
    if 0 <= i < len(d["saved"]):
        d["saved"].pop(i)
        _write()


def snap():
    return _load()["snap"]


def set_snap(on):
    _load()["snap"] = bool(on)
    _write()
