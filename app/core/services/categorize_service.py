from __future__ import annotations

from typing import Dict, List, Tuple

from ..domain.models import Category, Detection, FrameResult
from ..domain.rules import RuleFactory


class CategorizeService:
    """
    Для каждого Detection находит подходящие Category (только enabled).
    Если ни одна не подошла — объект uncategorized (красный в UI).
    При нескольких кандидатах выбирает по минимальному distance();
    при равных distance — попадает в обе категории (tie).
    """

    def categorize(
        self,
        detections: List[Detection],
        categories: List[Category],
        image_key: str = "",
    ) -> FrameResult:
        active = [c for c in categories if c.enabled]

        # кеш правил
        rules = {c.id: RuleFactory.build(c.rule_id, c.class_name, c.rule_params) for c in active}

        # индекс: class_name -> [Category]
        cats_by_class: Dict[str, List[Category]] = {}
        for c in active:
            cats_by_class.setdefault(c.class_name, []).append(c)

        matches: Dict[str, Tuple[str, ...]] = {}
        live_counts: Dict[str, int] = {c.id: 0 for c in active}
        uncategorized = 0

        for det in detections:
            candidates = [
                c for c in cats_by_class.get(det.class_name, [])
                if rules[c.id].is_match(det)
            ]

            if not candidates:
                matches[det.id] = tuple()
                uncategorized += 1
                continue

            dist_list = [(c, rules[c.id].distance(det)) for c in candidates]
            min_dist = min(d for _, d in dist_list)
            best = tuple(c.id for c, d in dist_list if d == min_dist)

            matches[det.id] = best
            for cid in best:
                live_counts[cid] = live_counts.get(cid, 0) + 1

        return FrameResult(
            detections=detections,
            matches=matches,
            live_counts=live_counts,
            uncategorized_count=uncategorized,
            image_key=image_key,
        )
