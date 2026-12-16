import copy
import json
import re
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

import draw_archive as a


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = a.ROOT / "data"
        cls.draws = a.read(cls.data/"draw_prizes.json")
        cls.record = next(r for r in a.read(cls.data/"predictions_history.json")["predictions_history"]
                          if r["target_period"]=="26141" and r.get("generator_version")=="4.1")
        cls.draw = cls.draws["26141"]

    def test_unverified(self):
        for changes in [dict(data_source="random_simulation"), dict(data_source="validation_only"),
                        dict(generated_at=None), dict(generated_at="2026-12-08T13:15:00Z"),
                        dict(generated_at="2026-12-08T12:00:00"), dict(prediction_date="2026-12-07")]:
            self.assertIsNone(a.settle({**self.record,**changes}, self.draw))

    def test_canonical_and_unknown_payout(self):
        record = copy.deepcopy(self.record)
        g = record["models"][0]["predictions"][0]
        g.update(red_balls=self.draw["red_balls"],blue_ball=self.draw["blue_ball"],hit_result={})
        key = record["models"][0]["model_id"]
        m = a.settle(record,self.draw)["entrants"][key]
        self.assertEqual(m["tickets"][0]["tier"],1)
        self.assertEqual(m["tickets"][0]["amount"],self.draw["prices"]["1"])
        unknown = a.settle(record,{**self.draw,"prices":{}})["entrants"][key]
        self.assertIsNone(unknown["paid"])

    def test_control_versions(self):
        for version in ("5.0", "5.5"):
            record = copy.deepcopy(self.record)
            record.update(generator_version=version, controls=[dict(record["models"][0], model_id="random")])
            self.assertIn("random", a.settle(record, self.draw)["entrants"])

    def test_bad_groups(self):
        for values in [dict(group_id=2), dict(blue_ball="17"), dict(red_balls=["01"]*6)]:
            record = copy.deepcopy(self.record)
            record["models"][0]["predictions"][0].update(values)
            with self.assertRaises(ValueError):
                a.settle(record,self.draw)

    def test_data_integrity(self):
        for p,draw in self.draws.items():
            a.numbers(draw)
            self.assertTrue(draw["date"].startswith("20"+p[:2]))
            self.assertTrue(all(isinstance(n,int) and n>0 for n in draw["prices"].values()))
        self.assertEqual(self.draws["26144"]["prices"]["6"],5)

    def test_fallback_never_invents_a_prize_or_overrides_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            d = dict(self.draw, period="26141")
            (folder/"lottery_history.json").write_text(json.dumps({"data":[d]}))
            partial = a.with_local_draws(folder,{})["26141"]
            self.assertEqual(partial["prices"],{})
            with self.assertRaises(ValueError):
                a.with_local_draws(folder,{"26141":dict(d,blue_ball="16")})

    def test_all_public_links_and_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            pages, periods=a.build(self.data,self.draws,root)
            records=a.read(root/"draws/results.json")["records"]
            self.assertEqual(len(records),periods)
            self.assertNotIn("26114",[r["period"] for r in records])
            self.assertEqual(len(set(r["period"] for r in records)),periods)
            sitemap=ElementTree.parse(root/"sitemap.xml")
            self.assertEqual(len(sitemap.getroot()),pages+2)
            a.static_files(self.data,root)
            home=(root/"index.html").read_text(encoding="utf8")
            self.assertEqual(home.count('href="#performance"'),2)
            self.assertIn('<details class="prompt-card">',home)
            self.assertIn(a.escape((a.ROOT/a.PROMPT_PATH).read_text(encoding="utf8"),quote=False),home)
            self.assertNotIn('arenaTitle',home)
            self.assertIn('js/results.js',home)
            redirect=(root/"performance/index.html").read_text(encoding="utf8")
            self.assertIn("location.search + '#performance'",redirect)
            for element in ("performance","trackRows","trackChart","trackBill"):
                self.assertEqual(home.count(f'id="{element}"'),1)
            self.assertNotIn(a.HOME+"/performance/",[loc.text for loc in sitemap.findall(".//{*}loc")])
            for loc in sitemap.findall(".//{*}loc"):
                path=loc.text.removeprefix(a.HOME)
                if path=="/":
                    continue
                html=(root/path[1:]/"index.html").read_text(encoding="utf8")
                self.assertIn(f'rel="canonical" href="{loc.text}"',html)
                self.assertEqual(len(re.findall(r"<h1(?: |>)",html)),1)
                for link in re.findall('href="(/draws/[^"]*)"',html):
                    self.assertTrue((root/link[1:]/"index.html").exists())
            for r in records:
                self.assertIn(r["period"],self.draws)
                for m in r["entrants"].values():
                    prices=self.draws[r["period"]]["prices"]
                    if m["paid"] is not None:
                        self.assertEqual(m["paid"],sum(prices[str(t)] for t in m["tiers"]))
