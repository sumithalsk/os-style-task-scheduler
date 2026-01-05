from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class SchedulePolicy(str, Enum):
    FCFS = "fcfs"
    PRIORITY = "priority"
    RR = "rr"


@dataclass(slots=True)
class Task:
    task_id: int
    arrival_s: float
    total_burst_s: float
    priority: int = 0

    remaining_s: float = field(init=False)
    first_start_s: Optional[float] = None
    finish_s: Optional[float] = None

    def __post_init__(self) -> None:
        self.remaining_s = float(self.total_burst_s)

    @property
    def is_complete(self) -> bool:
        return self.remaining_s <= 0.0


@dataclass(slots=True)
class TraceEvent:
    t_s: float
    core_id: int
    task_id: int
    action: str  # start_slice | preempt | finish
    ran_s: float
    remaining_s: float
