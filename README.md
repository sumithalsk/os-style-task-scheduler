# Multithreaded OS-Style Task Scheduler (Python)

A simplified operating-system–style task scheduler simulator that runs across multiple CPU cores (worker threads) and supports multiple scheduling algorithms:

- FCFS (First-Come, First-Served)
- Priority (higher priority first)
- Round Robin (time quantum)

It logs execution order and measures latency/throughput to compare algorithms.

## Features

- Task queue + scheduling policies
- Thread pool / worker threads (multi-core simulation)
- Synchronization via `threading.Lock` + `threading.Condition`
- Performance metrics + execution trace logging

## Quickstart

From this folder:

```powershell
python -m pip install -e .

python -m os_scheduler.cli --help

# Compare all policies on the same workload
python -m os_scheduler.cli --policy all --tasks 40 --cores 4 --seed 7 --rr-quantum-ms 40

# Run a single policy
python -m os_scheduler.cli --policy rr --tasks 30 --cores 2 --seed 1 --rr-quantum-ms 25
```

Outputs:

- Console summary table
- `out/trace_<policy>.csv` execution trace (per time slice)
- `out/metrics_<policy>.json` metrics

## Notes

This is a simulator (tasks are represented as CPU bursts and are executed by sleeping for the chosen slice duration). It demonstrates synchronization, worker coordination, scheduling decisions, and algorithm comparisons.
