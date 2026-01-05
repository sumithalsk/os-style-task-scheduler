from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path
from typing import Dict, List

from .engine import SchedulerEngine
from .models import SchedulePolicy, Task


def _gen_tasks(
    n: int,
    seed: int,
    burst_ms_min: int,
    burst_ms_max: int,
    prio_min: int,
    prio_max: int,
    arrival_mode: str,
    arrival_gap_ms: int,
) -> List[Task]:
    rng = random.Random(seed)
    tasks: List[Task] = []

    t_s = 0.0
    for i in range(n):
        burst_s = rng.uniform(burst_ms_min / 1000.0, burst_ms_max / 1000.0)
        prio = rng.randint(prio_min, prio_max)

        if arrival_mode == "all":
            arrival_s = 0.0
        else:
            # staggered arrivals
            t_s += rng.uniform(0.0, arrival_gap_ms / 1000.0)
            arrival_s = t_s

        tasks.append(Task(task_id=i + 1, arrival_s=arrival_s, total_burst_s=burst_s, priority=prio))

    return tasks


def _write_outputs(out_dir: Path, name: str, result: Dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / f"metrics_{name}.json").write_text(json.dumps(result["metrics"], indent=2), encoding="utf-8")

    # Trace as CSV (simple manual emit)
    trace_path = out_dir / f"trace_{name}.csv"
    rows = result["trace"]
    if rows:
        cols = list(rows[0].keys())
    else:
        cols = ["t_s", "core_id", "task_id", "action", "ran_s", "remaining_s"]

    with trace_path.open("w", encoding="utf-8", newline="") as f:
        f.write(",".join(cols) + "\n")
        for r in rows:
            f.write(",".join(str(r.get(c, "")) for c in cols) + "\n")


def _print_summary(name: str, result: Dict) -> None:
    m = result["metrics"]
    print(f"\n=== {name.upper()} ===")
    print(f"tasks: {m['tasks']} | events: {m['events']}")
    print(
        "avg_turnaround_s: {0:.4f} | avg_response_s: {1:.4f} | throughput: {2:.2f} tasks/s".format(
            m["avg_turnaround_s"] or 0.0,
            m["avg_response_s"] or 0.0,
            m["throughput_tasks_per_s"] or 0.0,
        )
    )


def main() -> None:
    p = argparse.ArgumentParser(description="Multithreaded OS-style scheduler simulator")
    p.add_argument("--policy", choices=["fcfs", "priority", "rr", "all"], default="all")
    p.add_argument("--cores", type=int, default=4)
    p.add_argument("--tasks", type=int, default=40)
    p.add_argument("--seed", type=int, default=7)

    p.add_argument("--burst-ms-min", type=int, default=20)
    p.add_argument("--burst-ms-max", type=int, default=120)
    p.add_argument("--prio-min", type=int, default=0)
    p.add_argument("--prio-max", type=int, default=9)

    p.add_argument("--arrival-mode", choices=["all", "staggered"], default="staggered")
    p.add_argument("--arrival-gap-ms", type=int, default=30)

    p.add_argument("--rr-quantum-ms", type=int, default=40)
    p.add_argument("--out", default="out")

    args = p.parse_args()

    tasks = _gen_tasks(
        n=args.tasks,
        seed=args.seed,
        burst_ms_min=args.burst_ms_min,
        burst_ms_max=args.burst_ms_max,
        prio_min=args.prio_min,
        prio_max=args.prio_max,
        arrival_mode=args.arrival_mode,
        arrival_gap_ms=args.arrival_gap_ms,
    )

    out_dir = Path(args.out)

    def run_one(policy: SchedulePolicy) -> Dict:
        engine = SchedulerEngine(
            policy=policy,
            cores=args.cores,
            rr_quantum_s=args.rr_quantum_ms / 1000.0,
            log_events=True,
        )
        # fresh task objects per run
        fresh = [Task(t.task_id, t.arrival_s, t.total_burst_s, t.priority) for t in tasks]
        return engine.run(fresh)

    results: Dict[str, Dict] = {}

    if args.policy == "all":
        policies = [SchedulePolicy.FCFS, SchedulePolicy.PRIORITY, SchedulePolicy.RR]
    else:
        policies = [SchedulePolicy(args.policy)]

    for pol in policies:
        name = pol.value
        res = run_one(pol)
        results[name] = res
        _print_summary(name, res)
        _write_outputs(out_dir, name, res)

    # also write combined summary
    combined = {
        "config": {
            "cores": args.cores,
            "tasks": args.tasks,
            "seed": args.seed,
            "rr_quantum_ms": args.rr_quantum_ms,
        },
        "results": {k: v["metrics"] for k, v in results.items()},
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(json.dumps(combined, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
