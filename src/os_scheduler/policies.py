from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque, List, Optional

from .models import Task, SchedulePolicy


@dataclass(slots=True)
class PolicyConfig:
    rr_quantum_s: float = 0.05


class ReadyQueue:
    """Policy-aware ready queue.

    Thread safety is handled by the engine; this class assumes external locking.
    """

    def __init__(self, policy: SchedulePolicy, config: PolicyConfig) -> None:
        self._policy = policy
        self._config = config
        self._q: Deque[Task] = deque()

    @property
    def policy(self) -> SchedulePolicy:
        return self._policy

    def push(self, task: Task) -> None:
        self._q.append(task)

    def __len__(self) -> int:
        return len(self._q)

    def pop_next(self) -> Optional[Task]:
        if not self._q:
            return None

        if self._policy in (SchedulePolicy.FCFS, SchedulePolicy.RR):
            return self._q.popleft()

        # Priority: pick best (lower integer = higher priority)
        best_idx = 0
        best_pri = self._q[0].priority
        for idx, t in enumerate(self._q):
            if t.priority < best_pri:
                best_pri = t.priority
                best_idx = idx
        # remove by index
        task = self._q[best_idx]
        del self._q[best_idx]
        return task

    def time_slice_s(self, task: Task) -> float:
        if self._policy == SchedulePolicy.RR:
            return min(task.remaining_s, self._config.rr_quantum_s)
        return task.remaining_s

    def requeue_after_slice(self, task: Task) -> None:
        # FCFS/Priority run-to-completion; RR requeues unfinished tasks.
        if self._policy == SchedulePolicy.RR and not task.is_complete:
            self._q.append(task)

    def snapshot_ids(self) -> List[int]:
        return [t.task_id for t in self._q]
