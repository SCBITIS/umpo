from __future__ import annotations

from typing import Dict, List, Tuple

from ..domain.models import Category, Detection, FrameResult
from ..domain.rules import RuleFactory


class CategorizeService:
    """
    Логика:
    - Берем категории, подходящие по class_name.
    - Фильтруем по is_match().
    - Если кандидатов нет -> uncategorized (красный).
    - Иначе считаем distance, выбираем min.
    - Если min одинаковый у нескольких -> отнести в обе категории.
    - Счетчики live_count: если объект в 2 категориях, инкрементим обе.
    """

    def categorize(self, image_path: str, detections: List[Detection], categories: List[Category]) -> FrameResult:
        cats_by_class: Dict[str, List[Category]] = {}
        for c in categories:
            cats_by_class.setdefault(c.class_name, []).append(c)

        matches: Dict[str, Tuple[str, ...]] = {}
        live_counts: Dict[str, int] = {c.id: 0 for c in categories}
        uncategorized = 0

        # кеш правил
        rules = {c.id: RuleFactory.build(c.rule_id, c.class_name, c.rule_params) for c in categories}

        for det in detections:
            candidates = cats_by_class.get(det.class_name, [])
            candidates = [c for c in candidates if rules[c.id].is_match(det)]

            if not candidates:
                matches[det.id] = tuple()
                uncategorized += 1
                continue

            # расстояния
            dist_list = [(c, rules[c.id].distance(det)) for c in candidates]
            min_dist = min(d for _, d in dist_list)
            best = [c for c, d in dist_list if d == min_dist]

            best_ids = tuple(c.id for c in best)
            matches[det.id] = best_ids

            for cid in best_ids:
                live_counts[cid] += 1

        return FrameResult(
            image_path=image_path,
            detections=detections,
            matches=matches,
            live_counts=live_counts,
            uncategorized_count=uncategorized
        )
