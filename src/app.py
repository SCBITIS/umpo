import argparse
import cv2

from detector import load_model, run_obb_detection
from measure import (
    measure_bolt_from_detection,
    measure_round_object_from_detection,
    measure_washer_from_detection,
    find_reference_square,
    convert_methods_to_mm,
    convert_round_to_mm,
)
from viewer import (
    ViewState,
    make_mouse_callback,
    get_crop_rect,
    draw_detections_with_measurements,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=str, default="../yolov8x_obb_100ep_v3_tuned_20ep_v1.pt")
    parser.add_argument("--camera", type=int, default=2)
    parser.add_argument("--conf", type=float, default=0.5)
    parser.add_argument("--imgsz", type=int, default=960)
    parser.add_argument("--width", type=int, default=3840)
    parser.add_argument("--height", type=int, default=2160)
    parser.add_argument("--device", type=str, default=None)
    parser.add_argument("--reference-size-mm", type=float, default=50.0)
    args = parser.parse_args()

    model = load_model(args.model)

    cap = cv2.VideoCapture(args.camera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)

    if not cap.isOpened():
        raise RuntimeError("Не удалось открыть камеру")

    window_name = "Fasten Realtime"
    washer_debug_window = "Washer Debug"
    nut_debug_window = "Nut Debug"

    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 1280, 720)

    cv2.namedWindow(washer_debug_window, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(washer_debug_window, 500, 500)

    cv2.namedWindow(nut_debug_window, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(nut_debug_window, 500, 500)

    state = ViewState()
    shared = {"frame_w": 0, "frame_h": 0, "win_w": args.width, "win_h": args.height}
    make_mouse_callback(window_name, state, shared)

    bolt_class_id = None
    nut_class_id = None
    washer_class_id = None

    for k, v in model.names.items():
        name = str(v).lower()

        if name == "bolt":
            bolt_class_id = int(k)
        elif name == "nut":
            nut_class_id = int(k)
        elif name == "washer":
            washer_class_id = int(k)

    last_washer_debug = None
    last_nut_debug = None

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        frame_h, frame_w = frame.shape[:2]
        shared["frame_w"] = frame_w
        shared["frame_h"] = frame_h

        try:
            _, _, win_w, win_h = cv2.getWindowImageRect(window_name)
            if win_w > 0 and win_h > 0:
                shared["win_w"] = win_w
                shared["win_h"] = win_h
        except Exception:
            pass

        x1, y1, x2, y2 = get_crop_rect(state, frame_w, frame_h)
        cropped = frame[y1:y2, x1:x2]

        if cropped.size == 0:
            continue

        ref = find_reference_square(cropped, reference_size_mm=args.reference_size_mm)
        mm_per_px = ref["mm_per_px"] if ref["ok"] else None

        detections = run_obb_detection(
            model=model,
            image=cropped,
            conf=args.conf,
            imgsz=args.imgsz,
            device=args.device,
        )

        for det in detections:
            cls_id = det["cls_id"]

            if cls_id == bolt_class_id:
                meas = measure_bolt_from_detection(cropped, det["pts"])
                meas = convert_methods_to_mm(meas, mm_per_px)
                det["measurement"] = meas["methods"].get("obb")

            elif cls_id == washer_class_id:
                meas = measure_washer_from_detection(cropped, det["pts"])
                meas = convert_round_to_mm(meas, mm_per_px)
                det["measurement"] = meas
                last_washer_debug = meas.get("debug")


            elif cls_id == nut_class_id:
                meas = measure_round_object_from_detection(cropped, det["pts"])
                meas = convert_round_to_mm(meas, mm_per_px)
                det["measurement"] = meas
                last_nut_debug = meas.get("debug")

        display = cv2.resize(
            cropped,
            (shared["win_w"], shared["win_h"]),
            interpolation=cv2.INTER_LINEAR
        )

        scale_x = shared["win_w"] / cropped.shape[1]
        scale_y = shared["win_h"] / cropped.shape[0]

        display_detections = []
        for det in detections:
            d = det.copy()
            d["pts"] = d["pts"].copy()
            d["pts"][:, 0] *= scale_x
            d["pts"][:, 1] *= scale_y
            display_detections.append(d)

        display = draw_detections_with_measurements(display, display_detections, model.names)

        if ref["ok"]:
            box = ref["box"].copy()
            box[:, 0] *= scale_x
            box[:, 1] *= scale_y
            box = box.astype(int).reshape((-1, 1, 2))

            cv2.polylines(display, [box], True, (0, 255, 255), 2, cv2.LINE_AA)
            cv2.putText(
                display,
                f"mm/px={mm_per_px:.4f}",
                (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 255),
                2,
                cv2.LINE_AA,
            )

        cv2.imshow(window_name, display)

        if last_washer_debug is not None:
            cv2.imshow(washer_debug_window, last_washer_debug)
        if last_nut_debug is not None:
            cv2.imshow(nut_debug_window, last_nut_debug)

        key = cv2.waitKey(1) & 0xFF
        if key in (27, ord("q"), ord("Q")):
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()