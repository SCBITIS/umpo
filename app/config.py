from __future__ import annotations

import os
from dataclasses import dataclass, field


def _default_model_path() -> str:
    root = os.path.join(os.path.dirname(__file__), "..")
    return os.path.abspath(os.path.join(root, "yolov8x_obb_100ep_v3_tuned_20ep_v1.pt"))


@dataclass(frozen=True)
class AppConfig:
    model_path: str = field(default_factory=_default_model_path)
    conf_threshold: float = 0.25
    imgsz: int = 640          # 640 намного быстрее на CPU; для GPU можно поднять до 960/1280
    compute_device: str = "cpu"        # стартовый девайс; пользователь меняет в UI
    reference_size_mm: float = 50.0   # размер калибровочного квадрата
    camera_width: int = 1280  # дефолт для ноутбучной камеры; промышленная — поменять на 1920
    camera_height: int = 720
    snapshots_dir: str = "snapshots"
