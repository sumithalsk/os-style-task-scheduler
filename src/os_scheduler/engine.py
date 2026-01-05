from __future__ import annotations

import threading
import time
from dataclasses import asdict
from typing import Dict, List, Optional, Tuple

from .metrics import compute_metrics
from .models import SchedulePolicy, Task, TraceEvent
from .policies import PolicyConfig, ReadyQueue


class SchedulerEngine:
    """Multithreaded scheduler simulator.

    Workers represent CPU cores. Each worker repeatedly requests the next runnable
    task from a shared ready queue and executes a time slice.
    """

    def __init__(
        self,
        policy: SchedulePolicy,
        cores: int,
        rr_quantum_s: float = 0.05,
        log_events: bool = True,
    ) -> None:
        if cores <= 0:
            raise ValueError("cores must be >= 1")

        self._policy = policy
        self._cores = int(cores)
        self._cfg = PolicyConfig(rr_quantum_s=float(rr_quantum_s))
        self._rq = ReadyQueue(policy=policy, config=self._cfg)

        self._lock = threading.Lock()
        self._cv = threading.Condition(self._lock)

        self._pending: List[Task] = []
        self._completed = 0
        self._total_tasks = 0
        self._events: List[TraceEvent] = []
        self._log_events = log_events

        self._t0 = 0.0
        self._stop = False

    def run(self, tasks: List[Task]) -> Dict:
        """Run the simulation and return metrics + trace."""
        tasks_sorted = sorted(tasks, key=lambda t: t.arrival_s)
        self._pending = list(tasks_sorted)
        self._completed = 0
        self._total_tasks = len(tasks_sorted)
        self._events = []
        self._stop = False

        self._t0 = time.perf_counter()

        feeder = threading.Thread(target=self._feeder_loop, name="feeder", daemon=True)
        feeder.start()

        workers = [
            threading.Thread(target=self._worker_loop, args=(i,), name=f"core-{i}")
            for i in range(self._cores)
        ]
        for w in workers:
            w.start()

        for w in workers:
            w.join()
        self._stop = True
        feeder.join(timeout=0.2)

        # normalize timestamps to simulation start (t0)
        norm_events = [
            TraceEvent(
                t_s=e.t_s,
                core_id=e.core_id,
                task_id=e.task_id,
                action=e.action,
                ran_s=e.ran_s,
                remaining_s=e.remaining_s,
            )
            for e in self._events
        ]

        return {
            "policy": self._policy.value,
            "cores": self._cores,
            "rr_quantum_s": self._cfg.rr_quantum_s,
            "metrics": compute_metrics(tasks_sorted, norm_events),
            "trace": [asdict(e) for e in norm_events],
        }

    def _now_s(self) -> float:
        return time.perf_counter() - self._t0

    def _feeder_loop(self) -> None:
        # Moves tasks from pending list into the ready queue when their arrival time is reached.
        while True:
            with self._cv:
                if self._stop:
                    return

                if not self._pending:
                    # No more tasks to feed.
                    self._cv.notify_all()
                    return

                next_task = self._pending[0]
                now = self._now_s()
                wait_s = next_task.arrival_s - now
                if wait_s > 0:
                    # Wait until next arrival or stop.
                    self._cv.wait(timeout=wait_s)
                    continue

                # It's time to enqueue the next task.
                self._pending.pop(0)
                self._rq.push(next_task)
                self._cv.notify_all()

    def _get_next_task_locked(self) -> Optional[Tuple[Task, float]]:
        task = self._rq.pop_next()
        if task is None:
            return None
        slice_s = self._rq.time_slice_s(task)
        return task, slice_s

    def _worker_loop(self, core_id: int) -> None:
        while True:
            with self._cv:
                while True:
                    all_done = self._completed >= self._total_tasks
                    if all_done:
                        return

                    nxt = self._get_next_task_locked()
                    if nxt is not None:
                        task, slice_s = nxt
                        break
                    # No runnable task right now; wait for feeder or another worker.
                    self._cv.wait(timeout=0.05)

            # Execute slice outside lock
            now = self._now_s()
            if task.first_start_s is None:
                task.first_start_s = now

            if self._log_events:
                self._append_event(core_id, task, "start_slice", ran_s=0.0)

            ran_s = slice_s
            time.sleep(max(0.0, ran_s))
            task.remaining_s = max(0.0, task.remaining_s - ran_s)

            with self._cv:
                if task.is_complete:
                    task.finish_s = self._now_s()
                    self._completed += 1
                    if self._log_events:
                        self._append_event(core_id, task, "finish", ran_s=ran_s)
                else:
                    if self._log_events:
                        self._append_event(core_id, task, "preempt", ran_s=ran_s)
                    self._rq.requeue_after_slice(task)

                self._cv.notify_all()

    def _append_event(self, core_id: int, task: Task, action: str, ran_s: float) -> None:
        self._events.append(
            TraceEvent(
                t_s=self._now_s(),
                core_id=core_id,
                task_id=task.task_id,
                action=action,
                ran_s=ran_s,
                remaining_s=task.remaining_s,
            )
        )
