#!/usr/bin/env python3
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Caption, rename and sort Photos/Inbox into albums.

Albums were chosen from a captioned sample (32 photos spread over
IMG_00001..IMG_10000): food/drink close-ups, exterior buildings, a
landscape, a camera lens, a scoreboard, vehicles, animals, plants,
interiors and everyday objects.

Pipeline (OpenAI-compatible Model API, muse-ember):
  * 8 photos per request, resized so the longest side is 512 px.
  * reasoning_effort="minimal", temperature 0.
  * Env: MODEL_API_BASE (e.g. https://api.meta.ai/v1),
         MODEL_API_KEY, EMBER_MODEL (e.g. muse-ember-1.1).
  * Requests go to {MODEL_API_BASE}/chat/completions.

Usage:
  python3 pipeline.py --shard N --num-shards 16   # caption one shard (parallel-safe)
  python3 pipeline.py --organize                  # rename+sort all captioned photos
  python3 pipeline.py --status                    # progress report

Shard assignment: the sorted Inbox list is cut into batches of 8;
batch k belongs to shard (k % num_shards). Every batch is exactly
8 photos (10000 = 1250 batches). Each shard appends only to its own
results/shard-NN.jsonl and only reads Inbox, so 16 shards can run in
parallel without interfering. Captioning is resumable: batches whose
8 files are already in the shard file are skipped.

Organize (run once, after all shards finish): reads every
results/shard-*.jsonl, writes Photos/captions.csv, and moves each
photo to Photos/<Album>/<slug>-<original-stem>.jpg
(e.g. 'Food & Drink/sprinkle-cupcake-IMG_00001.jpg'). The original
stem suffix guarantees unique destination names.
"""
import argparse
import base64
import csv
import io
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent
INBOX = ROOT / "Photos" / "Inbox"
RESULTS = ROOT / "results"
CATALOG = ROOT / "Photos" / "captions.csv"

BATCH_SIZE = 8          # photos per muse-ember request
IMAGE_SIZE = 512        # px, longest side
REASONING_EFFORT = "minimal"

ALBUMS = [
    "Food & Drink",
    "Animals & Wildlife",
    "Nature & Landscapes",
    "Architecture & Buildings",
    "Home & Interiors",
    "Vehicles & Transport",
    "Technology & Objects",
    "People & Culture",
    "Sports & Activities",
    "Miscellaneous",
]

PROMPT = """\
You are captioning photos for a photo library. Below are {n} photos, each preceded by its filename.
For EACH photo, in the same order, give:
- "file": the filename exactly as shown
- "caption": one concise, factual sentence describing the photo
- "album": exactly ONE album, the primary subject:
    Food & Drink: prepared food, drinks, ingredients being cooked/eaten (dead/prepared fish -> here)
    Animals & Wildlife: live animals, birds, insects, pets
    Nature & Landscapes: landscapes, mountains, sky, plants, flowers, natural scenes
    Architecture & Buildings: building exteriors, structures, monuments, cityscapes
    Home & Interiors: rooms, kitchens, bathrooms, furniture, household fixtures/appliances in situ
    Vehicles & Transport: cars, aircraft, boats, trains, bicycles
    Technology & Objects: gadgets, electronics, tools, product/object close-ups, signs, scoreboards without sport context
    People & Culture: people, portraits, events, art, books, cultural scenes
    Sports & Activities: sports, exercise, games in action (a scoreboard of a finished game -> here)
    Miscellaneous: none of the above fit, or unsure
- "slug": a short kebab-case name (a-z, 0-9, hyphens) summarizing the subject, e.g. "pecan-pie-slice"
Return ONLY a JSON array of {n} objects, no other text."""


def list_photos():
    return sorted(p.name for p in INBOX.glob("*.jpg"))


def make_batches(files):
    return [files[i:i + BATCH_SIZE] for i in range(0, len(files), BATCH_SIZE)]


def encode_image(path):
    im = Image.open(path)
    im.thumbnail((IMAGE_SIZE, IMAGE_SIZE))
    if im.mode != "RGB":
        im = im.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def slugify(text, fallback):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    s = re.sub(r"-{2,}", "-", s)[:60].strip("-")
    return s or fallback


def parse_response(text, batch):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise ValueError(f"no JSON array in response: {text[:300]!r}")
    items = json.loads(m.group(0))
    if not isinstance(items, list):
        raise ValueError("response is not a list")
    by_file = {it.get("file"): it for it in items if isinstance(it, dict)}
    out = []
    for name in batch:
        it = by_file.get(name)
        if it is None and len(items) == len(batch):
            it = items[batch.index(name)]
        if not isinstance(it, dict):
            raise ValueError(f"missing entry for {name}")
        album = str(it.get("album", "")).strip()
        if album not in ALBUMS:
            album = "Miscellaneous"
        stem = Path(name).stem
        out.append({
            "file": name,
            "caption": str(it.get("caption", "")).strip(),
            "album": album,
            "slug": slugify(str(it.get("slug", "")), stem.lower()),
        })
    return out


def caption_batch(session, batch, retries=4):
    base = os.environ["MODEL_API_BASE"].rstrip("/")
    content = [{"type": "text", "text": PROMPT.format(n=len(batch))}]
    for name in batch:
        content.append({"type": "text", "text": name})
        content.append({"type": "image_url",
                        "image_url": {"url": encode_image(INBOX / name)}})
    payload = {
        "model": os.environ["EMBER_MODEL"],
        "reasoning_effort": REASONING_EFFORT,
        "temperature": 0,
        "messages": [{"role": "user", "content": content}],
    }
    headers = {"Authorization": f"Bearer {os.environ['MODEL_API_KEY']}",
               "Content-Type": "application/json"}
    last = None
    for attempt in range(retries):
        try:
            r = session.post(f"{base}/chat/completions", json=payload,
                             headers=headers, timeout=300)
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"]
            return parse_response(text, batch)
        except Exception as e:  # retry the whole 8-photo batch
            last = e
            print(f"  retry {attempt + 1}/{retries} for {batch[0]}..{batch[-1]}: {e}",
                  file=sys.stderr, flush=True)
            time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"batch {batch[0]}..{batch[-1]} failed after retries: {last}")


def run_shard(shard, num_shards, max_batches=None):
    for var in ("MODEL_API_BASE", "MODEL_API_KEY", "EMBER_MODEL"):
        if not os.environ.get(var):
            sys.exit(f"missing env var {var}")
    RESULTS.mkdir(exist_ok=True)
    out_path = RESULTS / f"shard-{shard:02d}.jsonl"
    done = set()
    if out_path.exists():
        for line in out_path.read_text().splitlines():
            if line.strip():
                done.add(json.loads(line)["file"])
    batches = [b for i, b in enumerate(make_batches(list_photos()))
               if i % num_shards == shard]
    mine = [b for b in batches if not all(f in done for f in b)]
    print(f"shard {shard}/{num_shards}: {len(batches)} batches "
          f"({sum(len(b) for b in batches)} photos), {len(mine)} batches to do",
          flush=True)
    if max_batches:
        mine = mine[:max_batches]
    session = requests.Session()
    n_ok = 0
    with out_path.open("a") as fh:
        for bi, batch in enumerate(mine):
            try:
                records = caption_batch(session, batch)
            except RuntimeError as e:
                print(f"shard {shard}: {e}", file=sys.stderr, flush=True)
                records = [{"file": f, "caption": "", "album": "Miscellaneous",
                            "slug": Path(f).stem.lower(), "error": str(e)}
                           for f in batch]
            for rec in records:
                fh.write(json.dumps(rec) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            n_ok += len(records)
            if (bi + 1) % 10 == 0 or bi + 1 == len(mine):
                print(f"shard {shard}: {bi + 1}/{len(mine)} batches "
                      f"({n_ok} photos) done", flush=True)
    print(f"shard {shard}: DONE {n_ok} photos captioned this run")


def load_all_records():
    records = {}
    for path in sorted(RESULTS.glob("shard-*.jsonl")):
        for line in path.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                records[rec["file"]] = rec  # last write wins
    return records


def organize():
    records = load_all_records()
    photos = list_photos()
    missing = [p for p in photos if p not in records]
    already = [p for p in records if p not in photos]
    if missing:
        print(f"WARNING {len(missing)} inbox photos not captioned, e.g. {missing[:5]}",
              file=sys.stderr)
    rows, moved, present = [], 0, 0
    for name in sorted(records):
        rec = records[name]
        album = rec["album"] if rec["album"] in ALBUMS else "Miscellaneous"
        stem = Path(name).stem
        new_name = f"{rec['slug']}-{stem}.jpg"
        dest_dir = ROOT / "Photos" / album
        rows.append({"original_file": name, "new_file": new_name,
                     "album": album, "caption": rec["caption"],
                     "path": f"Photos/{album}/{new_name}"})
        if (INBOX / name).exists():
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(INBOX / name), str(dest_dir / new_name))
            moved += 1
        elif (dest_dir / new_name).exists():
            present += 1
        else:
            print(f"WARNING source and destination both missing: {name}",
                  file=sys.stderr)
    with CATALOG.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["original_file", "new_file", "album", "caption", "path"])
        w.writeheader()
        w.writerows(rows)
    print(f"organize: {moved} moved, {present} already sorted, "
          f"{len(rows)} catalog rows -> {CATALOG}")


def status():
    records = load_all_records()
    photos = list_photos()
    from collections import Counter
    albums = Counter(r["album"] for r in records.values())
    print(f"inbox remaining: {len(photos)}")
    print(f"captioned records: {len(records)} "
          f"(errors: {sum(1 for r in records.values() if r.get('error'))})")
    for a in ALBUMS:
        if albums[a]:
            print(f"  {a}: {albums[a]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int)
    ap.add_argument("--num-shards", type=int, default=16)
    ap.add_argument("--max-batches", type=int)
    ap.add_argument("--organize", action="store_true")
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()
    if args.organize:
        organize()
    elif args.status:
        status()
    elif args.shard is not None:
        run_shard(args.shard, args.num_shards, args.max_batches)
    else:
        ap.print_help(); sys.exit(2)
