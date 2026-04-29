from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from .models import Detection


class ICategoryRule(ABC):
    @abstractmethod
    def is_match(self, det: Detection) -> bool:
        """Подходит ли детект под категорию (если нет — будет красным)."""
        raise NotImplementedError

    @abstractmethod
    def distance(self, det: Detection) -> float:
        """
        Метрика "насколько близко" (меньше = ближе).
        Используется, чтобы выбрать "лучшую" категорию.
        """
        raise NotImplementedError

    @abstractmethod
    def summary(self) -> str:
        """Короткая строка в UI."""
        raise NotImplementedError


@dataclass(frozen=True)
class BoltSizeRule(ICategoryRule):
    """
    Болт: привязка к номиналам length/width с допусками.
    distance = mean(|dL|, |dW|) как вы описали.
    """
    nominal_length_mm: float
    nominal_width_mm: float
    tol_length_mm: float
    tol_width_mm: float

    def is_match(self, det: Detection) -> bool:
        L = det.measurements.get("length_mm")
        W = det.measurements.get("width_mm")
        if L is None or W is None:
            return False
        return (abs(L - self.nominal_length_mm) <= self.tol_length_mm) and (abs(W - self.nominal_width_mm) <= self.tol_width_mm)

    def distance(self, det: Detection) -> float:
        L = det.measurements.get("length_mm")
        W = det.measurements.get("width_mm")
        if L is None or W is None:
            return float("inf")
        dL = abs(L - self.nominal_length_mm)
        dW = abs(W - self.nominal_width_mm)
        return (dL + dW) / 2.0

    def summary(self) -> str:
        return f"L={self.nominal_length_mm}±{self.tol_length_mm}, W={self.nominal_width_mm}±{self.tol_width_mm}"


@dataclass(frozen=True)
class StubAllOfClassRule(ICategoryRule):
    """Заглушка: категория = все объекты указанного класса (без типоразмера)."""
    class_name: str

    def is_match(self, det: Detection) -> bool:
        return det.class_name == self.class_name

    def distance(self, det: Detection) -> float:
        return 0.0

    def summary(self) -> str:
        return "Все объекты класса"


class RuleFactory:
    @staticmethod
    def build(rule_id: str, class_name: str, params: Dict[str, float]) -> ICategoryRule:
        if rule_id == "bolt_size":
            return BoltSizeRule(
                nominal_length_mm=float(params["nominal_length_mm"]),
                nominal_width_mm=float(params["nominal_width_mm"]),
                tol_length_mm=float(params.get("tol_length_mm", 0.5)),
                tol_width_mm=float(params.get("tol_width_mm", 0.5)),
            )
        if rule_id == "stub_all_class":
            return StubAllOfClassRule(class_name=class_name)

        raise ValueError(f"Unknown rule_id: {rule_id}")
