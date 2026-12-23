"""Small pure-Python geometry helpers for software-only mock sensors."""


def ray_box(ox, oy, dx, dy, box):
    """Return the first non-negative intersection distance for a 2D ray/AABB."""
    xmin, xmax, ymin, ymax = box
    tmin = float("-inf")
    tmax = float("inf")

    for origin, direction, low, high in (
        (ox, dx, xmin, xmax),
        (oy, dy, ymin, ymax),
    ):
        if abs(direction) < 1e-12:
            if origin < low or origin > high:
                return None
            continue
        a = (low - origin) / direction
        b = (high - origin) / direction
        tmin = max(tmin, min(a, b))
        tmax = min(tmax, max(a, b))

    if tmax < max(tmin, 0.0):
        return None
    return tmin if tmin >= 0.0 else tmax
