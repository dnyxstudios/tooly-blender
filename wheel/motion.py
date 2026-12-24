# Easing, same maths as CSS cubic-bezier()
# Map: [BEZIER] [CURVES]

# ===== [BEZIER] x -> y for a cubic-bezier(x1, y1, x2, y2) =====
def cubic_bezier(x1, y1, x2, y2):
    cx = 3 * x1
    bx = 3 * (x2 - x1) - cx
    ax = 1 - cx - bx
    cy = 3 * y1
    by = 3 * (y2 - y1) - cy
    ay = 1 - cy - by

    def sx(t):
        return ((ax * t + bx) * t + cx) * t

    def sy(t):
        return ((ay * t + by) * t + cy) * t

    def dx(t):
        return (3 * ax * t + 2 * bx) * t + cx

    def solve(x):
        t = x
        for _ in range(8):   # Newton first
            e = sx(t) - x
            if abs(e) < 1e-6:
                return t
            d = dx(t)
            if abs(d) < 1e-6:
                break
            t -= e / d
        lo, hi, t = 0.0, 1.0, x   # Then halving
        for _ in range(30):
            e = sx(t)
            if abs(e - x) < 1e-6:
                return t
            if e < x:
                lo = t
            else:
                hi = t
            t = (lo + hi) / 2
        return t

    def ease(x):
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        return sy(solve(x))

    return ease


# ===== [CURVES] Smoothy's own =====
SPRING = cubic_bezier(.34, 1.56, .64, 1)   # --spring: balls and hub fly out


def tween(t, start, dur, ease, a, b):
    """Value at time t of a move a -> b that starts at `start` and lasts `dur` seconds."""
    if dur <= 0:
        return b
    k = (t - start) / dur
    return a + (b - a) * ease(min(1.0, max(0.0, k)))
