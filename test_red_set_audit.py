import math
import unittest
from itertools import combinations

from red_set_audit import best_sets, mass, replay, WARMUP, windows, fixed_progress


class RedSetAuditTests(unittest.TestCase):
    def test_dynamic_program_matches_exhaustive(self):
        weights = [1.05, .8, .2, .1, 12, 11, 14, 9, .17, 4, 3]
        def value(r):
            return math.prod(weights[i-1] for i in r)
        scores = sorted((value(r) for r in combinations(range(1,12), 6)), reverse=True)
        self.assertAlmostEqual(sum(scores), mass(weights), places=6)
        self.assertEqual(scores[:20], [value(r) for r in best_sets(weights)])
        self.assertEqual(mass([1.]*33), math.comb(33, 6))

    def test_pre_draw_and_fair_budget(self):
        past = [dict(period=str(i), reds=[1,2,3,4,5,6]) for i in range(WARMUP)]
        # Accessing current numbers before forecasting would fail here.
        _, model, control, _ = next(replay(past + [dict(period="26145")]))
        for g in (model, control):
            self.assertEqual(len({r for r, b in g}), 20)
        self.assertEqual([b for r,b in model], [b for r,b in control])

    def test_window_boundaries(self):
        self.assertEqual(windows([True]*9), 0)
        self.assertEqual(windows([False]*9+[True]+[False]*9), 10)
        self.assertEqual(windows([True]*100), 91)
        self.assertEqual(windows([False]*100), 0)

    def test_second_excludes_first(self):
        arms = [[(frozenset(range(1,7)), b)] for b in (8, 9)]
        result = fixed_progress(arms, [["26145","2026-12-17","01 02 03 04 05 06 08"]])
        self.assertEqual(result["fixed_model"]["second_draws"], 0)
        self.assertEqual(result["fixed_random"]["second_draws"], 1)
