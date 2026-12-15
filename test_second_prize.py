import unittest
from itertools import combinations
from second_prize import coverage, diversify, evaluate, forecasts, top_sets, WARMUP, audit


class AuditTests(unittest.TestCase):
    def test_duplicate_outcomes(self):
        red = (1, 2, 3, 4, 5, 6)
        self.assertEqual(coverage([(red, 1)] * 5), 15)
        self.assertEqual(coverage([(red, 1), (red, 2)]), 16)
        self.assertEqual(coverage(diversify([(red, 1)] * 20)), 300)

    def test_later_unique_set_is_reserved(self):
        t = [(1, 2, 3, 4, 5, 6), (2, 3, 4, 5, 6, 7)]
        result = diversify([(t[0], 1), (t[0], 2), (t[1], 3)])
        self.assertEqual(result[-1], (t[1], 3))
        self.assertEqual(coverage(result), 45)

    def test_tier(self):
        actual = dict(reds=[1, 2, 3, 4, 5, 6], blue=4)
        red = tuple(actual["reds"])
        self.assertTrue(evaluate([(red, 5)], actual))
        self.assertFalse(evaluate([(red, 4), ((1, 2, 3, 4, 5, 7), 2)], actual))

    def test_top_sets(self):
        scores = {i: i**2 for i in range(1, 17)}
        def value(group):
            return sum(scores[x] for x in group)
        expected = sorted(map(value, combinations(scores, 6)), reverse=True)[:5]
        self.assertEqual(list(map(value, top_sets(scores))), expected)

    def test_no_current_or_future_numbers(self):
        past = [dict(period=str(i), reds=list(range(1, 7))) for i in range(WARMUP)]
        target = {"period": "26144"}
        # Missing reds would raise if read before yielding the plans.
        _, plans = next(forecasts(past + [target]))
        for groups in plans.values():
            self.assertEqual(coverage(groups), 75)
        self.assertEqual(next(forecasts(past + [dict(target, reds=list(range(8, 14)))]))[1], plans)

    def test_ten_draw_windows(self):
        from datetime import date, timedelta
        history = [dict(period=str(20000+i), date=(date(2020, 1, 1)+timedelta(days=i)).isoformat(),
                        red_balls=list(range(1, 7)), blue_ball=8) for i in range(WARMUP+11)]
        result = audit(history)
        self.assertEqual(result["online"]["windows"], 2)
        self.assertEqual(result["uniform"]["draws"], 11)
