import numpy as np
from ultralytics import YOLO


def load_model(model_path: str):
    return YOLO(model_path)


def run_obb_detection(model, image, conf=0.25, imgsz=1920, device=None):
    results = model.predict(
        source=image,
        conf=conf,
        imgsz=imgsz,
        device=device,
        verbose=False,
    )

    detections = []
    if not results:
        return detections

    result = results[0]
    if result.obb is None or result.obb.xyxyxyxy is None or len(result.obb.xyxyxyxy) == 0:
        return detections

    xyxyxyxy = result.obb.xyxyxyxy.cpu().numpy()
    confs = result.obb.conf.cpu().numpy()
    clss = result.obb.cls.cpu().numpy().astype(int)

    for pts, conf_score, cls_id in zip(xyxyxyxy, confs, clss):
        detections.append({
            "pts": pts.astype(np.float32),
            "conf": float(conf_score),
            "cls_id": int(cls_id),
            "measurement": None,
        })

    return detections