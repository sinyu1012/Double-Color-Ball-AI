"""Pre-draw controls and auditable model hypotheses for the v5 experiment."""
from itertools import combinations, product
from random import Random

GENERATOR_VERSION = "5.5"
CONTROL_VERSIONS = ("5.0", GENERATOR_VERSION)
PROMPT_PATH = f"doc/prompt{GENERATOR_VERSION}.md"

ROLES = {
    "gpt-4o": "综合统计 · 比较短期和长期分布是否一致",
    "claude-sonnet-4-6": "反向审视 · 优先排查与直觉相反的数据和过拟合",
    "gemini-3.8-flash": "组合分析 · 关注五组之间的号码覆盖与重复",
    "deepseek-v4-flash": "假设检验 · 比较观察频率与均匀基准的偏差",
}
LABELS = {"hot": "高频延续", "cold": "低频回升", "stable": "跨窗口稳定", "none": "无可靠信号"}


def observation(item, candidate, plan):
    color, ball = item.get("color"), item.get("ball")
    hypothesis = item.get("hypothesis")
    windows = item.get("window"), item.get("check_window")
    if (not isinstance(hypothesis, str) or hypothesis not in LABELS
            or color not in ("red", "blue")
            or ball not in (candidate["red_balls"] if color == "red" else [candidate["blue_ball"]])
            or any(type(w) is not int or w not in (10, 30, 50, 100)
                   or w > plan["sources"]["history_count"] for w in windows)
            or windows[0] >= windows[1]):
        raise ValueError("核对假设、候选球颜色和号码、窗口须满足 window < check_window")
    counts = plan["stats"][color][ball]["counts"]
    w, check = windows
    return dict(color=color, ball=ball, hypothesis=hypothesis, label=LABELS[hypothesis],
                window=w, check_window=check, evidence=counts[str(w)],
                check_count=counts[str(check)], earlier_window=check-w,
                earlier_count=counts[str(check)]-counts[str(w)], evaluation_metric="ball_hit",
                falsifier="观察球未出现" if hypothesis != "none" else "仅观察，不判定假设")


def verify_observations(model, plan):
    try:
        notes = model["observations"]
        return (model["role"] == ROLES[model["model_id"]] and len(notes) == 5 and
                all(observation(notes[str(c["group_id"])], c, plan) == notes[str(c["group_id"])]
                    for c in model["predictions"]))
    except (KeyError, TypeError, AttributeError, ValueError):
        return False


def coverage(groups):
    reds = [set(group["red_balls"]) for group in groups]
    overlaps = [len(a & b) for a, b in combinations(reds, 2)]
    return dict(blue_count=len({g["blue_ball"] for g in groups}),
                max_overlap=max(overlaps), overlap_squares=sum(n*n for n in overlaps),
                red_count=len(set.union(*reds)))


def optimal_groups(options):
    def score(groups):
        m = coverage(groups)
        return (-m["blue_count"], m["max_overlap"], m["overlap_squares"],
                -m["red_count"], tuple(g["candidate_id"] for g in groups))
    valid = (groups for groups in product(*(options[k] for k in sorted(options)))
             if len({tuple(g["red_balls"]) for g in groups}) == 5)
    return list(min(valid, key=score))


def controls(plan, period):
    rng = Random("ssq-v5:" + period)
    groups = []
    while len(groups) < 5:
        reds = sorted(f"{n:02d}" for n in rng.sample(range(1, 34), 6))
        if any(g["red_balls"] == reds for g in groups):
            continue
        groups.append(dict(group_id=len(groups)+1, red_balls=reds, blue_ball=f"{rng.randint(1,16):02d}",
                           strategy="均匀随机", description="按期号固定种子，从全号码空间抽取"))
    return [dict(model_id=mid, model_name=name, predictions=picks, coverage=coverage(picks))
            for mid, name, picks in (("algorithm", "程序穷举", optimal_groups(plan["options"])),
                                     ("random", "随机基准", groups))]


def prize(red, blue):
    """Regular tiers only. Special promotions require separate draw metadata."""
    return ((6, 6, 6, 5, 4, 3, 1) if blue else (0, 0, 0, 0, 5, 4, 2))[red]
