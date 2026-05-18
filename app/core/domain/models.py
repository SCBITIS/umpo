from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple

# (x, y) в пикселях
Point = Tuple[int, int]


@dataclass(frozen=True)
class Detection:
    """Один задетектированный объект на кадре."""
    id: str
    class_name: str          # "Bolt" | "Nut" | "Washer"
    points: Tuple[Point, Point, Point, Point]   # 4 угла OBB
    confidence: float
    measurements: Dict[str, float] = field(default_factory=dict)

    @staticmethod
    def new(class_name: str, points: List[Point], confidence: float = 1.0) -> "Detection":
        return Detection(
            id=str(uuid.uuid4()),
            class_name=class_name,
            points=(tuple(points[0]), tuple(points[1]), tuple(points[2]), tuple(points[3])),
            confidence=confidence,
            measurements={},
        )


@dataclass(frozen=True)
class Category:
    """
    Категория — правило подсчёта + визуальный цвет.
    rule_id: 'all_of_class' | 'bolt_size' | 'round_size'
    """
    id: str
    name: str
    class_name: str                      # "Bolt" | "Nut" | "Washer"
    color_bgr: Tuple[int, int, int]
    rule_id: str
    rule_params: Dict[str, float]
    enabled: bool = True                 # можно выключить не удаляя

    @staticmethod
    def new(
        name: str,
        class_name: str,
        color_bgr: Tuple[int, int, int],
        rule_id: str,
        rule_params: Dict[str, float],
        enabled: bool = True,
    ) -> "Category":
        return Category(
            id=str(uuid.uuid4()),
            name=name,
            class_name=class_name,
            color_bgr=color_bgr,
            rule_id=rule_id,
            rule_params=rule_params,
            enabled=enabled,
        )


@dataclass
class CategoryCounters:
    live_count: int = 0
    committed_total: int = 0


@dataclass(frozen=True)
class FrameResult:
    detections: List[Detection]
    # detection.id -> tuple of matching category ids (empty = uncategorized)
    matches: Dict[str, Tuple[str, ...]]
    live_counts: Dict[str, int]      # category_id -> count on this frame
    uncategorized_count: int
    image_key: str = ""              # timestamp или путь — для CommitService


@dataclass(frozen=True)
class CommitRecord:
    timestamp: datetime
    image_key: str
    snapshot_path: str               # путь к сохранённому снимку кадра
    deltas: Dict[str, int]           # category_id -> +N


@dataclass
class SessionState:
    """Всё изменяемое состояние сессии."""
    mm_per_px: float = 0.0           # 0.0 = не откалибровано
    size_debug_enabled: bool = False
    categories: List[Category] = field(default_factory=list)
    counters: Dict[str, CategoryCounters] = field(default_factory=dict)
    commit_history: List[CommitRecord] = field(default_factory=list)
    # сколько раз фиксировали конкретный image_key (для предупреждения)
    commits_by_key: Dict[str, int] = field(default_factory=dict)

    @property
    def is_calibrated(self) -> bool:
        return self.mm_per_px > 0.0

    def ensure_category(self, cat: Category) -> None:
        if cat.id not in self.counters:
            self.counters[cat.id] = CategoryCounters()

    def add_category(self, cat: Category) -> None:
        self.categories.append(cat)
        self.ensure_category(cat)

    def remove_category(self, cat_id: str) -> None:
        self.categories = [c for c in self.categories if c.id != cat_id]
        self.counters.pop(cat_id, None)
