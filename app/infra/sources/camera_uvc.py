from __future__ import annotations

from dataclasses import asdict, dataclass

import cv2


@dataclass
class CameraUvcSettings:
    auto_focus: bool = False
    manual_focus: int = 0
    auto_exposure: bool = False
    exposure_neg: int = 5
    contrast: int = 32
    brightness: int = 128
    monochrome: bool = True

    def clamped(self) -> CameraUvcSettings:
        return CameraUvcSettings(
            auto_focus=self.auto_focus,
            manual_focus=max(0, min(255, self.manual_focus)),
            auto_exposure=self.auto_exposure,
            exposure_neg=max(1, min(13, self.exposure_neg)),
            contrast=max(0, min(255, self.contrast)),
            brightness=max(0, min(255, self.brightness)),
            monochrome=self.monochrome,
        )

    def to_dict(self) -> dict:
        return asdict(self.clamped())

    @classmethod
    def from_dict(cls, data: dict) -> CameraUvcSettings:
        if not data:
            return cls()
        return cls(
            auto_focus=bool(data.get("auto_focus", False)),
            manual_focus=int(data.get("manual_focus", 0)),
            auto_exposure=bool(data.get("auto_exposure", False)),
            exposure_neg=int(data.get("exposure_neg", 5)),
            contrast=int(data.get("contrast", 32)),
            brightness=int(data.get("brightness", 128)),
            monochrome=bool(data.get("monochrome", True)),
        ).clamped()


def apply_uvc(cap: cv2.VideoCapture, settings: CameraUvcSettings) -> None:
    """Apply UVC properties (DirectShow / Windows UVC quirks)."""
    s = settings.clamped()

    cap.set(cv2.CAP_PROP_AUTOFOCUS, 1.0 if s.auto_focus else 0.0)
    if not s.auto_focus:
        cap.set(cv2.CAP_PROP_FOCUS, float(s.manual_focus))

    if s.auto_exposure:
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
    else:
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
        cap.set(cv2.CAP_PROP_EXPOSURE, float(-s.exposure_neg))

    cap.set(cv2.CAP_PROP_CONTRAST, float(s.contrast))
    cap.set(cv2.CAP_PROP_BRIGHTNESS, float(s.brightness))
