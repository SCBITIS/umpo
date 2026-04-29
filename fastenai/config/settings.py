from dataclasses import dataclass, field
from pathlib import Path


def _default_model_path() -> str:
    package_root = Path(__file__).resolve().parents[1]
    return str(package_root / "models" / "yolov8x_obb_100ep_v3.pt")


@dataclass(frozen=True)
class AppSettings:
    model_path: str = field(default_factory=_default_model_path)   # положите свою .pt модель сюда (в .gitignore)
    pixel_ratio_mm_per_px: float = 0.14      # можно менять из UI
    conf_threshold: float = 0.25             # можно расширить настройками позже
