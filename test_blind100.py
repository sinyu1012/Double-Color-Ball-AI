import unittest
from unittest.mock import patch
from datetime import date, timedelta

from blind100 import tally as t


class BlindTest(unittest.TestCase):
    def setUp(self):
        self.raw = (t.ROOT / "lock.json").read_bytes()
        self.arms = t.load_lock(self.raw)
        self.days = [t.ANCHOR]
        for i in range(1, 102):
            day = date(2026, 12, 15) + timedelta(days=2*i)
            code = str(2026144+i if i <= 8 else 2027000+i-8)
            self.days.append([code, day.isoformat(), t.ANCHOR[2]])

    def test_lock(self):
        with self.assertRaises(ValueError):
            t.load_lock(self.raw + b" ")
        for arm in self.arms:
            self.assertEqual(len({r for r, b in arm}), 20)

    def test_start_catchup_rollover_and_stop(self):
        self.assertEqual(t.reconcile([t.ANCHOR], [], "2026-12-15"), [])
        saved = t.reconcile(self.days[:6], [], "2026-12-31")
        self.assertEqual(saved, t.reconcile(self.days[:6], saved, "2026-12-31"))
        final = t.reconcile(self.days, saved, "2028-01-01")
        self.assertEqual(final, self.days[1:101])
        self.assertIn("100/100", t.report(self.arms, final))
        self.assertNotIn("最终单侧", t.report(self.arms, final[:-1]))

    def test_reject_missing_duplicate_future_or_revised(self):
        for source in [[], self.days[1:], self.days[:2]+self.days[3:],
                       self.days[:3]+self.days[2:], self.days[:9]+self.days[10:]]:
            with self.assertRaises(ValueError):
                t.reconcile(source, [], "2028-01-01")
        with self.assertRaises(ValueError):
            t.reconcile(self.days[:2], [], "2026-12-15")
        with self.assertRaises(ValueError):
            t.reconcile(self.days, [["2026145","2026-12-17","01 02 03 04 05 06 01"]], "2028-01-01")

    def test_tier_and_significance(self):
        r = frozenset(range(1,7))
        self.assertEqual(t.score([(r, 1)], (r, 1))[0], 0)
        self.assertEqual(t.score([(r, 1)], (r, 2))[0], 1)
        self.assertEqual(t.compare([(0,0)]*100), (0,0,1,False))
        self.assertFalse(t.compare([(1,0)]*10+[(0,0)]*90)[3])
        self.assertTrue(t.compare(([(1,0)]*3+[(0,0)]*47)*2)[3])
        self.assertFalse(t.compare(([(1,0)]+[(0,0)]*49)*2)[3])

    def test_invalid_ticket(self):
        for line in ["01 02 03 04 05 05 08", "01 02 03 04 05 34 08", "01 02 03 04 05 06 00"]:
            with self.assertRaises(ValueError):
                t.ticket(line)

    def test_backup_parser_and_no_bypass_on_conflict(self):
        fields = ["26144", *t.ANCHOR[2].split(), "2026-12-15"]
        row = "<tr><!--<td>2</td>-->" + "".join(f"<td>{v}</td>" for v in fields) + "</tr>"
        self.assertEqual(t.parse_chart(row), [t.ANCHOR])
        with patch.object(t, "fetch", side_effect=ValueError("unstable pages")):
            with self.assertRaises(ValueError):
                t.source()
