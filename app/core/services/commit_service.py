from __future__ import annotations

import os
import time
from datetime import datetime
from typing import Optional

import cv2
import numpy as np

from ..domain.models import CommitRecord, FrameResult, SessionState


class CommitService:
    """
    Фиксирует текущий FrameResult в историю сессии.
    Сохраняет снимок кадра (JPG) в папку snapshots/.
    """

    def __init__(self, state: SessionState, snapshots_dir: str = "snapshots") -> None:
        self._state = state
        self._snapshots_dir = snapshots_dir

    def commit_all(self, frame: FrameResult, frame_bgr: Optional[np.ndarray] = None) -> CommitRecord:
        """Фиксирует все категории из текущего кадра."""
        deltas = {k: v for k, v in frame.live_counts.items() if v > 0}
        return self._do_commit(frame.image_key, deltas, frame_bgr)

    def undo_last(self) -> Optional[CommitRecord]:
        if not self._state.commit_history:
            return None
        last = self._state.commit_history.pop()
        for cid, delta in last.deltas.items():
            if cid in self._state.counters:
                self._state.counters[cid].committed_total = max(
                    0, self._state.counters[cid].committed_total - delta
                )
        n = self._state.commits_by_key.get(last.image_key, 0)
        if n <= 1:
            self._state.commits_by_key.pop(last.image_key, None)
        else:
            self._state.commits_by_key[last.image_key] = n - 1
        return last

    def needs_warning(self, image_key: str) -> bool:
        """True если этот кадр уже фиксировали — предупредить пользователя."""
        return self._state.commits_by_key.get(image_key, 0) > 0

    # ------------------------------------------------------------------ #

    def _do_commit(
        self,
        image_key: str,
        deltas: dict,
        frame_bgr: Optional[np.ndarray],
    ) -> CommitRecord:
        snapshot_path = self._save_snapshot(frame_bgr, image_key)

        for cid, delta in deltas.items():
            if cid in self._state.counters:
                self._state.counters[cid].committed_total += delta

        rec = CommitRecord(
            timestamp=datetime.now(),
            image_key=image_key,
            snapshot_path=snapshot_path,
            deltas=dict(deltas),
        )
        self._state.commit_history.append(rec)
        self._state.commits_by_key[image_key] = (
            self._state.commits_by_key.get(image_key, 0) + 1
        )
        return rec

    def _save_snapshot(self, frame_bgr: Optional[np.ndarray], key: str) -> str:
        if frame_bgr is None:
            return ""
        try:
            os.makedirs(self._snapshots_dir, exist_ok=True)
            ts = int(time.time() * 1000)
            path = os.path.join(self._snapshots_dir, f"snapshot_{ts}.jpg")
            cv2.imwrite(path, frame_bgr)
            return path
        except Exception:
            return ""
