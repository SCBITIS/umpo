from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional
from datetime import datetime

from ..domain.models import CommitRecord, FrameResult, SessionState


class CommitService:
    """
    FixAll/FixSelected:
    - Разрешаем фиксировать один и тот же image_path много раз,
      но UI должен предупреждать (сервис дает признак "needs_warning").
    - Undo: откатывает последнюю фиксацию.
    """

    def __init__(self, state: SessionState):
        self._state = state

    def needs_warning_for_image(self, image_path: str) -> bool:
        return self._state.commits_by_image.get(image_path, 0) > 0

    def commit_all(self, frame: FrameResult) -> CommitRecord:
        deltas = dict(frame.live_counts)
        self._apply_commit(frame.image_path, deltas)
        return self._state.commit_history[-1]

    def commit_selected(self, frame: FrameResult, selected_category_id: str) -> CommitRecord:
        deltas = {selected_category_id: frame.live_counts.get(selected_category_id, 0)}
        self._apply_commit(frame.image_path, deltas)
        return self._state.commit_history[-1]

    def undo_last(self) -> Optional[CommitRecord]:
        if not self._state.commit_history:
            return None
        last = self._state.commit_history.pop()

        # откат totals
        for cid, delta in last.deltas.items():
            if cid in self._state.counters:
                self._state.counters[cid].committed_total -= int(delta)

        # откат счетчика по image
        n = self._state.commits_by_image.get(last.image_path, 0)
        if n <= 1:
            self._state.commits_by_image.pop(last.image_path, None)
        else:
            self._state.commits_by_image[last.image_path] = n - 1

        return last

    def _apply_commit(self, image_path: str, deltas: Dict[str, int]) -> None:
        # обновляем totals
        for cid, delta in deltas.items():
            if cid not in self._state.counters:
                continue
            self._state.counters[cid].committed_total += int(delta)

        # история
        rec = CommitRecord(
            timestamp=datetime.now(),
            image_path=image_path,
            deltas={k: int(v) for k, v in deltas.items()},
            note=""
        )
        self._state.commit_history.append(rec)
        self._state.commits_by_image[image_path] = self._state.commits_by_image.get(image_path, 0) + 1
