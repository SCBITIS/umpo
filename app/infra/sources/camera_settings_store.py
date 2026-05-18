from __future__ import annotations

import json
import os
from pathlib import Path

from .camera_uvc import CameraUvcSettings


def _settings_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        base = Path(appdata) / "FastenAI" / "cameras"
    else:
        base = Path.home() / ".fastenai" / "cameras"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _path_for_index(camera_index: int) -> Path:
    return _settings_dir() / f"{camera_index}.json"


def load(camera_index: int) -> CameraUvcSettings:
    path = _path_for_index(camera_index)
    if not path.is_file():
        return CameraUvcSettings()
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return CameraUvcSettings.from_dict(data)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return CameraUvcSettings()


def save(camera_index: int, settings: CameraUvcSettings) -> None:
    path = _path_for_index(camera_index)
    with path.open("w", encoding="utf-8") as f:
        json.dump(settings.clamped().to_dict(), f, indent=2)
