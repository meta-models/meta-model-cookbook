#!/usr/bin/env python3
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Check the index and the saved answers without calling a model.

  python3 check.py

The index must have one line per photo in the photo recipe's download cache, each `IMG_xxxxx | description`. Every
answer saved by ask.py must start with an id that exists in the index, and the index line for that id is printed so
you can judge whether the photo fits the question (the model can quote the right description with a wrong id).
Any malformed index line, any photo without a description, or any failed request fails the check.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
index, bad = {}, []
for line in open(os.path.join(HERE, "index.txt"), encoding="utf-8").read().splitlines():
    pid, sep, desc = line.partition(" | ")
    if not sep or not re.fullmatch(r"IMG_\d{5}", pid) or not desc.strip() or pid in index:
        bad.append(line)  # no separator, bad id, empty description, or a duplicate id
    else:
        index[pid] = desc
if not index:
    raise SystemExit("index.txt has no well-formed lines")
ok = not bad
words = sorted(len(d.split()) for d in index.values())
print(f"Index: {len(index):,} photos, {words[0]}-{words[-1]} words each (median {words[len(words) // 2]})"
      + (f"; {len(bad)} malformed lines" if bad else ""))
photos = os.path.join(HERE, "..", "02_organizing_images_with_subagents", "photos_cache")
if os.path.isdir(photos):
    have = {f[:-4] for f in os.listdir(photos) if re.fullmatch(r"IMG_\d{5}\.jpg", f)}
    missing = len(have - set(index))
    print(f"Photos without a description: {missing:,}")
    ok &= missing == 0
answers_dir = os.path.join(HERE, "answers")
answers = sorted((f for f in os.listdir(answers_dir) if re.fullmatch(r"\d+\.json", f)),
                 key=lambda f: int(f[:-5])) if os.path.isdir(answers_dir) else []
for f in answers:
    d = json.load(open(os.path.join(answers_dir, f), encoding="utf-8"))
    print(f"\n{f}: {d['question']}")
    for model, r in d["results"].items():
        if r.get("error"):
            ok = False
            print(f"  {model}: request failed ({r['error']})")
            continue
        m = re.search(r"IMG_\d{5}", r["answer"])
        pid = m.group(0) if m else None
        ok &= pid in index
        print(f"  {model}: {pid or 'no id'} {'(in index)' if pid in index else '(NOT IN INDEX)'}"
              + (f"\n    index line: {index[pid][:140]}" if pid in index else ""))
print("\nResult:", "every index line well-formed, every photo described, every answer id in the index" if ok
      else "CHECK FAILED")
