"""Checks that no rule hands out more than the pool holds."""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import allocsim  # noqa: E402


class CapacityTest(unittest.TestCase):
    def test_no_rule_exceeds_capacity(self):
        for rule in ["fcfs", "quota", "price", "mandate"]:
            for seed in range(5):
                rng = random.Random(seed)
                teams = allocsim.make_teams(rng, 12, 0.5)
                capacity = 0.8 * sum(t.base_demand for t in teams)
                for t in teams:
                    t.last_use = t.base_demand
                for _ in range(20):
                    reqs = allocsim.make_requests(rng, teams, rule)
                    alloc = allocsim.allocate(rule, reqs, capacity, teams)
                    used = sum(a[1] for a in alloc.values())
                    self.assertLessEqual(used, capacity + 1e-9, (rule, seed))
                    for t in teams:
                        t.last_use = alloc[t.name][1]


if __name__ == "__main__":
    unittest.main()
