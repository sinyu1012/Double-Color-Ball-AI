"""Generate static draw pages and settle verified pre-draw records. Standard library."""
import argparse
import json
import re
import shutil
import urllib.error
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

from experiment import CONTROL_VERSIONS, GENERATOR_VERSION, PROMPT_PATH, prize

HOME = "https://ssq.sinyu1012.cn"
CWL = "https://www.cwl.gov.cn"
SH = timezone(timedelta(hours=8))
ROOT = Path(__file__).resolve().parent
TIERS = "无一二三四五六"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def save(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf8")
    tmp.replace(path)


def numbers(row):
    red, blue = row["red_balls"], row["blue_ball"]
    if (not isinstance(red, list) or len(red) != 6 or len(set(red)) != 6
            or not all(isinstance(n, str) and re.fullmatch(r"0[1-9]|[12]\d|3[0-3]", n) for n in red)
            or not isinstance(blue, str) or not re.fullmatch(r"0[1-9]|1[0-6]", blue)):
        raise ValueError("Invalid 6+1")
    return sorted(red), blue


def official(first):
    result = {}
    for page in range(1, 50):
        url = (CWL + "/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice?name=ssq"
               f"&issueStart=20{first}&issueEnd=2099999&pageNo={page}&pageSize=100&systemType=PC")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                     "Referer": CWL+"/ygkj/wqkjgg/ssq/"})
        with urllib.request.urlopen(req, timeout=20) as response:
            doc = json.load(response)
        if doc["state"] != 0 or not doc["result"]:
            raise ValueError("CWL data unavailable")
        for item in doc["result"]:
            if item["name"] != "双色球" or not re.fullmatch(r"20\d{5}", item["code"]):
                raise ValueError("Unexpected game or period")
            key = item["code"][2:]
            source = item["detailsLink"]
            if not re.fullmatch(r"/c/\d{4}/\d\d/\d\d/\d+\.shtml", source):
                raise ValueError("Unexpected CWL link")
            prices = {str(g["type"]): int(g["typemoney"]) for g in item["prizegrades"]
                      if g["type"] in range(1, 7) and str(g["typemoney"]).isdigit()
                      and int(g["typemoney"]) > 0}
            row = dict(date=item["date"][:10], red_balls=item["red"].split(","),
                       blue_ball=item["blue"], prices=prices, source=source)
            numbers(row)
            date.fromisoformat(row["date"])
            result[key] = row
        if len(result) == doc["total"]:
            return result
    raise ValueError("Incomplete CWL pages")


def refresh(cache, first):
    rows = read(cache) if cache.exists() else {}
    start = sorted(rows)[-10] if len(rows) > 10 else first
    for key, row in official(start).items():
        if key in rows:
            old = rows[key]
            if numbers(old) != numbers(row) or row["date"] != old["date"]:
                raise ValueError(f"Official draw changed: {key}")
            row["prices"] = {**old["prices"], **row["prices"]}
        rows[key] = row
    save(cache, json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=2)+"\n")
    return rows


def settle(record, draw):
    """No synthetic draws, post-draw records, self-reported scores or silent zeroes."""
    p = record["target_period"]
    if (record.get("data_source") not in (None, "live") or record.get("generator_version") not in ("4.1","4.2",*CONTROL_VERSIONS)
            or record.get("prediction_date") != draw["date"] or not record.get("generated_at")):
        return None
    stamp = datetime.fromisoformat(record["generated_at"].replace("Z", "+00:00"))
    cutoff = datetime.fromisoformat(draw["date"]+"T21:15:00+08:00")
    if stamp.tzinfo is None or stamp >= cutoff:
        return None
    if record.get("actual_result") and numbers(record["actual_result"]) != numbers(draw):
        raise ValueError(f"Archive mismatch {p}")
    reds, blue = numbers(draw)
    entrants = {}
    for source in ("models", "controls"):
        for model in record.get(source, []):
            key = model["model_id"]
            if (model.get("data_source") or key in entrants or
                    not re.fullmatch(r"[\w.-]+", key)):
                raise ValueError(f"Unexpected entrant {p}")
            if source == "models":
                if (model.get("validation_status") != "passed" or model.get("target_period") != p
                        or model.get("prediction_date") != draw["date"] or key in ("algorithm", "random")):
                    continue
            elif key not in ("algorithm","random") or record["generator_version"] not in CONTROL_VERSIONS:
                continue
            groups = sorted(model["predictions"], key=lambda g:g["group_id"])
            if [g["group_id"] for g in groups] != list(range(1,6)):
                raise ValueError(f"Invalid group ids {p}")
            tickets = []
            for g in groups:
                r, b = numbers(g)
                hit = len(set(r) & set(reds))
                tier = prize(hit, b == blue)
                amount = draw["prices"].get(str(tier)) if tier else 0
                tickets.append(dict(r=r, b=b, hit=hit, blue=int(b == blue), tier=tier, amount=amount))
            if len({tuple(t["r"]) for t in tickets}) != 5:
                raise ValueError(f"Duplicate combinations {p}")
            paid = None if any(t["amount"] is None for t in tickets) else sum(t["amount"] for t in tickets)
            entrants[key] = dict(name=model["model_name"], tickets=tickets, paid=paid,
                                 reds=sum(t["hit"] for t in tickets), blues=sum(t["blue"] for t in tickets),
                                 tiers=[t["tier"] for t in tickets if t["tier"]])
    if not entrants:
        return None
    return dict(period=p, date=draw["date"], time=stamp.astimezone(SH).isoformat(),
                version=record["generator_version"], entrants=entrants)


def balls(red, blue, draw=None):
    return "".join(f'<span class="orb {color} {state}">{ball}</span>'
                   for ball, color, state in
                   [(b, "red", "dim" if draw and b not in draw["red_balls"] else "") for b in red]
                   + [(blue, "blue", "dim" if draw and blue != draw["blue_ball"] else "")])


def money(value):
    return "待核" if value is None else f"{value:,} 元"


def shell(path, title, desc, body):
    canonical = HOME + path
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | 双色球实测档案</title><meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{canonical}"><meta property="og:url" content="{canonical}">
<meta property="og:title" content="{escape(title)}"><meta property="og:description" content="{escape(desc)}">
<link rel="stylesheet" href="/css/results.css?v=6"><link rel="icon" href="/favicon.svg">
<script defer src="/visits.js"></script></head>
<body class="archive"><main><nav><a href="/">← 双色球首页</a><a href="/#performance">AI 实测榜</a><a href="/draws/">全部期次</a></nav>
{body}
<footer>仅作数据观察。盈亏为常规奖税前模拟，不含特别奖与派奖。历史成绩不能保证未来表现。</footer>
</main></body></html>"""


def detail(p, draw, result, before, after):
    red, blue = numbers(draw)
    day = draw["date"]
    title = f"双色球第 20{p} 期开奖结果与号码分析" if not result else f"双色球第 20{p} 期开奖号码与 AI 命中明细"
    desc = f"{day} 开奖，红球 {'、'.join(red)}，蓝球 {blue}。"
    total = sum(map(int, red))
    odd = sum(int(x)%2 for x in red)
    zones = Counter((int(x)-1)//11 for x in red)
    shape = " · ".join(str(zones[i]) for i in range(3))
    desc += f"红球和值 {total}，奇偶比 {odd}:{6-odd}。"
    chunks = [f'<article class="panel"><small>{day}　/　双色球</small><h1>{title}</h1>'
              f'<div class="orbs">{balls(red,blue)}</div>'
              f'<p>红球和值 <b>{total}</b>　奇偶比 <b>{odd}:{6-odd}</b>　跨度 <b>{int(red[-1])-int(red[0])}</b></p>'
              f'<p>三区分布（01–11 / 12–22 / 23–33）为 {shape}</p>']
    if before:
        prev, earlier = before[-1]
        same = sorted(set(red) & set(earlier["red_balls"]))
        counts = Counter(b for _, row in before for b in row["red_balls"])
        repeat = "、".join(same) if same else "无"
        chunks.append(f'<p>与上期重复的红球为 {repeat}。本期蓝球与上期{"相同" if blue==earlier["blue_ball"] else "不同"}。</p>'
                      f'<details><summary>本期红球在此前 {len(before)} 期出现的次数</summary><p>'
                      + "　".join(f"{r} 球 {counts[r]} 次" for r in red) + "</p></details>")
    if draw["source"]:
        chunks.append(f'<p><a rel="noopener" href="{CWL}{draw["source"]}">核对中国福彩网原始公告 ↗</a></p></article>')
    else:
        chunks.append(f'<p>站内开奖源，官方奖金待核。<a href="https://datachart.500.com/ssq/history/newinc/history.php?start={p}&amp;end={p}">查看开奖来源 ↗</a></p></article>')
    if result:
        stamp = result['time'][:19].replace('T',' ')
        chunks.append(f'<section class="panel"><h2>开奖前记录 · v{result["version"]}</h2>'
                      f'<p>生成于 {stamp}（北京时间）。每组一注，亮色为命中号码。</p>')
        for key,m in result["entrants"].items():
            name = escape(m["name"])
            net = None if m["paid"] is None else m["paid"]-10
            chunks.append(f'<details class="entry" open><summary>{name}　模拟盈亏 {money(net)}</summary>'
                          f'<p>投入 10 元 · 奖金 {money(m["paid"])} · 红球合计 {m["reds"]} 个 · 蓝球 {m["blues"]} 组</p>')
            for i,t in enumerate(m["tickets"],1):
                tier = TIERS[t["tier"]] + "等奖 · " + money(t["amount"]) if t["tier"] else "未中常规奖"
                chunks.append(f'<div class="pick"><span>第 {i} 组</span><div class="orbs">{balls(t["r"],t["b"],draw)}</div>'
                              f'<span>{t["hit"]} 红 + {t["blue"]} 蓝　{tier}</span></div>')
            chunks.append("</details>")
        chunks.append("</section>")
    else:
        chunks.append('<section class="panel"><h2>本期 AI 实测</h2><p>没有通过核验的开奖前记录。本期不计入排行榜和模拟盈亏。</p></section>')
    chunks.append('<section class="panel"><h2>常规奖单注金额</h2><div class="prizes">' +
                  "".join(f'<div>{TIERS[i]}等奖<b>{money(draw["prices"].get(str(i)))}</b></div>' for i in range(1,7)) +
                  '</div><p>待核表示没有可用的单注金额。模拟每注只计最高常规奖级。</p></section><nav>')
    for label,target in [("← 上期",before[-1][0] if before else None),("下期 →",after)]:
        if target:
            chunks.append(f'<a href="/draws/20{target}/">{label} 20{target}</a>')
    chunks.append('</nav>')
    return shell(f"/draws/20{p}/",title,desc,"".join(chunks))


def build(data, draws, dest):
    archive = read(data / "predictions_history.json")["predictions_history"]
    current = read(data / "ai_predictions.json")
    results = {}
    for r in archive+[current]:
        p = r["target_period"]
        if p in draws:
            item = settle(r, draws[p])
            if item:
                if p in results and results[p] != item:
                    raise ValueError("Conflicting records: "+p)
                results[p] = item
    pages = sorted(draws.items())
    links, feed = [], []
    for i,(p,d) in enumerate(pages):
        if not re.fullmatch(r"\d{5}",p) or (d["source"] and not re.fullmatch(r"/c/\d{4}/\d\d/\d\d/\d+\.shtml",d["source"])):
            raise ValueError("Invalid path")
        date.fromisoformat(d["date"])
        item = results.get(p)
        html = detail(p,d,item,pages[max(0,i-30):i],pages[i+1][0] if i+1<len(pages) else None)
        save(dest/f"draws/20{p}/index.html",html)
        links.append(f'<a class="issue" href="/draws/20{p}/" data-real="{int(bool(item))}">'
                     f'<b>20{p} 期</b> <time>{d["date"]}</time><span>{"AI 实测" if item else "开奖"}</span></a>')
        if item:
            for m in item["entrants"].values():
                del m["tickets"]
            feed.append(item)
    body = (f'<section class="panel"><small>开奖档案</small><h1>双色球历期开奖与 AI 实测</h1>'
            f'<p>{len(pages)} 期开奖 · {len(results)} 期有可核验的开奖前记录</p>'
            '<label><input type="checkbox" id="verified"> 只看 AI 实测</label>'
            '<div class="issues">' + "".join(reversed(links)) + '</div></section>')
    save(dest/"draws/index.html",shell("/draws/","双色球历史开奖号码与逐期 AI 实测","按期号查询开奖、奖金与预测实测明细。",body))
    save(dest/"draws/results.json",json.dumps(dict(records=feed,latest=pages[-1][0]),ensure_ascii=False,separators=(",",":")))
    latest = [dict(period=p, date=d["date"], red_balls=d["red_balls"], blue_ball=d["blue_ball"])
              for p,d in reversed(pages[-10:])]
    save(dest/"draws/latest.json",json.dumps(latest,separators=(",",":")))
    save(dest/"performance/index.html", (ROOT/"performance/index.html").read_text(encoding="utf8"))
    paths = ["/","/draws/"] + [f"/draws/20{p}/" for p,_ in reversed(pages)]
    save(dest/"sitemap.xml",'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
         + "".join(f"<url><loc>{HOME}{p}</loc></url>\n" for p in paths) + "</urlset>\n")
    return len(pages),len(results)


def with_local_draws(data, official_draws):
    combined = official_draws.copy()
    for row in read(data/"lottery_history.json")["data"]:
        p = row["period"]
        red,blue = numbers(row)
        if p in combined:
            if combined[p]["date"] != row["date"] or numbers(combined[p]) != (red,blue):
                raise ValueError(f"Conflicting draw {p}")
        else:
            combined[p] = dict(date=row["date"],red_balls=red,blue_ball=blue,prices={},source="")
    return combined


def static_files(data, dest):
    home = (ROOT/"index.html").read_text(encoding="utf8")
    prompt = (ROOT/PROMPT_PATH).read_text(encoding="utf8")
    save(dest/"index.html", home.replace("{{GENERATOR_VERSION}}", GENERATOR_VERSION)
         .replace("{{PROMPT_TEMPLATE}}", escape(prompt, quote=False)))
    for name in ("robots.txt", "visits.js", "favicon.ico", "favicon.svg",
                 "js/app.js", "js/components.js", "js/results.js", "js/data-loader.js",
                 "css/results.css", "css/style.css"):
        (dest/name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/name, dest/name)
    (dest/"data").mkdir(exist_ok=True)
    for name in ("lottery_history.json", "ai_predictions.json", "predictions_history.json", "lottery_data.json"):
        shutil.copyfile(data/name, dest/"data"/name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--data", type=Path, default=ROOT/"data")
    cli.add_argument("--cache", type=Path, default=ROOT/"data/draw_prizes.json")
    cli.add_argument("--dest", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--site", action="store_true", help="Include homepage, assets and public data")
    args = cli.parse_args()
    try:
        rows = refresh(args.cache, "25091") if args.refresh else read(args.cache)
    except (OSError, json.JSONDecodeError) as error:
        print(f"::warning::CWL unavailable ({type(error).__name__}), using verified cache and pending draw data")
        rows = read(args.cache)
    rows = with_local_draws(args.data, rows)
    print("draw pages, verified periods:", build(args.data, rows, args.dest))
    if args.site:
        static_files(args.data, args.dest)
