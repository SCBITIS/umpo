from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional, Tuple


class IFrameSource(ABC):
    """
    Источник кадров. Сейчас — файлы изображений.
    Позже камера = другая реализация с тем же интерфейсом.
    """

    @abstractmethod
    def set_items(self, paths: List[str]) -> None:
        raise NotImplementedError

    @abstractmethod
    def add_items(self, paths: List[str]) -> None:
        raise NotImplementedError

    @abstractmethod
    def count(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def current_index(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def current_path(self) -> Optional[str]:
        raise NotImplementedError

    @abstractmethod
    def goto(self, index: int) -> None:
        raise NotImplementedError

    @abstractmethod
    def next(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def prev(self) -> None:
        raise NotImplementedError
