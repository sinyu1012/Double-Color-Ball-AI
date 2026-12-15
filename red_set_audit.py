"""Exploratory replay only. No writes to the fixed prospective trial."""
import heapq
import json
import math
from itertools import islice
from pathlib import Path
from random import Random

from prediction_rules import _validated_history
from second_prize import OUTCOMES, WARMUP, coverage, evaluate

BALLS = range(1, 34)
UNIFORM = 1 / math.comb(33, 6)


def mass(weights, size=6):
    """Elementary symmetric sum, the total weight of all unordered red sets."""
    z = [1.] + [0.] * size
    for w in weights:
        for j in range(size, 0, -1):
            z[j] += w*z[j-1]
    return z[size]


def best_sets(weights, limit=20, size=6):
    """Exact top products, retaining only the best prefixes per subset size."""
    dp = [[(1., ())]] + [[] for _ in range(size)]
    for ball, w in enumerate(weights, 1):
        for j in range(min(ball, size), 0, -1):
            add = [(p*w, group+(ball,)) for p, group in dp[j-1]]
            dp[j] = list(islice(heapq.merge(dp[j], add, reverse=True), limit))
    return [group for _, group in dp[size]]


def replay(history):
    # Equal initial prior over six fixed hypotheses; no tuning on the test segment.
    fast = [6/33] * 33
    slow = fast.copy()
    last = []
    counts = [0] * 33
    transitions = [[0]*33 for _ in BALLS]
    evidence = [0.] * 6
    for i, draw in enumerate(history):
        cond = [sum((transitions[y][x] - counts[y]*6/33)/(counts[y]+40)
                    for y in last) for x in range(33)]
        experts = [[math.exp(scale*v) for v in signal] for signal, scale in
                   [(fast, 1), (fast, -1), (slow, 2), (slow, -2), (cond, 1), (cond, -1)]]
        # Geometric pooling of the conditional distributions stays factorised.
        odds = [math.exp(x-max(evidence)) for x in evidence]
        shares = [x/sum(odds) for x in odds]
        pool = [math.exp(sum(s*math.log(w) for s, w in zip(shares, column)))
                for column in zip(*experts)]
        if i >= WARMUP:
            rng = Random("red-set-audit/v1/" + draw["period"])
            blues = [rng.randint(1, 16) for _ in range(20)]
            control = []
            while len(control) < 20:
                candidate = tuple(sorted(rng.sample(BALLS, 6)))
                if candidate not in control:
                    control.append(candidate)
            yield draw["period"], list(zip(best_sets(pool), blues)), list(zip(control, blues)), pool
        # Only now may the current winning numbers enter the learner.
        actual = [x-1 for x in draw["reds"]]
        for j, weights in enumerate(experts):
            probability = math.prod(weights[x] for x in actual)/mass(weights)
            evidence[j] += math.log(probability / UNIFORM)
        for y in last:
            counts[y] += 1
            for x in actual:
                transitions[y][x] += 1
        for x in range(33):
            fast[x] += .06*((x in actual)-fast[x])
            slow[x] += .01*((x in actual)-slow[x])
        last = actual


def windows(flags):
    return sum(any(flags[i:i+10]) for i in range(len(flags)-9))


def summary(records, start=""):
    history = list(reversed(_validated_history(records)))
    by_period = {r["period"]: r for r in history}
    flags = {"pooled": [], "random": []}
    gains = []
    for period, model, control, weights in replay(history):
        draw = by_period[period]
        if draw["date"] < start:
            continue
        for name, plan in (("pooled", model), ("random", control)):
            if len(plan) != 20 or coverage(plan) != 300:
                raise ValueError("Invalid 20-set portfolio")
            flags[name].append(evaluate(plan, draw))
        probability = math.prod(weights[x-1] for x in draw["reds"])/mass(weights)
        gains.append(math.log(probability / UNIFORM))
    if not gains:
        raise ValueError("No draws to evaluate")
    return dict(draws=len(gains), tickets_per_draw=20,
                ten_draw_windows=max(0, len(gains)-9),
                mean_red_log_gain_vs_uniform=sum(gains)/len(gains),
                **{k: dict(seconds=sum(v), winning_windows=windows(v)) for k,v in flags.items()})


def fixed_progress(arms, draws):
    """Read-only secondary diagnostic. Empty windows never count as losses."""
    from blind100.tally import ticket
    report = {"draws": len(draws), "windows": max(0, len(draws)-9)}
    for name, groups in zip(("fixed_model", "fixed_random"), arms):
        events = {(red, b) for red, blue in groups for b in range(1, 17) if b != blue}
        flags = [ticket(row[2]) in events for row in draws]
        report[name] = dict(outcomes=len(events), second_draws=sum(flags),
                            winning_windows=windows(flags),
                            fair_draw_probability=len(events)/OUTCOMES)
    return report


if __name__ == "__main__":
    from blind100.tally import ROOT, load_lock
    records = json.loads(Path("data/lottery_history.json").read_bytes())["data"]
    arms = load_lock((ROOT / "lock.json").read_bytes())
    draws = json.loads((ROOT / "draws.json").read_bytes())
    print(json.dumps({"exploratory_replay": summary(records),
                      "registered_trial": fixed_progress(arms, draws)}, indent=2))
