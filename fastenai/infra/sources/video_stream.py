"""
Реализация источников видеопотока
"""

from __future__ import annotations

from typing import Optional, List
import cv2
import numpy as np
from ...core.interfaces.frame_source import IFrameSource


class VideoStreamSource(IFrameSource):
    """Базовый класс для источников видео стрима"""
    
    def __init__(self, camera_index: int = 0):
        self._camera_index = camera_index
        self._running = False
        self._paths: list[str] = []
        self._idx: int = -1
    
    def start(self):
        """Запустить стрим"""
        self._running = True
    
    def stop(self):
        """Остановить стрим"""
        self._running = False
    
    def is_running(self) -> bool:
        """Проверить, работает ли стрим"""
        return self._running
    
    def get_frame(self) -> Optional[np.ndarray]:
        """Получить кадр"""
        return None
    
    # Реализация IFrameSource (для совместимости)
    def set_items(self, paths: list[str]) -> None:
        self._paths = paths
        self._idx = 0 if paths else -1
    
    def add_items(self, paths: list[str]) -> None:
        self._paths.extend(paths)
        if self._idx == -1 and self._paths:
            self._idx = 0
    
    def count(self) -> int:
        return len(self._paths)
    
    def current_index(self) -> int:
        return self._idx
    
    def current_path(self) -> Optional[str]:
        if 0 <= self._idx < len(self._paths):
            return self._paths[self._idx]
        return None
    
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


class CameraSource(VideoStreamSource):
    """Источник кадров из камеры через cv2.VideoCapture"""
    
    def __init__(self, camera_index: int = 0):
        super().__init__(camera_index)
        self._cap: Optional[cv2.VideoCapture] = None
    
    def start(self):
        """Запустить захват с камеры"""
        if self._cap is not None:
            return  # Уже запущена
        
        self._cap = cv2.VideoCapture(self._camera_index)
        if not self._cap.isOpened():
            raise ConnectionError(f"Не удалось открыть камеру с индексом {self._camera_index}")
        
        self._running = True
    
    def stop(self):
        """Остановить захват и освободить ресурсы"""
        self._running = False
        if self._cap is not None:
            self._cap.release()
            self._cap = None
    
    def is_running(self) -> bool:
        """Проверить, работает ли камера"""
        return self._running and self._cap is not None and self._cap.isOpened()
    
    def get_frame(self) -> Optional[np.ndarray]:
        """Получить кадр с камеры"""
        if not self.is_running():
            return None
        
        success, frame = self._cap.read()
        if not success or frame is None:
            return None
        
        return frame
    
    @staticmethod
    def list_available_cameras(max_check: int = 10) -> List[int]:
        """
        Получить список доступных камер
        
        Args:
            max_check: Максимальное количество камер для проверки
            
        Returns:
            Список индексов доступных камер
        """
        import warnings
        import logging
        
        # Временно подавляем предупреждения и ошибки OpenCV о камерах
        original_level = logging.getLogger().level
        logging.getLogger().setLevel(logging.CRITICAL)
        
        available = []
        for i in range(max_check):
            cap = None
            try:
                cap = cv2.VideoCapture(i)
                if cap.isOpened():
                    # Попытка прочитать кадр для подтверждения работоспособности
                    success, _ = cap.read()
                    if success:
                        available.append(i)
            except Exception:
                # Игнорируем исключения при проверке камер
                pass
            finally:
                # Всегда освобождаем ресурсы
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
        
        # Восстанавливаем уровень логирования
        logging.getLogger().setLevel(original_level)
        
        return available
