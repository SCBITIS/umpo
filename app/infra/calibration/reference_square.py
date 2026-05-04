from __future__ import annotations

import numpy as np
import cv2


def order_quad_points(pts):
    pts = pts.astype("float32")
    s = pts.sum(axis=1)
    diff = pts[:, 0] - pts[:, 1]
    tl = pts[s.argmin()]
    br = pts[s.argmax()]
    tr = pts[diff.argmax()]
    bl = pts[diff.argmin()]
    return [tl, tr, br, bl]


def crop_rotated_roi_by_obb(image, quad_pts, out_w=None, out_h=None, pad=16):
    pts = np.array(order_quad_points(quad_pts), dtype=np.float32)
    width_a = np.linalg.norm(pts[2] - pts[3])
    width_b = np.linalg.norm(pts[1] - pts[0])
    height_a = np.linalg.norm(pts[1] - pts[2])
    height_b = np.linalg.norm(pts[0] - pts[3])
    w = int(round(max(width_a, width_b)))
    h = int(round(max(height_a, height_b)))
    if out_w is None:
        out_w = max(32, w + 2 * pad)
    if out_h is None:
        out_h = max(32, h + 2 * pad)
    dst = np.array([[pad, pad], [out_w-1-pad, pad],
                    [out_w-1-pad, out_h-1-pad], [pad, out_h-1-pad]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(pts, dst)
    return cv2.warpPerspective(image, M, (out_w, out_h))


def _find_largest_centered_contour(mask, min_area=80):
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    h, w = mask.shape[:2]
    cx0, cy0 = w / 2.0, h / 2.0
    best = None
    best_score = -1e18
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < min_area:
            continue
        m = cv2.moments(cnt)
        if abs(m["m00"]) < 1e-6:
            continue
        cx = m["m10"] / m["m00"]
        cy = m["m01"] / m["m00"]
        dist = np.hypot(cx - cx0, cy - cy0)
        score = area - dist * 10.0
        if score > best_score:
            best_score = score
            best = cnt
    return best


def _circle_from_contour(cnt):
    if cnt is None:
        return None
    (x, y), r = cv2.minEnclosingCircle(cnt)
    if len(cnt) >= 5:
        ellipse = cv2.fitEllipse(cnt)
        (_, _), (a, b), _ = ellipse
        r = (a + b) / 4.0
    return float(x), float(y), float(r)


def _detect_inner_hough(gray, outer_circle):
    if outer_circle is None:
        return None
    ox, oy, outer_r = outer_circle
    blur = cv2.GaussianBlur(gray, (5, 5), 1.5)
    min_r = max(4, int(outer_r * 0.18))
    max_r = max(min_r + 2, int(outer_r * 0.70))
    circles = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT, dp=1.2, minDist=10,
                                param1=120, param2=18, minRadius=min_r, maxRadius=max_r)
    if circles is None:
        return None
    circles = np.squeeze(circles, axis=0)
    best = None
    best_score = 1e18
    for x, y, r in circles:
        center_dist = np.hypot(x - ox, y - oy)
        if center_dist > outer_r * 0.20:
            continue
        score = center_dist - r * 0.01
        if score < best_score:
            best_score = score
            best = (float(x), float(y), float(r))
    return best


def measure_washer_from_detection(frame_bgr, quad_pts):
    roi = crop_rotated_roi_by_obb(frame_bgr, quad_pts, pad=20)
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    gray_blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, bright_mask = cv2.threshold(gray_blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    kernel5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    bright_mask = cv2.morphologyEx(bright_mask, cv2.MORPH_OPEN, kernel3, iterations=1)
    bright_mask = cv2.morphologyEx(bright_mask, cv2.MORPH_CLOSE, kernel5, iterations=2)
    outer_cnt = _find_largest_centered_contour(bright_mask, min_area=150)
    outer_circle = _circle_from_contour(outer_cnt)
    result = {"ok": False, "roi": roi, "debug": roi.copy(), "methods": {}}
    dbg = roi.copy()
    if outer_circle is None:
        result["debug"] = dbg
        return result
    ox, oy, outer_r = outer_circle
    result["methods"]["outer"] = {"ok": True, "diameter_px": outer_r * 2.0, "radius_px": outer_r}
    dark_mask = cv2.bitwise_not(bright_mask)
    circle_mask = np.zeros_like(dark_mask)
    cv2.circle(circle_mask, (int(ox), int(oy)), int(outer_r * 0.80), 255, -1)
    dark_mask = cv2.bitwise_and(dark_mask, circle_mask)
    dark_mask = cv2.morphologyEx(dark_mask, cv2.MORPH_OPEN, kernel3, iterations=1)
    dark_mask = cv2.morphologyEx(dark_mask, cv2.MORPH_CLOSE, kernel5, iterations=1)
    hole_cnt = _find_largest_centered_contour(dark_mask, min_area=40)
    inner_circle = _circle_from_contour(hole_cnt)
    if inner_circle is None:
        inner_circle = _detect_inner_hough(gray, outer_circle)
    if inner_circle is not None:
        ix, iy, inner_r = inner_circle
        center_dist = np.hypot(ix - ox, iy - oy)
        if center_dist <= outer_r * 0.25 and inner_r < outer_r * 0.85:
            result["methods"]["inner"] = {"ok": True, "diameter_px": inner_r * 2.0, "radius_px": inner_r}
    cv2.circle(dbg, (int(ox), int(oy)), int(outer_r), (0, 255, 0), 2)
    if "inner" in result["methods"]:
        inner_r = result["methods"]["inner"]["radius_px"]
        ix, iy, _ = inner_circle
        cv2.circle(dbg, (int(ix), int(iy)), int(inner_r), (0, 0, 255), 2)
    result["ok"] = True
    result["debug"] = dbg
    return result


def measure_round_object_from_detection(frame_bgr, quad_pts):
    return measure_washer_from_detection(frame_bgr, quad_pts)


def convert_round_to_mm(meas, mm_per_px):
    if not meas or not meas.get("ok") or mm_per_px is None:
        return meas
    for _, v in meas.get("methods", {}).items():
        if not v.get("ok", False):
            continue
        if "diameter_px" in v:
            v["diameter_mm"] = v["diameter_px"] * mm_per_px
        if "radius_px" in v:
            v["radius_mm"] = v["radius_px"] * mm_per_px
    return meas


def _find_square_from_mask(mask, min_area=400):
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    best_score = -1.0
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < min_area:
            continue
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)
        if len(approx) != 4:
            continue
        rect = cv2.minAreaRect(cnt)
        (_, _), (w, h), _ = rect
        if w < 5 or h < 5:
            continue
        ratio = max(w, h) / max(1e-6, min(w, h))
        if ratio > 1.15:
            continue
        rectangularity = area / max(1.0, w * h)
        if rectangularity < 0.8:
            continue
        score = area * rectangularity
        if score > best_score:
            best_score = score
            best = {"contour": cnt, "rect": rect, "area": area,
                    "box": cv2.boxPoints(rect).astype(np.float32), "side_px": (w + h) / 2.0}
    return best


def find_reference_square(frame_bgr, reference_size_mm=50.0):
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    _, mask1 = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, mask2 = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    best = None
    best_mask = None
    for mask in (mask1, mask2):
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        cleaned = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel, iterations=1)
        cand = _find_square_from_mask(cleaned)
        if cand is None:
            continue
        if best is None or cand["area"] > best["area"]:
            best = cand
            best_mask = cleaned
    debug = frame_bgr.copy()
    if best is None:
        return {"ok": False, "reason": "reference_not_found",
                "mm_per_px": None, "mask": best_mask, "debug": debug}
    box = np.int32(np.round(best["box"]))
    cv2.polylines(debug, [box], True, (0, 255, 255), 2, cv2.LINE_AA)
    side_px = best["side_px"]
    mm_per_px = reference_size_mm / side_px
    cx, cy = best["rect"][0]
    label = f"REF {reference_size_mm:.0f}mm  {side_px:.1f}px  {mm_per_px:.4f}mm/px"
    cv2.putText(debug, label, (max(0, int(cx)-120), max(20, int(cy)-10)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2, cv2.LINE_AA)
    return {"ok": True, "mm_per_px": float(mm_per_px), "side_px": float(side_px),
            "rect": best["rect"], "box": best["box"], "mask": best_mask, "debug": debug}
