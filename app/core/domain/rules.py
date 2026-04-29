from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict

from .models import Detection


class ICategoryRule(ABC):
    @abstractmethod
    def is_match(self, det: Detection) -> bool:
        """True если объект подходит под правило."""

    @abstractmethod
    def distance(self, det: Detection) -> float:
        """Метрика близости (меньше = ближе). Используется при нескольких категориях."""

    @abstractmethod
    def summary(self) -> str:
        """Краткое описание для UI."""


@dataclass(frozen=True)
class AllOfClassRule(ICategoryRule):
    """Режим 1: считать все объекты указанного класса без фильтрации по размеру."""
    class_name: str

    def is_match(self, det: Detection) -> bool:
        return det.class_name == self.class_name

    def distance(self, det: Detection) -> float:
        return 0.0

    def summary(self) -> str:
        return "Все объекты класса"


@dataclass(frozen=True)
class BoltSizeRule(ICategoryRule):
    """
    Режим 2 для болта: фильтрация по длине и ширине OBB.
    Измерения берутся из detection.measurements: length_mm, width_mm.
    """
    nominal_length_mm: float
    nominal_width_mm: float
    tol_length_mm: float
    tol_width_mm: float

    def is_match(self, det: Detection) -> bool:
        if det.class_name != "Bolt":
            return False
        L = det.measurements.get("length_mm")
        W = det.measurements.get("width_mm")
        if L is None or W is None:
            return False
        return (
            abs(L - self.nominal_length_mm) <= self.tol_length_mm
            and abs(W - self.nominal_width_mm) <= self.tol_width_mm
        )

    def distance(self, det: Detection) -> float:
        L = det.measurements.get("length_mm")
        W = det.measurements.get("width_mm")
        if L is None or W is None:
            return float("inf")
        return (abs(L - self.nominal_length_mm) + abs(W - self.nominal_width_mm)) / 2.0

    def summary(self) -> str:
        return (
            f"L={self.nominal_length_mm}±{self.tol_length_mm}, "
            f"W={self.nominal_width_mm}±{self.tol_width_mm} мм"
        )


@dataclass(frozen=True)
class RoundSizeRule(ICategoryRule):
    """
    Режим 2 для гайки/шайбы: фильтрация по внешнему и внутреннему диаметру.
    Измерения берутся из detection.measurements: outer_diameter_mm, inner_diameter_mm.
    Если inner_diameter_mm отсутствует — проверяем только внешний диаметр.
    """
    class_name: str          # "Nut" | "Washer"
    nominal_outer_mm: float
    nominal_inner_mm: float
    tol_outer_mm: float
    tol_inner_mm: float

    def is_match(self, det: Detection) -> bool:
        if det.class_name != self.class_name:
            return False
        outer = det.measurements.get("outer_diameter_mm")
        if outer is None:
            return False
        if abs(outer - self.nominal_outer_mm) > self.tol_outer_mm:
            return False
        inner = det.measurements.get("inner_diameter_mm")
        if inner is not None:
            if abs(inner - self.nominal_inner_mm) > self.tol_inner_mm:
                return False
        return True

    def distance(self, det: Detection) -> float:
        outer = det.measurements.get("outer_diameter_mm")
        if outer is None:
            return float("inf")
        d_outer = abs(outer - self.nominal_outer_mm)
        inner = det.measurements.get("inner_diameter_mm")
        if inner is not None:
            return (d_outer + abs(inner - self.nominal_inner_mm)) / 2.0
        return d_outer

    def summary(self) -> str:
        return (
            f"D_out={self.nominal_outer_mm}±{self.tol_outer_mm}, "
            f"D_in={self.nominal_inner_mm}±{self.tol_inner_mm} мм"
        )


class RuleFactory:
    @staticmethod
    def build(rule_id: str, class_name: str, params: Dict[str, float]) -> ICategoryRule:
        if rule_id == "all_of_class":
            return AllOfClassRule(class_name=class_name)
        if rule_id == "bolt_size":
            return BoltSizeRule(
                nominal_length_mm=float(params["nominal_length_mm"]),
                nominal_width_mm=float(params["nominal_width_mm"]),
                tol_length_mm=float(params.get("tol_length_mm", 1.0)),
                tol_width_mm=float(params.get("tol_width_mm", 1.0)),
            )
        if rule_id == "round_size":
            return RoundSizeRule(
                class_name=class_name,
                nominal_outer_mm=float(params["nominal_outer_mm"]),
                nominal_inner_mm=float(params.get("nominal_inner_mm", 0.0)),
                tol_outer_mm=float(params.get("tol_outer_mm", 1.0)),
                tol_inner_mm=float(params.get("tol_inner_mm", 1.0)),
            )
        raise ValueError(f"Unknown rule_id: {rule_id!r}")
