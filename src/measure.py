import cv2
import numpy as np

from utils import order_quad_points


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

    dst = np.array([
        [pad, pad],
        [out_w - 1 - pad, pad],
        [out_w - 1 - pad, out_h - 1 - pad],
        [pad, out_h - 1 - pad]
    ], dtype=np.float32)

    M = cv2.getPerspectiveTransform(pts, dst)
    roi = cv2.warpPerspective(image, M, (out_w, out_h))

    return roi


def _quad_side_lengths(quad_pts):
    pts = np.array(order_quad_points(quad_pts), dtype=np.float32)

    top = np.linalg.norm(pts[1] - pts[0])
    right = np.linalg.norm(pts[2] - pts[1])
    bottom = np.linalg.norm(pts[2] - pts[3])
    left = np.linalg.norm(pts[3] - pts[0])

    side_a = (top + bottom) / 2.0
    side_b = (left + right) / 2.0

    return float(max(side_a, side_b)), float(min(side_a, side_b))


def detect_circles(gray):
    gray_blur = cv2.GaussianBlur(gray, (5, 5), 1.5)

    circles = cv2.HoughCircles(
        gray_blur,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=gray.shape[0] // 4,
        param1=120,
        param2=30,
        minRadius=5,
        maxRadius=0
    )

    if circles is None:
        return []

    circles = np.squeeze(circles, axis=0)
    return circles


def select_best_circles(circles, roi_shape):
    if len(circles) == 0:
        return None, None

    h, w = roi_shape[:2]
    cx_ref = w / 2
    cy_ref = h / 2

    # сортируем по радиусу
    circles = sorted(circles, key=lambda c: c[2], reverse=True)

    outer = None
    inner = None

    for c in circles:
        x, y, r = c
        dist = np.hypot(x - cx_ref, y - cy_ref)

        # центр должен быть близко к центру ROI
        if dist < min(w, h) * 0.2:
            if outer is None:
                outer = c
            else:
                inner = c
                break

    return outer, inner


def measure_round_object_from_detection(frame_bgr, quad_pts, debug=False):
    roi = crop_rotated_roi_by_obb(frame_bgr, quad_pts, pad=20)

    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)

    circles = detect_circles(gray)
    outer, inner = select_best_circles(circles, roi.shape)

    result = {
        "ok": False,
        "roi": roi,
        "debug": None,
        "methods": {}
    }

    dbg = roi.copy()

    # рисуем все найденные круги
    for c in circles:
        x, y, r = c
        cv2.circle(dbg, (int(x), int(y)), int(r), (255, 0, 0), 1)

    if outer is not None:
        x, y, r = outer
        cv2.circle(dbg, (int(x), int(y)), int(r), (0, 255, 0), 2)

        result["methods"]["outer"] = {
            "ok": True,
            "diameter_px": 2 * r
        }

    if inner is not None:
        x, y, r = inner
        cv2.circle(dbg, (int(x), int(y)), int(r), (0, 0, 255), 2)

        result["methods"]["inner"] = {
            "ok": True,
            "diameter_px": 2 * r
        }

    if outer is not None:
        result["ok"] = True

    result["debug"] = dbg

    return result


def convert_round_to_mm(meas, mm_per_px):
    if not meas or not meas.get("ok") or mm_per_px is None:
        return meas

    for k, v in meas["methods"].items():
        if v.get("ok"):
            v["diameter_mm"] = v["diameter_px"] * mm_per_px

    return meas


def _quad_side_lengths(quad_pts):
    pts = np.array(order_quad_points(quad_pts), dtype=np.float32)

    top = np.linalg.norm(pts[1] - pts[0])
    right = np.linalg.norm(pts[2] - pts[1])
    bottom = np.linalg.norm(pts[2] - pts[3])
    left = np.linalg.norm(pts[3] - pts[0])

    side_a = (top + bottom) / 2.0
    side_b = (left + right) / 2.0

    length_px = max(side_a, side_b)
    width_px = min(side_a, side_b)

    return float(length_px), float(width_px)


def binarize_bolt_roi(roi_bgr):
    gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)

    _, mask = cv2.threshold(
        gray, 0, 255,
        cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )

    white_ratio = np.count_nonzero(mask) / mask.size
    if white_ratio > 0.65:
        _, mask = cv2.threshold(
            gray, 0, 255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )

    kernel1 = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    kernel2 = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))

    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel1, iterations=1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel2, iterations=1)

    return gray, mask


def contour_center(cnt):
    m = cv2.moments(cnt)
    if abs(m["m00"]) < 1e-6:
        return None
    return (m["m10"] / m["m00"], m["m01"] / m["m00"])


def select_main_contour(mask, min_area=150):
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    h, w = mask.shape[:2]
    cx0 = w / 2.0
    cy0 = h / 2.0

    best_cnt = None
    best_score = -1e18

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < min_area:
            continue

        center = contour_center(cnt)
        if center is None:
            continue

        cx, cy = center
        dist2 = (cx - cx0) ** 2 + (cy - cy0) ** 2

        # Небольшой штраф за удалённость от центра ROI
        score = area - 0.05 * dist2

        if score > best_score:
            best_score = score
            best_cnt = cnt

    return best_cnt


def _measure_from_bbox(cnt):
    x, y, w, h = cv2.boundingRect(cnt)
    length_px = float(max(w, h))
    width_px = float(min(w, h))
    return {
        "ok": True,
        "length_px": length_px,
        "width_px": width_px,
        "bbox_xywh": (int(x), int(y), int(w), int(h)),
    }


def _measure_from_minrect(cnt):
    rect = cv2.minAreaRect(cnt)
    (cx, cy), (w, h), angle = rect
    length_px = float(max(w, h))
    width_px = float(min(w, h))
    box = cv2.boxPoints(rect).astype(np.float32)
    return {
        "ok": True,
        "length_px": length_px,
        "width_px": width_px,
        "center": (float(cx), float(cy)),
        "angle": float(angle),
        "box": box,
    }


def _measure_from_projection(mask, cnt):
    obj_mask = np.zeros_like(mask)
    cv2.drawContours(obj_mask, [cnt], -1, 255, thickness=-1)

    rows = np.where(np.any(obj_mask > 0, axis=1))[0]
    cols = np.where(np.any(obj_mask > 0, axis=0))[0]

    if len(rows) == 0 or len(cols) == 0:
        return {"ok": False, "reason": "empty_projection"}

    h_span = float(rows[-1] - rows[0] + 1)
    w_span = float(cols[-1] - cols[0] + 1)

    length_px = max(h_span, w_span)
    width_px = min(h_span, w_span)

    return {
        "ok": True,
        "length_px": length_px,
        "width_px": width_px,
        "row_span": (int(rows[0]), int(rows[-1])),
        "col_span": (int(cols[0]), int(cols[-1])),
    }


def _measure_from_ellipse(cnt):
    if len(cnt) < 5:
        return {"ok": False, "reason": "not_enough_points"}

    ellipse = cv2.fitEllipse(cnt)
    (cx, cy), (ma, Mi), angle = ellipse

    length_px = float(max(ma, Mi))
    width_px = float(min(ma, Mi))

    return {
        "ok": True,
        "length_px": length_px,
        "width_px": width_px,
        "center": (float(cx), float(cy)),
        "angle": float(angle),
    }


def measure_bolt_from_roi(roi_bgr, min_area=150):
    gray, mask = binarize_bolt_roi(roi_bgr)
    cnt = select_main_contour(mask, min_area=min_area)

    if cnt is None:
        return {
            "ok": False,
            "reason": "no_contour",
            "gray": gray,
            "mask": mask,
            "debug": roi_bgr.copy(),
            "methods": {},
        }

    area = cv2.contourArea(cnt)
    if area < min_area:
        return {
            "ok": False,
            "reason": "small_contour",
            "gray": gray,
            "mask": mask,
            "debug": roi_bgr.copy(),
            "methods": {},
        }

    methods = {
        "bbox": _measure_from_bbox(cnt),
        "minrect": _measure_from_minrect(cnt),
        "projection": _measure_from_projection(mask, cnt),
        "ellipse": _measure_from_ellipse(cnt),
    }

    debug = roi_bgr.copy()

    cv2.drawContours(debug, [cnt], -1, (0, 255, 0), 1)

    bbox_m = methods["bbox"]
    if bbox_m["ok"]:
        x, y, w, h = bbox_m["bbox_xywh"]
        cv2.rectangle(debug, (x, y), (x + w, y + h), (255, 180, 0), 1, cv2.LINE_AA)

    minrect_m = methods["minrect"]
    if minrect_m["ok"]:
        box = np.int32(np.round(minrect_m["box"]))
        cv2.polylines(debug, [box], True, (0, 0, 255), 2, cv2.LINE_AA)

    return {
        "ok": True,
        "gray": gray,
        "mask": mask,
        "debug": debug,
        "methods": methods,
    }


def measure_bolt_from_detection(frame_bgr, quad_pts):
    length_px, width_px = _quad_side_lengths(quad_pts)

    return {
        "ok": True,
        "methods": {
            "obb": {
                "ok": True,
                "length_px": length_px,
                "width_px": width_px,
            }
        }
    }


def point_in_rotated_rect(point_xy, rect):
    (cx, cy), (w, h), angle = rect
    if w <= 0 or h <= 0:
        return False

    px, py = point_xy
    theta = np.deg2rad(angle)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)

    dx = px - cx
    dy = py - cy

    local_x = dx * cos_t + dy * sin_t
    local_y = -dx * sin_t + dy * cos_t

    return abs(local_x) <= w / 2.0 and abs(local_y) <= h / 2.0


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
            best = {
                "contour": cnt,
                "rect": rect,
                "area": area,
                "box": cv2.boxPoints(rect).astype(np.float32),
                "side_px": (w + h) / 2.0,
            }

    return best


def find_reference_square(frame_bgr, reference_size_mm=50.0):
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)

    variants = []
    _, mask1 = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, mask2 = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    variants.append(mask1)
    variants.append(mask2)

    best = None
    best_mask = None

    for mask in variants:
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
        return {
            "ok": False,
            "reason": "reference_not_found",
            "mm_per_px": None,
            "mask": best_mask,
            "debug": debug,
        }

    box = np.int32(np.round(best["box"]))
    cv2.polylines(debug, [box], True, (0, 255, 255), 2, cv2.LINE_AA)

    side_px = best["side_px"]
    mm_per_px = reference_size_mm / side_px

    cx, cy = best["rect"][0]
    label = f"REF 50mm, side={side_px:.1f}px, mm/px={mm_per_px:.4f}"
    cv2.putText(
        debug,
        label,
        (max(0, int(cx) - 120), max(20, int(cy) - 10)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (0, 255, 255),
        2,
        cv2.LINE_AA,
    )

    return {
        "ok": True,
        "mm_per_px": float(mm_per_px),
        "side_px": float(side_px),
        "rect": best["rect"],
        "box": best["box"],
        "mask": best_mask,
        "debug": debug,
    }


def convert_methods_to_mm(meas, mm_per_px):
    if meas is None or mm_per_px is None:
        return meas

    for _, m in meas.get("methods", {}).items():
        if not m.get("ok", False):
            continue

        if "length_px" in m:
            m["length_mm"] = m["length_px"] * mm_per_px
        if "width_px" in m:
            m["width_mm"] = m["width_px"] * mm_per_px

    return meas

def measurement_stats_mm(measurements):
    valid = [
        m for m in measurements
        if m is not None and m.get("ok", False)
        and ("length_mm" in m) and ("width_mm" in m)
    ]

    if not valid:
        return None

    lengths = np.array([m["length_mm"] for m in valid], dtype=np.float64)
    widths = np.array([m["width_mm"] for m in valid], dtype=np.float64)

    return {
        "count": len(valid),
        "length_mean_mm": float(np.mean(lengths)),
        "length_std_mm": float(np.std(lengths, ddof=0)),
        "width_mean_mm": float(np.mean(widths)),
        "width_std_mm": float(np.std(widths, ddof=0)),
    }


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
        d = (a + b) / 2.0
        r = d / 2.0

    return float(x), float(y), float(r)


def _detect_inner_hough(gray, outer_circle):
    if outer_circle is None:
        return None

    ox, oy, outer_r = outer_circle

    blur = cv2.GaussianBlur(gray, (5, 5), 1.5)

    min_r = max(4, int(outer_r * 0.18))
    max_r = max(min_r + 2, int(outer_r * 0.70))

    circles = cv2.HoughCircles(
        blur,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=10,
        param1=120,
        param2=18,
        minRadius=min_r,
        maxRadius=max_r,
    )

    if circles is None:
        return None

    circles = np.squeeze(circles, axis=0)

    best = None
    best_score = 1e18

    for x, y, r in circles:
        center_dist = np.hypot(x - ox, y - oy)

        # внутреннее отверстие должно быть почти концентрично внешнему кругу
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

    # Светлая шайба на тёмном фоне
    _, bright_mask = cv2.threshold(
        gray_blur,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    kernel3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    kernel5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    bright_mask = cv2.morphologyEx(bright_mask, cv2.MORPH_OPEN, kernel3, iterations=1)
    bright_mask = cv2.morphologyEx(bright_mask, cv2.MORPH_CLOSE, kernel5, iterations=2)

    outer_cnt = _find_largest_centered_contour(bright_mask, min_area=150)
    outer_circle = _circle_from_contour(outer_cnt)

    result = {
        "ok": False,
        "roi": roi,
        "debug": roi.copy(),
        "methods": {}
    }

    dbg = roi.copy()

    if outer_circle is None:
        result["debug"] = dbg
        return result

    ox, oy, outer_r = outer_circle

    result["methods"]["outer"] = {
        "ok": True,
        "diameter_px": outer_r * 2.0,
        "radius_px": outer_r,
    }

    # Ищем внутреннее отверстие как тёмную центральную область
    dark_mask = cv2.bitwise_not(bright_mask)

    circle_mask = np.zeros_like(dark_mask)
    cv2.circle(circle_mask, (int(ox), int(oy)), int(outer_r * 0.80), 255, -1)

    dark_mask = cv2.bitwise_and(dark_mask, circle_mask)
    dark_mask = cv2.morphologyEx(dark_mask, cv2.MORPH_OPEN, kernel3, iterations=1)
    dark_mask = cv2.morphologyEx(dark_mask, cv2.MORPH_CLOSE, kernel5, iterations=1)

    hole_cnt = _find_largest_centered_contour(dark_mask, min_area=40)
    inner_circle = _circle_from_contour(hole_cnt)

    # fallback через Hough, если контур отверстия плохой
    if inner_circle is None:
        inner_circle = _detect_inner_hough(gray, outer_circle)

    if inner_circle is not None:
        ix, iy, inner_r = inner_circle

        center_dist = np.hypot(ix - ox, iy - oy)

        if center_dist <= outer_r * 0.25 and inner_r < outer_r * 0.85:
            result["methods"]["inner"] = {
                "ok": True,
                "diameter_px": inner_r * 2.0,
                "radius_px": inner_r,
            }

    # debug
    cv2.circle(dbg, (int(ox), int(oy)), int(outer_r), (0, 255, 0), 2)

    if "inner" in result["methods"]:
        inner_r = result["methods"]["inner"]["radius_px"]
        ix, iy, _ = inner_circle
        cv2.circle(dbg, (int(ix), int(iy)), int(inner_r), (0, 0, 255), 2)

    result["ok"] = True
    result["debug"] = dbg
    result["bright_mask"] = bright_mask
    result["dark_mask"] = dark_mask

    return result


def point_in_rotated_rect(point_xy, rect):
    (cx, cy), (w, h), angle = rect
    if w <= 0 or h <= 0:
        return False

    px, py = point_xy
    theta = np.deg2rad(angle)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)

    dx = px - cx
    dy = py - cy

    local_x = dx * cos_t + dy * sin_t
    local_y = -dx * sin_t + dy * cos_t

    return abs(local_x) <= w / 2.0 and abs(local_y) <= h / 2.0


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
            best = {
                "contour": cnt,
                "rect": rect,
                "area": area,
                "box": cv2.boxPoints(rect).astype(np.float32),
                "side_px": (w + h) / 2.0,
            }

    return best


def find_reference_square(frame_bgr, reference_size_mm=50.0):
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)

    variants = []

    _, mask1 = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, mask2 = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    variants.append(mask1)
    variants.append(mask2)

    best = None
    best_mask = None

    for mask in variants:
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
        return {
            "ok": False,
            "reason": "reference_not_found",
            "mm_per_px": None,
            "mask": best_mask,
            "debug": debug,
        }

    box = np.int32(np.round(best["box"]))
    cv2.polylines(debug, [box], True, (0, 255, 255), 2, cv2.LINE_AA)

    side_px = best["side_px"]
    mm_per_px = reference_size_mm / side_px

    return {
        "ok": True,
        "mm_per_px": float(mm_per_px),
        "side_px": float(side_px),
        "rect": best["rect"],
        "box": best["box"],
        "mask": best_mask,
        "debug": debug,
    }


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