"""Chronological replay and coverage audit without external services."""
import argparse
import json
import math
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from random import Random

from prediction_rules import _validated_history

OUTCOMES = math.comb(33, 6) * 16
WARMUP = 120


def coverage(groups):
    """A red set covers 15 outcomes, or 16 if paired with two different blues."""
    blues = defaultdict(set)
    for red, blue in groups:
        key = tuple(sorted(red))
        if (len(key) != 6 or len(set(key)) != 6 or not 1 <= key[0] <= key[-1] <= 33
                or not 1 <= blue <= 16):
            raise ValueError("Invalid ticket")
        blues[key].add(blue)
    return sum(15 if len(values) == 1 else 16 for values in blues.values())


def diversify(groups):
    """Preserve original red sets, replace repeats with unused one-swap neighbours."""
    if len(groups) > 20:
        raise ValueError("Up to 20 groups")
    reserved = {tuple(sorted(r)) for r, _ in groups}
    result, used = [], set()
    for red, blue in groups:
        key = tuple(sorted(red))
        if key in used:
            neighbours = (tuple(sorted((set(key) - {old}) | {new}))
                          for old in key for new in range(1, 34) if new not in key)
            key = next(r for r in neighbours if r not in reserved)
            reserved.add(key)
        result.append((key, blue))
        used.add(key)
    return result


def top_sets(scores, n=5):
    # A set containing rank 6+n or worse admits at least n better replacements.
    pool = sorted(scores, key=lambda x: (-scores[x], x))[:6+n-1]
    ranked = sorted(combinations(pool, 6), key=lambda r: -sum(scores[x] for x in r))
    return [tuple(sorted(r)) for r in ranked[:n]]


def forecasts(history):
    """Online logistic ranker with AdaGrad. Yield before learning the current draw."""
    fast = [6/33]*34
    slow = fast.copy()
    gap = [0]*34
    weights, accum = [0.0]*4, [1.0]*4
    prev = []
    transitions = [[0]*34 for _ in range(34)]
    count = [0]*34
    for i, draw in enumerate(history):
        features, scores = {}, {}
        for x in range(1, 34):
            conditional = sum((transitions[y][x] - count[y]*6/33)
                              / (count[y]+30) for y in prev)
            features[x] = (fast[x]-6/33, slow[x]-6/33, math.log1p(gap[x])-1.4, conditional)
            scores[x] = sum(w*f for w, f in zip(weights, features[x]))
        if i >= WARMUP:
            rng = Random("second-audit-v1/" + draw["period"])
            shuffled = rng.sample(range(1, 34), 30)
            blues = rng.sample(range(1, 17), 5)
            yield draw["period"], {
                "online": list(zip(top_sets(scores), blues)),
                "uniform": [(tuple(sorted(shuffled[j:j+6])), blues[j//6])
                            for j in range(0, 30, 6)]}
        actual = draw["reds"]
        gradient = [0.0]*4
        for x, row in features.items():
            hit = int(x in actual)
            error = hit - 1/(1+4.5*math.exp(-scores[x]))
            for j, value in enumerate(row):
                gradient[j] += value*error
            fast[x] += .1*(hit-fast[x])
            slow[x] += .01*(hit-slow[x])
            gap[x] = 0 if hit else gap[x]+1
        for j, g in enumerate(gradient):
            accum[j] += g*g
            weights[j] += .08*g/math.sqrt(accum[j])
        for x in prev:
            count[x] += 1
            for y in actual:
                transitions[x][y] += 1
        prev = sorted(actual)


def evaluate(plan, actual):
    return any(reds == tuple(sorted(actual["reds"])) and blue != actual["blue"]
               for reds, blue in plan)


def audit(records, start=""):
    history = list(reversed(_validated_history(records)))
    actual = {d["period"]: d for d in history}
    logs = defaultdict(list)
    for period, plans in forecasts(history):
        if actual[period]["date"] < start:
            continue
        for name, groups in plans.items():
            if coverage(groups) != 75:
                raise ValueError("Expected five distinct red sets")
            logs[name].append((period, evaluate(groups, actual[period])))
    if not logs:
        raise ValueError("No test draws after warmup")
    results = {}
    for name, rows in logs.items():
        wins = [p.zfill(5) for p, ok in rows if ok]
        windows = sum(any(ok for _, ok in rows[i:i+10]) for i in range(len(rows)-9))
        results[name] = dict(first=rows[0][0].zfill(5), last=rows[-1][0].zfill(5), draws=len(rows),
                             second_periods=wins, rate=len(wins)/len(rows),
                             windows=max(0, len(rows)-9), winning_windows=windows)
    return results


def portfolio(doc):
    groups = [(tuple(map(int, g["red_balls"])), int(g["blue_ball"]))
              for model in doc["models"] for g in model["predictions"]]
    if not groups:
        raise ValueError("Empty portfolio")
    original = coverage(groups)
    adjusted = diversify(groups)
    return dict(period=doc["target_period"], tickets=len(groups), outcomes=OUTCOMES,
                original=original, distinct=coverage(adjusted),
                changes=[dict(index=i, red_balls=list(red), blue_ball=blue)
                         for i, (red, blue) in enumerate(adjusted, 1)
                         if (red, blue) != groups[i-1]])


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--history", type=Path, default=Path("data/lottery_history.json"))
    cli.add_argument("--portfolio", type=Path)
    cli.add_argument("--start", default="")
    args = cli.parse_args()
    records = json.loads(args.history.read_text(encoding="utf8"))["data"]
    report = {"replay": audit(records, args.start), "five_group_bound": 75/OUTCOMES,
              "ten_draw_bound": 1-(1-75/OUTCOMES)**10}
    if args.portfolio:
        report["coverage_only"] = portfolio(json.loads(args.portfolio.read_text(encoding="utf8")))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
