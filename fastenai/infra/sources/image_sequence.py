from __future__ import annotations

import os
from typing import List, Optional

from ...core.interfaces.frame_source import IFrameSource


def _is_image(path: str) -> bool:
    ext = os.path.splitext(path.lower())[1]
    return ext in (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp")


class ImageSequenceSource(IFrameSource):
    def __init__(self):
        self._paths: List[str] = []
        self._idx: int = -1

    def set_items(self, paths: List[str]) -> None:
        cleaned = [p for p in paths if os.path.isfile(p) and _is_image(p)]
        self._paths = cleaned
        self._idx = 0 if self._paths else -1

    def add_items(self, paths: List[str]) -> None:
        cleaned = [p for p in paths if os.path.isfile(p) and _is_image(p)]
        self._paths.extend(cleaned)
        # убираем дубликаты, сохраняя порядок
        seen = set()
        uniq = []
        for p in self._paths:
            if p not in seen:
                uniq.append(p)
                seen.add(p)
        self._paths = uniq
        if self._idx == -1 and self._paths:
            self._idx = 0

    def count(self) -> int:
        return len(self._paths)

    def current_index(self) -> int:
        return self._idx

    def current_path(self) -> Optional[str]:
        if self._idx < 0 or self._idx >= len(self._paths):
            return None
        return self._paths[self._idx]

    def goto(self, index: int) -> None:
        if not self._paths:
            self._idx = -1
            return
        self._idx = max(0, min(index, len(self._paths) - 1))

    def next(self) -> None:
        if not self._paths:
            self._idx = -1
            return
        self.goto(self._idx + 1)

    def prev(self) -> None:
        if not self._paths:
            self._idx = -1
            return
        self.goto(self._idx - 1)

    @staticmethod
    def list_images_in_folder(folder: str) -> List[str]:
        if not os.path.isdir(folder):
            return []
        items = []
        for name in sorted(os.listdir(folder)):
            p = os.path.join(folder, name)
            if os.path.isfile(p) and _is_image(p):
                items.append(p)
        return items
