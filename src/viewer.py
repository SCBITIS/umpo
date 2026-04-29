from dataclasses import dataclass
import cv2
import numpy as np

from utils import clamp


@dataclass
class ViewState:
    zoom: float = 1.0
    min_zoom: float = 1.0
    max_zoom: float = 8.0
    offset_x: float = 0.0
    offset_y: float = 0.0
    dragging: bool = False
    last_mouse_x: int = 0
    last_mouse_y: int = 0


CLASS_COLORS = [
    (80, 180, 255),
    (80, 255, 120),
    (255, 170, 80),
    (180, 80, 255),
    (255, 80, 120),
    (120, 255, 255),
    (255, 255, 120),
    (180, 180, 255),
]


def get_crop_rect(state: ViewState, frame_w: int, frame_h: int):
    crop_w = frame_w / state.zoom
    crop_h = frame_h / state.zoom

    x1 = int(round(state.offset_x))
    y1 = int(round(state.offset_y))
    x2 = int(round(state.offset_x + crop_w))
    y2 = int(round(state.offset_y + crop_h))

    x1 = clamp(x1, 0, frame_w - 1)
    y1 = clamp(y1, 0, frame_h - 1)
    x2 = clamp(x2, x1 + 1, frame_w)
    y2 = clamp(y2, y1 + 1, frame_h)

    return x1, y1, x2, y2


def make_mouse_callback(window_name, state: ViewState, shared):
    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            state.dragging = True
            state.last_mouse_x = x
            state.last_mouse_y = y

        elif event == cv2.EVENT_LBUTTONUP:
            state.dragging = False

        elif event == cv2.EVENT_MOUSEMOVE and state.dragging:
            dx = x - state.last_mouse_x
            dy = y - state.last_mouse_y
            state.offset_x -= dx
            state.offset_y -= dy
            state.last_mouse_x = x
            state.last_mouse_y = y

    cv2.setMouseCallback(window_name, on_mouse)


def draw_text_box(image, text, x, y, color):
    (tw, th), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
    tx = max(0, x)
    ty = max(th + 4, y)

    cv2.rectangle(image, (tx, ty - th - 4), (tx + tw + 4, ty + baseline), color, -1)
    cv2.putText(
        image,
        text,
        (tx + 2, ty - 2),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (20, 20, 20),
        1,
        cv2.LINE_AA,
    )


def draw_detections_with_measurements(image: np.ndarray, detections, names):
    for det in detections:
        pts = det["pts"]
        conf = det["conf"]
        cls_id = det["cls_id"]
        meas = det.get("measurement")

        color = CLASS_COLORS[cls_id % len(CLASS_COLORS)]

        pts_i = np.round(pts).astype(np.int32).reshape((-1, 1, 2))
        cv2.polylines(image, [pts_i], True, color, 1, cv2.LINE_AA)

        x_min = int(np.min(pts[:, 0]))
        y_min = int(np.min(pts[:, 1]))

        label = f'{names.get(cls_id, str(cls_id))} {conf:.2f}'
        draw_text_box(image, label, x_min, y_min - 4, color)

        if meas is None or not meas.get("ok", False):
            continue

        # ===== BOLT =====
        if "length_mm" in meas and "width_mm" in meas:
            txt = f'L={meas["length_mm"]:.2f}mm W={meas["width_mm"]:.2f}mm'
            draw_text_box(image, txt, x_min, y_min + 18, color)

        # ===== NUT / WASHER =====
        elif "methods" in meas:
            outer = meas["methods"].get("outer")
            inner = meas["methods"].get("inner")

            if outer and outer.get("ok") and "diameter_mm" in outer:
                txt = f'Dout={outer["diameter_mm"]:.2f}mm'
                draw_text_box(image, txt, x_min, y_min + 18, color)

            if inner and inner.get("ok") and "diameter_mm" in inner:
                txt = f'Din={inner["diameter_mm"]:.2f}mm'
                draw_text_box(image, txt, x_min, y_min + 40, color)

    return image