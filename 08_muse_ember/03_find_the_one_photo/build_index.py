#!/usr/bin/env python3
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Build the photo index: one line per photo, `IMG_xxxxx | <40-to-50-word description>`, written by Muse Ember.

  python3 build_index.py                 # all photos fetched by the photo recipe (10,000 at most)
  python3 build_index.py --limit 200     # a quick first run

Sends 8 photos per request at 512 px with minimal reasoning effort, 12 requests at a time (under the 150 RPM limit of
muse-ember-1.1 in its free week), and asks for JSON so each description is matched to its photo by id. Every finished
batch is appended to index.partial.jsonl as it completes. If a batch fails, the run stops, pending batches are
cancelled, and running ones are saved; run it again to resume from the partial file. Stops with an error if any photo
is still missing a description after three attempts. When every photo is described, writes index.txt next to this file.
"""
import argparse
import base64
import io
import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
ap.add_argument("--photos", default=os.path.join(HERE, "..", "02_organizing_images_with_subagents", "photos_cache"),
                help="folder of IMG_xxxxx.jpg files (default: the photo recipe's download cache)")
ap.add_argument("--limit", type=int, default=0, help="index only the first N photos")
ap.add_argument("--batch", type=int, default=8)
ap.add_argument("--px", type=int, default=512)
ap.add_argument("--workers", type=int, default=12,
                help="requests at a time; 12 stays under muse-ember-1.1's 150 RPM limit (free week)")
ap.add_argument("--out", default=os.path.join(HERE, "index.txt"))
a = ap.parse_args()
PARTIAL = os.path.join(HERE, "index.partial.jsonl")

ids = sorted(os.path.splitext(f)[0] for f in os.listdir(a.photos) if re.fullmatch(r"IMG_\d{5}\.jpg", f))
assert ids, f"no IMG_xxxxx.jpg photos in {a.photos}: run the photo recipe's prepare/fetch_photos.py first"
if a.limit:
    ids = ids[:a.limit]
MODEL = os.environ.get("EMBER_MODEL", "muse-ember-1.1")
# The OpenAI SDK does not auto-read MODEL_API_KEY, so pass it explicitly.
client = OpenAI(base_url=os.environ.get("MODEL_API_BASE", "https://api.meta.ai/v1"),
                api_key=os.environ["MODEL_API_KEY"], max_retries=8, timeout=300)
PROMPT = ("For each photo below, write a 40-to-50-word description of what it shows: the main subject, the setting, "
          "colors, any visible text, and distinctive details someone might search for. Return only JSON: "
          '{"descriptions": [{"id": "<photo id>", "text": "<description>"}]}, one entry per photo, in the given order.')


def data_url(i):
    im = Image.open(os.path.join(a.photos, i + ".jpg")).convert("RGB")
    im.thumbnail((a.px, a.px))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def describe(batch):
    content = [{"type": "text", "text": PROMPT}]
    for i in batch:
        content += [{"type": "text", "text": f"Photo id: {i}"}, {"type": "image_url", "image_url": {"url": data_url(i)}}]
    for _ in range(3):
        r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": content}],
                                           reasoning_effort="minimal")
        m = re.search(r"\{.*\}", r.choices[0].message.content or "", re.S)
        try:
            got = {d["id"]: " ".join(d["text"].split()) for d in json.loads(m.group(0))["descriptions"]}
        except (AttributeError, ValueError, KeyError, TypeError):
            continue
        if all(got.get(i) for i in batch):
            return {i: got[i] for i in batch}
    raise SystemExit(f"no complete descriptions for {batch[0]}..{batch[-1]} after 3 attempts")


out, lock = {}, threading.Lock()

# Resume: keep the descriptions already saved for photos in this run (a previous run's partial file).
if os.path.exists(PARTIAL):
    with open(PARTIAL, encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:  # a line cut off by an interrupted write
                continue
            if d.get("id") in ids:
                out[d["id"]] = d["text"]
    print(f"resuming: {len(out):,}/{len(ids):,} photos already described in {PARTIAL}", flush=True)
todo = [i for i in ids if i not in out]


def run(batch):
    d = describe(batch)
    with lock:
        out.update(d)
        with open(PARTIAL, "a", encoding="utf-8") as f:
            f.writelines(json.dumps({"id": i, "text": t}) + "\n" for i, t in d.items())
        if len(out) // 1000 != (len(out) - len(batch)) // 1000:
            print(f"described {len(out):,}/{len(ids):,}", flush=True)


batches = [todo[k:k + a.batch] for k in range(0, len(todo), a.batch)]
with ThreadPoolExecutor(a.workers) as ex:
    futures = [ex.submit(run, b) for b in batches]
    try:
        for fut in futures:
            fut.result()  # re-raises the first failed batch
    except BaseException:
        ex.shutdown(cancel_futures=True)  # don't pay for batches that haven't started
        print(f"stopped: {len(out):,} photos saved in {PARTIAL}; run again to resume", file=sys.stderr)
        raise
assert sorted(out) == ids
with open(a.out, "w", encoding="utf-8") as f:
    f.writelines(f"{i} | {out[i]}\n" for i in ids)
os.remove(PARTIAL)
words = sorted(len(out[i].split()) for i in ids)
print(f"wrote {a.out}: {len(ids):,} photos, {words[0]}-{words[-1]} words each (median {words[len(words) // 2]})")
