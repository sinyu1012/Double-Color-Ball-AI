"""One pre-registered comparison. Pure standard library. No generation at scoring time."""
import hashlib
import json
import math
import random
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOCK = "a9db1c81fb630a41de17f0a1c45fb883dfbc94918cae75f83ec3cd7bccbd9357"
BASE = "https://www.cwl.gov.cn"
ANCHOR = ["2026144", "2026-12-15", "10 13 27 30 31 32 08"]
ARMS = ("model", "random")
LIMIT = 100


def ticket(line):
    nums = [int(x) for x in line.split()]
    if (len(nums) != 7 or nums[:6] != sorted(set(nums[:6])) or
            not 1 <= nums[0] <= nums[5] <= 33 or not 1 <= nums[6] <= 16):
        raise ValueError("Invalid red/blue combination")
    return frozenset(nums[:6]), nums[-1]


def load_lock(raw):
    if hashlib.sha256(raw).hexdigest() != LOCK:
        raise ValueError("Registration changed")
    doc = json.loads(raw)
    arms = [[ticket(line) for line in doc[key]] for key in ARMS]
    for arm in arms:
        if len(arm) != 20 or len({r for r, _ in arm}) != 20:
            raise ValueError("Expected 20 distinct red sets")
    rng = random.Random(doc["seed"])
    expected = []
    while len(expected) < 20:
        red = frozenset(rng.sample(range(1, 34), 6))
        if red not in [r for r, _ in expected]:
            expected.append((red, rng.randint(1, 16)))
    if arms[1] != expected:
        raise ValueError("Random control changed")
    return arms


def fetch():
    rows, total = [], None
    for page in range(1, 4):
        url = (BASE + "/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice?name=ssq"
               "&issueStart=2026144&issueEnd=2027999&pageNo=" + str(page)
               + "&pageSize=100&systemType=PC")
        request = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0", "Referer": BASE + "/ygkj/wqkjgg/ssq/"})
        with urllib.request.urlopen(request, timeout=25) as response:
            doc = json.load(response)
        if doc["state"] != 0 or total not in (None, doc["total"]):
            raise ValueError("Unstable source pages")
        total = doc["total"]
        for item in doc["result"]:
            if item["name"] != "双色球":
                raise ValueError("Unexpected game")
            rows.append([item["code"], item["date"][:10],
                         item["red"].replace(",", " ") + " " + item["blue"]])
        if len(rows) == total:
            return sorted(rows)
    raise ValueError("Incomplete official history")


def parse_chart(html):
    rows = []
    clean = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", clean, re.S):
        cols = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cols) >= 9 and re.fullmatch(r"[0-9]{5}", cols[0]):
            rows.append(["20" + cols[0], cols[-1], " ".join(cols[1:8])])
    return sorted(rows)


def source():
    try:
        return fetch(), "中国福彩网"
    except (OSError, json.JSONDecodeError, UnicodeError) as error:
        # No fallback for a draw conflict or an incomplete set of official pages.
        print(f"::warning::CWL unavailable ({type(error).__name__}, HTTP {getattr(error, 'code', '-')})")
    url = "https://datachart.500.com/ssq/history/newinc/history.php?start=26144&end=27999"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        return parse_chart(response.read().decode("ascii", "ignore")), "500彩票网"


def reconcile(rows, saved, today):
    if not rows or rows[0] != ANCHOR:
        raise ValueError("Missing pre-registration anchor")
    previous, last, _ = ANCHOR
    result = []
    for code, day, balls in rows[1:LIMIT+1]:
        when = date.fromisoformat(day)
        ticket(balls)
        expected = (str(int(previous)+1) if day[:4] == last[:4]
                    else str(int(last[:4])+1) + "001")
        if (code != expected or code[:4] != day[:4] or not last < day <= today
                or (day[:4] != last[:4] and
                    (last[5:7] != "12" or day[5:7] != "01"))):
            raise ValueError("Nonconsecutive or invalid draw: " + code)
        result.append([code, when.isoformat(), balls])
        previous, last = code, day
    if result[:len(saved)] != saved:
        raise ValueError("Prior results differ. Keep the ledger for review.")
    return result


def score(arm, actual):
    red, blue = actual
    hits = [(len(r & red), b == blue) for r, b in arm]
    return (int((6, False) in hits), int(any(r >= 4 or b for r, b in hits)),
            sum(r for r, _ in hits), sum(b for _, b in hits))


def compare(pairs):
    wins = sum(a > b for a, b in pairs)
    losses = sum(a < b for a, b in pairs)
    n = wins + losses
    p = sum(math.comb(n, j) for j in range(wins, n+1)) / 2**n
    stable = (len(pairs) == LIMIT and p < .05 and
              all(sum(a-b for a, b in pairs[start:start+50]) > 0 for start in [0, 50]))
    return wins, losses, p, stable


def report(arms, draws, sources=None):
    sources = sources or {}
    results = [[score(arm, ticket(row[2])) for arm in arms] for row in draws]
    n = len(results)
    pairs = [(x[0], y[0]) for x, y in results]
    w, l, p, superior = compare(pairs)
    lines = ["# 双色球 · 固定 20 组对照 20 组", "",
             f"已核验 **{n}/100 期**，起点为 2026145 期。"
             + (f"最新计入 {draws[-1][0]} 期。" if n else "等待首期开奖。"), "",
             "两边各固定 20 组，100 期内不换号、不补选。只使用同一组 6 红全中且蓝球未中的结果判定二等奖。", "",
             "[锁定号码与规则](lock.json) · [逐期开奖底表](draws.json) · [中国福彩网](https://www.cwl.gov.cn/ygkj/wqkjgg/ssq/) · [500彩票网](https://datachart.500.com/ssq/history/newinc/history.php?start=26144&end=27999)", "",
             "| 方案 | 中二等奖期数 | 二等奖期率 | 中常规奖期数 | 组均红球 | 蓝球命中组数 |",
             "|---|---:|---:|---:|---:|---:|"]
    for j, name in enumerate(["5.0 去重组", "固定随机组"]):
        s, any_win, reds, blues = [sum(r[j][i] for r in results) for i in range(4)]
        rate = f"{s/n:.2%}" if n else "—"
        avg = f"{reds/(20*n):.3f}" if n else "—"
        lines.append(f"| {name} | {s} | {rate} | {any_win} | {avg} | {blues} |")
    lines.extend(["", f"按二等奖逐期比较，实验组独中 {w} 期，随机组独中 {l} 期，平局 {n-w-l} 期。"])
    if n == LIMIT:
        lines.extend(["", f"最终单侧精确配对检验 p = {p:.6g}。"
                      + ("达到预先约定的稳定领先标准。" if superior else "未达到预先约定的稳定领先标准。")])
    else:
        lines.extend(["", "尚未达到 100 期，不作显著性结论。"])
    lines.extend(["", "## 每十期对照", "", "每项均按实验组 / 随机组排列。", "",
                  "| 期号范围 | 期数 | 二等奖期数 | 常规奖期数 |", "|---|---:|---:|---:|"])
    for i in range(0, n, 10):
        block = results[i:i+10]
        totals = [" / ".join(str(sum(row[j][k] for row in block)) for j in range(2)) for k in range(2)]
        lines.append(f"| {draws[i][0]}–{draws[i+len(block)-1][0]} | {len(block)} | {totals[0]} | {totals[1]} |")
    lines.extend(["", "## 判定规则", "",
                  "实验组取 2026144 期 5.0 验证存档，按模型和组号顺序用已提交的 diversify 去除重复红球组合。"
                  "随机组用锁定种子均匀抽取，不允许组间红球组合完全重复。各组最后一位是蓝球。", "",
                  "主指标为每期至少中一次二等奖。只在第 100 期做一次单侧精确 McNemar 检验，"
                  "要求 p < 0.05 且前后各 50 期实验组的二等奖命中期数都更多。无独中期时 p 记为 1。"
                  "十期分段、常规一至六等奖、红蓝球命中仅作描述，不计特别奖。", "",
                  "## 逐期记录", "", "组号按锁定清单从 1 开始，括号内为命中红球数+蓝球数。", "",
                  "| 期号 | 日期 | 开奖号码 | 实验组最多红球 | 随机组最多红球 | 实验组二等奖组号 | 随机组二等奖组号 | 来源 |",
                  "|---|---|---|---|---|---|---|---|"])
    for code, day, balls in reversed(draws):
        r, b = ticket(balls)
        best, seconds = [], []
        for arm in arms:
            hits = [(len(x & r), int(y == b)) for x, y in arm]
            idx = max(range(len(hits)), key=lambda k: hits[k])
            best.append(f"{idx+1} ({hits[idx][0]}+{hits[idx][1]})")
            seconds.append("、".join(str(i) for i,h in enumerate(hits,1) if h==(6,0)) or "—")
        lines.append("| " + " | ".join([code, day, balls, *best, *seconds, sources.get(code, "—")]) + " |")
    return "\n".join(lines) + "\n"


def main():
    arms = load_lock((ROOT / "lock.json").read_bytes())
    ledger = ROOT / "draws.json"
    saved = json.loads(ledger.read_bytes())
    if len(saved) == LIMIT:
        print("100/100 complete")
        return
    today = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
    rows, name = source()
    draws = reconcile(rows, saved, today)
    provenance = ROOT / "sources.json"
    sources = json.loads(provenance.read_bytes())
    if set(sources) != {r[0] for r in saved}:
        raise ValueError("Missing source record")
    for code, _, _ in draws[len(saved):]:
        sources[code] = name
    text = report(arms, draws, sources)
    for path, body in [(ledger, json.dumps(draws, indent=2)+"\n"),
                       (provenance, json.dumps(sources, ensure_ascii=False, indent=2)+"\n"),
                       (ROOT/"README.md", text)]:
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(body.encode())
        tmp.replace(path)
    print(f"Verified {len(draws)}/100 draws")


if __name__ == "__main__":
    main()
