#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""跨文件引用体检：traits / skills / vows 三库的绑定是否闭合。

用法：
    python datas\\_tools\\check-bindings.py
    python datas\\_tools\\check-bindings.py --data-dir <另一个 datas 目录>

只读，不写任何文件。查五项：
  1. traits[].pokemons / traits[].hiddenPokemons：纯数字编号且存在于 vow-data.json
  2. skills[].learners：纯数字编号且存在于 vow-data.json
  3. vows[].ability / vows[].hiddenAbility：非空时必须是某条 traits[].name
  4. vows[].ability 非空则 abilityEffect 不得为空；hiddenAbility 同理
  5. 反向一致性（仅 WARN）：天禀 pokemons/hiddenPokemons 里的编号，
     其精灵的 ability/hiddenAbility 却不是这条天禀

输出：每个问题一行，末尾汇总；fail > 0 退出码 1。
"""

import argparse
import io
import json
import os
import re
import sys

DIGITS = re.compile(r"^\d+$")

VOW_FILE = "vow-data.json"
TRAIT_FILE = "traits-data.json"
SKILL_FILE = "skills-data.json"

fail_count = 0
warn_count = 0


def emit(level, src, rec, field, value, reason):
    global fail_count, warn_count
    if level == "FAIL":
        fail_count += 1
    else:
        warn_count += 1
    print("%s %s %s %s :: %s :: %s" % (level, src, rec, field, value, reason))


def label(rec, index):
    rid = rec.get("id")
    name = rec.get("name")
    if rid and name:
        return "%s(%s)" % (rid, name)
    if rid:
        return str(rid)
    return "#%d" % index


def load(game_dir, filename):
    path = os.path.join(game_dir, filename)
    with io.open(path, "r", encoding="utf-8") as f:
        return json.load(f), path


def check_number_list(src, rec, rec_label, field, items, vow_ids):
    """pokemons / hiddenPokemons / learners 共用：纯数字 + 编号存在。"""
    if items is None:
        return
    if not isinstance(items, list):
        emit("FAIL", src, rec_label, field, repr(items), "字段不是数组")
        return
    for i, item in enumerate(items):
        where = "%s[%d]" % (field, i)
        if not isinstance(item, str):
            emit("FAIL", src, rec_label, where, repr(item), "不是字符串")
            continue
        if not DIGITS.match(item):
            emit("FAIL", src, rec_label, where, item, "不是纯数字编号（疑似写成名字）")
            continue
        if item not in vow_ids:
            emit("FAIL", src, rec_label, where, item, "编号在 vow-data.json 中不存在")


def main():
    ap = argparse.ArgumentParser(description="Vowmon 跨文件引用体检（只读）")
    ap.add_argument("--data-dir", default=None,
                    help="datas 目录，默认取脚本所在目录的上一级")
    args = ap.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = args.data_dir or os.path.dirname(script_dir)
    game_dir = os.path.join(data_dir, "game")

    try:
        vow_doc, vow_path = load(game_dir, VOW_FILE)
        trait_doc, trait_path = load(game_dir, TRAIT_FILE)
        skill_doc, skill_path = load(game_dir, SKILL_FILE)
    except Exception as exc:  # 文件缺失 / JSON 坏
        sys.stderr.write("ERROR 读取数据失败（%s）: %s\n" % (game_dir, exc))
        return 2

    vows = vow_doc.get("vows") or []
    traits = trait_doc.get("traits") or []
    skills = skill_doc.get("skills") or []

    vow_by_id = {}
    for i, v in enumerate(vows):
        vid = v.get("id")
        if vid:
            vow_by_id[vid] = v
    vow_ids = set(vow_by_id)
    trait_names = {t.get("name") for t in traits if t.get("name")}

    # 1. traits 的 pokemons / hiddenPokemons
    for i, t in enumerate(traits):
        lb = label(t, i)
        check_number_list(TRAIT_FILE, t, lb, "pokemons", t.get("pokemons"), vow_ids)
        check_number_list(TRAIT_FILE, t, lb, "hiddenPokemons", t.get("hiddenPokemons"), vow_ids)

    # 2. skills 的 learners
    for i, s in enumerate(skills):
        lb = label(s, i)
        check_number_list(SKILL_FILE, s, lb, "learners", s.get("learners"), vow_ids)

    # 3 + 4. vows 的天禀名与配套文案
    for i, v in enumerate(vows):
        lb = label(v, i)
        for ab_field, eff_field in (("ability", "abilityEffect"),
                                    ("hiddenAbility", "hiddenAbilityEffect")):
            ab = (v.get(ab_field) or "").strip()
            eff = (v.get(eff_field) or "").strip()
            if ab and ab not in trait_names:
                emit("FAIL", VOW_FILE, lb, ab_field, ab, "天禀名在 traits-data.json 中不存在")
            if ab and not eff:
                emit("FAIL", VOW_FILE, lb, eff_field, "", "天禀非空但配套效果文案为空")

    # 5. 反向一致性（只 WARN）
    for i, t in enumerate(traits):
        tname = t.get("name")
        if not tname:
            continue
        lb = label(t, i)
        for list_field, ab_field in (("pokemons", "ability"),
                                     ("hiddenPokemons", "hiddenAbility")):
            for pid in (t.get(list_field) or []):
                if pid not in vow_by_id:
                    continue
                actual = (vow_by_id[pid].get(ab_field) or "").strip()
                if actual != tname:
                    emit("WARN", TRAIT_FILE, lb, list_field, pid,
                         "该编号精灵的 %s 是「%s」，不是「%s」" % (ab_field, actual, tname))

    print("checked: vows=%d traits=%d skills=%d  fail=%d  warn=%d"
          % (len(vows), len(traits), len(skills), fail_count, warn_count))
    return 1 if fail_count else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
