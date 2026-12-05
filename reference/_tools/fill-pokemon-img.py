# -*- coding: utf-8 -*-
"""VOW-064：给 pokemon-data.json 1025 条补 img 外链（PokeAPI 官方画），不下载图片。

用法:
    python fill-pokemon-img.py            # 填充 img 并落盘（幂等）
    python fill-pokemon-img.py --check    # 抽样 20 条 HEAD 校验
"""

import argparse
import io
import json
import os
import sys
import urllib.error
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DST = os.path.normpath(os.path.join(HERE, "..", "pokemon-data.json"))
ART = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/%d.png"
FALLBACK = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/%d.png"
SAMPLE = [1, 25, 150, 151, 152, 251, 385, 386, 493, 494, 649, 650, 809, 810, 890, 891, 905, 906, 1000, 1025]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"


def load():
    return json.loads(io.open(DST, encoding="utf-8").read())


def build(doc):
    for p in doc["pokemon"]:
        p["img"] = ART % int(p["id"])
    return doc


def dump(doc):
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"


def fill():
    raw = io.open(DST, encoding="utf-8").read()
    doc = json.loads(raw)
    old_ids = [p["id"] for p in doc["pokemon"]]
    build(doc)
    text = dump(doc)
    io.open(DST, "w", encoding="utf-8", newline="\n").write(text)

    # 证明除 img 外零改动：把插入的 ,"img":"..." 全部删掉应还原原文
    import re
    stripped = re.sub(r',"img":"https://raw\.githubusercontent\.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/\d+\.png"', "", text[:-1])
    print("count", len(doc["pokemon"]), "ids_same", old_ids == [p["id"] for p in doc["pokemon"]])
    print("img_filled", sum(1 for p in doc["pokemon"] if p.get("img")), "/", len(doc["pokemon"]))
    print("bytes", len(raw.encode("utf-8")), "->", len(text.encode("utf-8")))
    print("restore_equals_original", stripped == raw.rstrip("\n"))


def check():
    doc = load()
    by_id = {p["id"]: p for p in doc["pokemon"]}
    ok = 0
    for i in SAMPLE:
        p = by_id.get(i)
        if not p or not p.get("img"):
            print("MISS", i)
            continue
        code = head(p["img"])
        if code != 200:
            code2 = head(FALLBACK % i)
            print(i, p["name"], "artwork", code, "fallback", code2)
            if code2 == 200:
                ok += 1
            continue
        ok += 1
        print(i, p["name"], p["img"], code)
    print("HEAD 200:", ok, "/", len(SAMPLE))


PROXY = None


def head(url):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})) if PROXY else urllib.request.build_opener()
    try:
        with opener.open(req, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--proxy", default=None, help="如 http://127.0.0.1:10808（本机 DNS 被污染时用）")
    args = ap.parse_args()
    global PROXY
    PROXY = args.proxy
    if args.check:
        check()
    else:
        fill()


if __name__ == "__main__":
    main()
