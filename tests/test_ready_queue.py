import unittest

from os_scheduler.models import SchedulePolicy, Task
from os_scheduler.policies import PolicyConfig, ReadyQueue


class TestReadyQueue(unittest.TestCase):
    def test_fcfs_order(self):
        rq = ReadyQueue(SchedulePolicy.FCFS, PolicyConfig())
        rq.push(Task(1, 0.0, 0.1, priority=5))
        rq.push(Task(2, 0.0, 0.1, priority=1))
        self.assertEqual(rq.pop_next().task_id, 1)
        self.assertEqual(rq.pop_next().task_id, 2)

    def test_priority_order(self):
        rq = ReadyQueue(SchedulePolicy.PRIORITY, PolicyConfig())
        rq.push(Task(1, 0.0, 0.1, priority=5))
        rq.push(Task(2, 0.0, 0.1, priority=1))
        rq.push(Task(3, 0.0, 0.1, priority=3))
        self.assertEqual(rq.pop_next().task_id, 2)
        self.assertEqual(rq.pop_next().task_id, 3)
        self.assertEqual(rq.pop_next().task_id, 1)

    def test_rr_time_slice(self):
        rq = ReadyQueue(SchedulePolicy.RR, PolicyConfig(rr_quantum_s=0.05))
        t = Task(1, 0.0, 0.2, priority=0)
        rq.push(t)
        task = rq.pop_next()
        self.assertAlmostEqual(rq.time_slice_s(task), 0.05, places=6)


if __name__ == "__main__":
    unittest.main()
