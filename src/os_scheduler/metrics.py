from __future__ import annotations

from dataclasses import asdict
from statistics import mean
from typing import Dict, List

from .models import Task, TraceEvent


def compute_metrics(tasks: List[Task], events: List[TraceEvent]) -> Dict:
    done = [t for t in tasks if t.finish_s is not None]
    if not done:
        return {
            "tasks": 0,
            "avg_turnaround_s": None,
            "avg_response_s": None,
            "avg_latency_s": None,
            "throughput_tasks_per_s": None,
            "events": 0,
        }

    start0 = min(t.arrival_s for t in tasks)
    end = max(t.finish_s for t in done if t.finish_s is not None)

    turnaround = [(t.finish_s - t.arrival_s) for t in done if t.finish_s is not None]
    response = [(t.first_start_s - t.arrival_s) for t in done if t.first_start_s is not None]
    latency = turnaround

    total_time = max(1e-9, end - start0)

    return {
        "tasks": len(done),
        "avg_turnaround_s": mean(turnaround) if turnaround else None,
        "avg_response_s": mean(response) if response else None,
        "avg_latency_s": mean(latency) if latency else None,
        "throughput_tasks_per_s": len(done) / total_time,
        "events": len(events),
        "per_task": [
            {
                **asdict(t),
                "turnaround_s": (t.finish_s - t.arrival_s) if t.finish_s is not None else None,
                "response_s": (t.first_start_s - t.arrival_s) if t.first_start_s is not None else None,
            }
            for t in tasks
        ],
    }
