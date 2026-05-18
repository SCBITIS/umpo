from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Tuple

from .debug_info import RuleCheckResult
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

    @abstractmethod
    def explain(
        self,
        det: Detection,
        *,
        category_id: str,
        category_name: str,
    ) -> RuleCheckResult:
        """Пошаговое объяснение проверки для режима отладки."""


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

    def explain(
        self,
        det: Detection,
        *,
        category_id: str,
        category_name: str,
    ) -> RuleCheckResult:
        if det.class_name != self.class_name:
            reasons = (f"класс {det.class_name!r} ≠ {self.class_name!r}",)
            return RuleCheckResult(
                category_id=category_id,
                category_name=category_name,
                rule_summary=self.summary(),
                passed=False,
                distance=float("inf"),
                reasons=reasons,
            )
        return RuleCheckResult(
            category_id=category_id,
            category_name=category_name,
            rule_summary=self.summary(),
            passed=True,
            distance=0.0,
            reasons=("класс совпадает",),
        )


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

    def explain(
        self,
        det: Detection,
        *,
        category_id: str,
        category_name: str,
    ) -> RuleCheckResult:
        reasons: list[str] = []
        if det.class_name != "Bolt":
            reasons.append(f"класс {det.class_name!r} ≠ Bolt")
            return RuleCheckResult(
                category_id=category_id,
                category_name=category_name,
                rule_summary=self.summary(),
                passed=False,
                distance=float("inf"),
                reasons=tuple(reasons),
            )

        L = det.measurements.get("length_mm")
        W = det.measurements.get("width_mm")
        L_px = det.measurements.get("length_px")
        W_px = det.measurements.get("width_px")

        if L is None or W is None:
            if L_px is not None and W_px is not None:
                reasons.append(
                    f"есть px (L={L_px:.1f}, W={W_px:.1f}), но нет мм — нужна калибровка"
                )
            else:
                reasons.append("нет измерений length_mm / width_mm")
            return RuleCheckResult(
                category_id=category_id,
                category_name=category_name,
                rule_summary=self.summary(),
                passed=False,
                distance=float("inf"),
                reasons=tuple(reasons),
            )

        dL = abs(L - self.nominal_length_mm)
        dW = abs(W - self.nominal_width_mm)
        ok_L = dL <= self.tol_length_mm
        ok_W = dW <= self.tol_width_mm

        reasons.append(
            f"L={L:.2f} мм (ном. {self.nominal_length_mm}±{self.tol_length_mm}) "
            f"{'OK' if ok_L else f'Δ={dL:.2f} вне допуска'}"
        )
        reasons.append(
            f"W={W:.2f} мм (ном. {self.nominal_width_mm}±{self.tol_width_mm}) "
            f"{'OK' if ok_W else f'Δ={dW:.2f} вне допуска'}"
        )

        passed = ok_L and ok_W
        return RuleCheckResult(
            category_id=category_id,
            category_name=category_name,
            rule_summary=self.summary(),
            passed=passed,
            distance=self.distance(det),
            reasons=tuple(reasons),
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

    def explain(
        self,
        det: Detection,
        *,
        category_id: str,
        category_name: str,
    ) -> RuleCheckResult:
        reasons: list[str] = []
        if det.class_name != self.class_name:
            reasons.append(f"класс {det.class_name!r} ≠ {self.class_name!r}")
            return RuleCheckResult(
                category_id=category_id,
                category_name=category_name,
                rule_summary=self.summary(),
                passed=False,
                distance=float("inf"),
                reasons=tuple(reasons),
            )

        outer = det.measurements.get("outer_diameter_mm")
        outer_px = det.measurements.get("outer_diameter_px")

        if outer is None:
            if outer_px is not None:
                reasons.append(
                    f"есть D_out_px={outer_px:.1f}, но нет мм — нужна калибровка"
                )
            else:
                reasons.append("нет outer_diameter_mm (круг не найден или не измерен)")
            return RuleCheckResult(
                category_id=category_id,
                category_name=category_name,
                rule_summary=self.summary(),
                passed=False,
                distance=float("inf"),
                reasons=tuple(reasons),
            )

        d_out = abs(outer - self.nominal_outer_mm)
        ok_out = d_out <= self.tol_outer_mm
        reasons.append(
            f"D_out={outer:.2f} мм (ном. {self.nominal_outer_mm}±{self.tol_outer_mm}) "
            f"{'OK' if ok_out else f'Δ={d_out:.2f} вне допуска'}"
        )

        inner = det.measurements.get("inner_diameter_mm")
        if inner is not None:
            d_in = abs(inner - self.nominal_inner_mm)
            ok_in = d_in <= self.tol_inner_mm
            reasons.append(
                f"D_in={inner:.2f} мм (ном. {self.nominal_inner_mm}±{self.tol_inner_mm}) "
                f"{'OK' if ok_in else f'Δ={d_in:.2f} вне допуска'}"
            )
            passed = ok_out and ok_in
        else:
            inner_px = det.measurements.get("inner_diameter_px")
            if inner_px is not None:
                reasons.append(f"D_in_px={inner_px:.1f}, но нет мм")
            else:
                reasons.append("D_in не измерен — проверяется только D_out")
            passed = ok_out

        return RuleCheckResult(
            category_id=category_id,
            category_name=category_name,
            rule_summary=self.summary(),
            passed=passed,
            distance=self.distance(det),
            reasons=tuple(reasons),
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
