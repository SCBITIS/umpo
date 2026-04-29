from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import uuid


Point = Tuple[int, int]  # (x, y)


@dataclass(frozen=True)
class Detection:
    """
    Результат детекции одного объекта на кадре.
    points: 4 точки OBB (int), порядок как пришел от модели.
    measurements: заполняется сервисом измерений.
    """
    id: str
    class_name: str  # "Bolt" | "Nut" | "Washer"
    points: Tuple[Point, Point, Point, Point]
    confidence: float = 1.0
    measurements: Dict[str, float] = field(default_factory=dict)

    @staticmethod
    def new(class_name: str, points: List[Point], confidence: float = 1.0) -> "Detection":
        return Detection(
            id=str(uuid.uuid4()),
            class_name=class_name,
            points=(tuple(points[0]), tuple(points[1]), tuple(points[2]), tuple(points[3])),
            confidence=confidence,
            measurements={}
        )


@dataclass(frozen=True)
class Category:
    """
    Категория: правило + цвет + счетчики.
    rule_id: строка типа 'bolt_size' или 'stub_all_class'
    rule_params: параметры правила (например, nominal_length, tol_length, ...)
    """
    id: str
    name: str
    class_name: str              # "Bolt" | "Nut" | "Washer"
    color_bgr: Tuple[int, int, int]
    rule_id: str
    rule_params: Dict[str, float]

    @staticmethod
    def new(name: str, class_name: str, color_bgr: Tuple[int, int, int], rule_id: str, rule_params: Dict[str, float]) -> "Category":
        return Category(
            id=str(uuid.uuid4()),
            name=name,
            class_name=class_name,
            color_bgr=color_bgr,
            rule_id=rule_id,
            rule_params=rule_params
        )


@dataclass
class CategoryCounters:
    live_count: int = 0
    committed_total: int = 0


@dataclass(frozen=True)
class Match:
    detection_id: str
    category_ids: Tuple[str, ...]  # может быть 0..N (tie => обе категории)


@dataclass
class FrameResult:
    image_path: str
    detections: List[Detection]
    matches: Dict[str, Tuple[str, ...]]  # detection_id -> category_ids
    live_counts: Dict[str, int]          # category_id -> count
    uncategorized_count: int


@dataclass(frozen=True)
class CommitRecord:
    timestamp: datetime
    image_path: str
    deltas: Dict[str, int]               # category_id -> +N
    note: str = ""


@dataclass
class SessionState:
    pixel_ratio_mm_per_px: float
    categories: List[Category] = field(default_factory=list)

    # category_id -> counters
    counters: Dict[str, CategoryCounters] = field(default_factory=dict)

    # история фиксаций
    commit_history: List[CommitRecord] = field(default_factory=list)

    # для предупреждения: сколько раз фиксировали конкретный файл
    commits_by_image: Dict[str, int] = field(default_factory=dict)

    def ensure_category(self, category: Category) -> None:
        if category.id not in self.counters:
            self.counters[category.id] = CategoryCounters()
