from typing import Tuple


def clamp(value, low, high):
    return max(low, min(value, high))


def order_quad_points(pts):
    """
    pts: (4, 2)
    Returns points in order:
    top-left, top-right, bottom-right, bottom-left
    """
    pts = pts.astype("float32")
    s = pts.sum(axis=1)
    diff = pts[:, 0] - pts[:, 1]

    tl = pts[s.argmin()]
    br = pts[s.argmax()]
    tr = pts[diff.argmax()]
    bl = pts[diff.argmin()]

    return [tl, tr, br, bl]