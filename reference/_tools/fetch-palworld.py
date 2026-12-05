# -*- coding: utf-8 -*-
"""抓取 op.gg 幻兽帕鲁图鉴（zh-cn）→ datas/reference/palworld-data.json

用法:
    python fetch-palworld.py            # 全量（断点续抓）
    python fetch-palworld.py --limit 5  # 只抓前 5 条，便于试跑
    python fetch-palworld.py --out X.json

特性:
    - 自带 UA；请求间隔 >= 0.5s；每条失败重试 2 次
    - 每抓 10 条落一次盘，重跑自动跳过已有 id（断点续抓）
    - 连续失败写入 failures 清单，脚本末尾打印并可 --failures 指定落盘路径
    - 只读网络、只写本地 json，不碰 site
"""

import argparse
import gzip
import html as htmlmod
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
LIST_URL = "https://op.gg/zh-cn/palworld/pals"
DETAIL = "https://op.gg/zh-cn/palworld/pals/%s"
PASSIVE_LIST = "https://op.gg/zh-cn/palworld/skills/passive"
PASSIVE_DETAIL = "https://op.gg/zh-cn/palworld/skills/passive/%s"
PASSIVE_LIST = "https://op.gg/zh-cn/palworld/skills/passive"
PASSIVE_DETAIL = "https://op.gg/zh-cn/palworld/skills/passive/%s"
PASSIVE_LIST = "https://op.gg/zh-cn/palworld/skills/passive"
PASSIVE_DETAIL = "https://op.gg/zh-cn/palworld/skills/passive/%s"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.normpath(os.path.join(HERE, "..", "palworld-data.json"))
DEFAULT_PASSIVE_OUT = os.path.join(HERE, "palworld-passives.json")
DEFAULT_PASSIVE_OUT = os.path.join(HERE, "palworld-passives.json")
DEFAULT_PASSIVE_OUT = os.path.join(HERE, "palworld-passives.json")
RATE = 0.5
RETRY = 2
DEC = json.JSONDecoder()


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Encoding": "gzip",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return raw.decode("utf-8", "replace")


def payload_of(page):
    chunks = re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', page)
    return "".join(json.loads(c) for c in chunks)


def full_object(payload):
    """页面主对象：以 {"captureRateCorrect" 开头的那块（键按字母序）。"""
    anchors = ['{"captureRateCorrect"', '{"partnerSkillName"', '{"genusCategory"']
    for a in anchors:
        i = payload.find(a)
        if i >= 0:
            try:
                obj, _ = DEC.raw_decode(payload[i:i + 60000])
                if isinstance(obj, dict) and "name" in obj:
                    return obj
            except Exception:
                pass
    # 兜底：从 partnerSkillName 往前找起点逐个试
    i = payload.find('"partnerSkillName"')
    if i < 0:
        return None
    start = max(0, i - 15000)
    for m in re.finditer(r"\{", payload[start:i]):
        pos = start + m.start()
        try:
            obj, _ = DEC.raw_decode(payload[pos:pos + 60000])
        except Exception:
            continue
        if isinstance(obj, dict) and "partnerSkillName" in obj and "name" in obj:
            return obj
    return None


def compact_pal(payload):
    m = re.search(r'"currentPal":\{', payload)
    if not m:
        return {}
    i = payload.index("{", m.start())
    try:
        obj, _ = DEC.raw_decode(payload[i:i + 60000])
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def partner_desc(page, name):
    if not name:
        return ""
    i = page.find(">%s</p>" % name)
    if i < 0:
        return ""
    m = re.search(r'<p class="text-ui-text-secondary mt-1\.5 whitespace-pre-line[^"]*">(.*?)</p>', page[i:i + 4000], re.S)
    if not m:
        return ""
    txt = m.group(1).replace("<br/>", "\n").replace("<br />", "\n").replace("<br>", "\n")
    txt = re.sub(r"<[^>]+>", "", txt)
    return htmlmod.unescape(txt).replace("\r\n", "\n").strip()


def clean_type(name):
    if not name:
        return ""
    n = name.strip()
    if n.endswith("属性"):
        n = n[:-2]
    return n


def as_int(v):
    try:
        return int(v)
    except Exception:
        return None


def parse_page(page, slug):
    payload = payload_of(page)
    obj = full_object(payload) or {}
    comp = compact_pal(payload) or {}

    stats = comp.get("stats") if isinstance(comp.get("stats"), dict) else {}
    if not stats and isinstance(obj.get("stats"), dict):
        stats = obj["stats"]
    works = comp.get("works") if isinstance(comp.get("works"), list) else []
    if not works and isinstance(obj.get("works"), list):
        works = obj["works"]
    elements = comp.get("elements") if isinstance(comp.get("elements"), list) else []
    if not elements and isinstance(obj.get("elements"), list):
        elements = obj["elements"]

    types = [clean_type(e.get("name")) for e in elements if isinstance(e, dict) and e.get("name")]
    hp, atk = as_int(stats.get("hp")), as_int(stats.get("shotAttack"))
    df, work = as_int(stats.get("defense")), as_int(stats.get("craftSpeed"))
    parts = [v for v in (hp, atk, df, work) if isinstance(v, int)]
    total = sum(parts) if len(parts) == 4 else (sum(parts) if parts else None)

    work_list = [{"name": w.get("name"), "lv": as_int(w.get("level"))}
                 for w in works if isinstance(w, dict) and as_int(w.get("level"))]

    pname = obj.get("partnerSkillName") or ""
    pdesc = partner_desc(page, pname)
    if not pdesc:
        raw_desc = obj.get("partnerSkillDesc") or ""
        pdesc = re.sub(r"<[^>]+>", "", raw_desc).replace("\r\n", "\n").strip()

    idx = obj.get("index")
    suffix = obj.get("indexSuffix") or ""
    no = ("%03d%s" % (idx, suffix)) if isinstance(idx, int) and idx >= 0 else ""

    m = re.search(r'<meta property="og:image" content="([^"]+)"', page)
    img = htmlmod.unescape(m.group(1)) if m else ""
    img = img.split("?")[0]

    return {
        "id": slug,
        "no": no,
        "name": obj.get("name") or "",
        "en": "",
        "types": types,
        "rarity": obj.get("rarityName") or "",
        "stats": {"hp": hp, "atk": atk, "def": df, "work": work},
        "total": total,
        "work": work_list,
        "partner": {"name": pname, "desc": pdesc},
        "dex": (obj.get("desc") or "").replace("\r\n", "\n").strip(),
        "img": img,
        "link": DETAIL % slug,
    }


def list_slugs():
    page = fetch(LIST_URL)
    ld = json.loads(re.search(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S).group(1))
    il = [g for g in ld["@graph"] if g.get("@type") == "ItemList"][0]
    out = []
    for it in il["itemListElement"]:
        url = it.get("url") or ""
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        if slug:
            out.append((slug, it.get("name") or ""))
    return il.get("numberOfItems"), out, page


def passive_slugs(page):
    """列表页共 115 条：60 张卡带完整信息，其余 55 条只藏在 li hidden 里，
    统一只取 slug，名称/等级/效果走详情页。"""
    out = []
    seen = set()
    for m in re.finditer(r'href="/zh-cn/palworld/skills/passive/([^"#?]+)"', page):
        s = m.group(1)
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


def parse_passive(page, slug):
    m = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    name = htmlmod.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""

    rank = ""
    rm = re.search(r"等级[^0-9+\-]{0,8}([+\-]\d+)", page)
    if rm:
        rank = rm.group(1)

    scope = ""
    ti = page.find("<h1")
    head = page[ti:ti + 1200] if ti >= 0 else page[:1200]
    for sm in re.finditer(r"<span[^>]*>([^<]{1,8})</span>", head):
        cand = htmlmod.unescape(sm.group(1)).strip()
        if cand in ("帕鲁", "世界树", "变异", "传说"):
            scope = cand
            break

    effect = ""
    em = re.search(r'<p class="text-muted-foreground whitespace-pre-line text-sm">(.*?)</p>', page, re.S)
    if em:
        t = em.group(1).replace("<br/>", "\n").replace("<br />", "\n").replace("<br>", "\n")
        t = htmlmod.unescape(re.sub(r"<[^>]+>", "", t)).replace("\r\n", "\n")
        lines = [x.strip() for x in t.split("\n") if x.strip()]
        effect = "\n\n".join(lines)
    return {
        "slug": slug,
        "name": name,
        "rank": rank,
        "scope": scope,
        "effect": effect,
        "link": PASSIVE_DETAIL % slug,
    }


def run_passives(args):
    t0 = time.time()
    list_page = fetch(PASSIVE_LIST)
    slugs = passive_slugs(list_page)
    if args.limit:
        slugs = slugs[:args.limit]
    if args.limit:
        slugs = slugs[:args.limit]
    print("passive list slugs=%d" % len(slugs))

    done = {}
    if os.path.exists(args.passive_out):
        try:
            old = json.loads(io.open(args.passive_out, encoding="utf-8").read())
            done = {it["slug"]: it for it in old.get("items", [])}
            print("resume: 已有 %d 条" % len(done))
        except Exception:
            done = {}

    failures = []
    last = time.time()
    for n, slug in enumerate(slugs, 1):
        if slug in done:
            continue
        for attempt in range(RETRY + 1):
            wait = RATE - (time.time() - last)
            if wait > 0:
                time.sleep(wait)
            last = time.time()
            try:
                rec = parse_passive(fetch(PASSIVE_DETAIL % slug), slug)
                if not rec["name"] or not rec["effect"]:
                    raise ValueError("name/effect empty")
                done[slug] = rec
                break
            except Exception as e:
                if attempt == RETRY:
                    failures.append({"slug": slug, "error": "%s: %s" % (type(e).__name__, e)})
                else:
                    time.sleep(RATE)
        if n % 20 == 0:
            print("progress %d/%d, ok=%d, fail=%d, %.0fs" % (n, len(slugs), len(done), len(failures), time.time() - t0))
            save_passives(args.passive_out, done, len(slugs))

    save_passives(args.passive_out, done, len(slugs))
    if failures:
        io.open(args.failures, "w", encoding="utf-8").write(
            json.dumps(failures, ensure_ascii=False, indent=2) + "\n")
    print("passives done: items=%d expected=%d failures=%d elapsed=%.1fs" % (
        len(done), len(slugs), len(failures), time.time() - t0))


def save_passives(path, done, expected):
    items = [done[s] for s in done]
    items.sort(key=lambda x: (x.get("rank") or "", x.get("slug") or ""))
    doc = {
        "updated": time.strftime("%Y-%m-%d"),
        "source": "op.gg/zh-cn/palworld/skills/passive",
        "count": len(items),
        "expected": expected,
        "items": items,
    }
    io.open(path, "w", encoding="utf-8", newline="\n").write(
        json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--passives", action="store_true", help="改抓被动技能（115 条）")
    ap.add_argument("--passive-out", default=DEFAULT_PASSIVE_OUT)
    ap.add_argument("--failures", default=os.path.join(HERE, "palworld-fetch-failures.json"))
    args = ap.parse_args()

    if args.passives:
        return run_passives(args)

    t0 = time.time()
    expected, items, list_page = list_slugs()
    slugs = items[:args.limit] if args.limit else items
    print("list numberOfItems=%s slugs=%d" % (expected, len(slugs)))

    done = {}
    if os.path.exists(args.out):
        try:
            old = json.loads(io.open(args.out, encoding="utf-8").read())
            done = {p["id"]: p for p in old.get("pets", [])}
            print("resume: 已有 %d 条" % len(done))
        except Exception:
            done = {}

    failures = []
    fetched = 0
    last = time.time()
    for n, (slug, label) in enumerate(slugs, 1):
        if slug in done:
            continue
        ok = False
        for attempt in range(RETRY + 1):
            wait = RATE - (time.time() - last)
            if wait > 0:
                time.sleep(wait)
            last = time.time()
            try:
                page = fetch(DETAIL % slug)
                rec = parse_page(page, slug)
                if not rec["name"]:
                    raise ValueError("name empty")
                done[slug] = rec
                ok = True
                fetched += 1
                break
            except Exception as e:
                if attempt == RETRY:
                    failures.append({"id": slug, "label": label, "error": "%s: %s" % (type(e).__name__, e)})
                else:
                    time.sleep(RATE)
        if not ok:
            print("FAIL %s (%s)" % (slug, label))
        if n % 10 == 0:
            print("progress %d/%d, ok=%d, fail=%d, %.0fs" % (n, len(slugs), len(done), len(failures), time.time() - t0))
            save(args.out, done, expected)

    save(args.out, done, expected)
    if failures:
        io.open(args.failures, "w", encoding="utf-8").write(
            json.dumps(failures, ensure_ascii=False, indent=2) + "\n")
    print("done: pets=%d expected=%s failures=%d elapsed=%.1fs" % (
        len(done), expected, len(failures), time.time() - t0))
    if failures:
        print("failures -> %s" % args.failures)


def save(path, done, expected):
    pets = list(done.values())
    pets.sort(key=lambda p: (p.get("no") or "999", p.get("id") or ""))
    doc = {
        "updated": time.strftime("%Y-%m-%d"),
        "source": "op.gg/zh-cn/palworld",
        "count": len(pets),
        "expected": expected,
        "pets": pets,
    }
    io.open(path, "w", encoding="utf-8", newline="\n").write(
        json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
