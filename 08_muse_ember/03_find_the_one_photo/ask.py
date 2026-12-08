#!/usr/bin/env python3
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Ask one question about the whole photo library: the full index goes into a single request.

  python3 ask.py "Find the photo of something up in the sky that looks like a sea creature."
  python3 ask.py --model muse-ember-1.0 --model muse-ember-1.1 "Which photo would make the best cover for a book about old Japan?"

With more than one --model, every model gets the same question on the same clock tick, so their first-token times
compare directly. Each request starts with a random nonce and gets its own prompt_cache_key, so the time to the first
answer token is a fresh read of the index, not a cache hit. Prints each model's answer, time to first token and
token usage, and saves the result to answers/<n>.json for check.py. If one model's request fails, the other model's
answer is still printed and saved, and the failed one is recorded with its error.
"""
import argparse
import json
import os
import re
import threading
import time
import uuid

from openai import OpenAI

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
ap.add_argument("question")
ap.add_argument("--model", action="append", help="repeat to race several models (default: muse-ember-1.1)")
ap.add_argument("--effort", default="low")
ap.add_argument("--index", default=os.path.join(HERE, "index.txt"))
a = ap.parse_args()
models = a.model or ["muse-ember-1.1"]
index = open(a.index, encoding="utf-8").read()
# The OpenAI SDK does not auto-read MODEL_API_KEY, so pass it explicitly.
client = OpenAI(base_url=os.environ.get("MODEL_API_BASE", "https://api.meta.ai/v1"),
                api_key=os.environ["MODEL_API_KEY"], timeout=900)
results = {}


def ask(model, t0):
    try:
        prompt = (f"[{uuid.uuid4()}]\nThis is the index of a photo library: one line per photo, `id | description`.\n\n"
                  f"{index}\n\nQuestion: {a.question}\nAnswer with the single best id first, then one short sentence on why.")
        while time.time() < t0:
            time.sleep(0.001)
        start, first, text, usage = time.time(), None, [], None
        stream = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}],
                                                reasoning_effort=a.effort, stream=True,
                                                stream_options={"include_usage": True},
                                                extra_body={"prompt_cache_key": str(uuid.uuid4())})
        for chunk in stream:
            if chunk.usage:
                usage = chunk.usage.model_dump()
            for choice in chunk.choices:
                if choice.delta.content:
                    first = first or time.time() - start
                    text.append(choice.delta.content)
        results[model] = {"first_token_s": round(first, 1) if first else None, "answer": "".join(text).strip(),
                          "usage": usage}
    except Exception as e:  # keep the other models' answers; check.py reports this one as a failure
        results[model] = {"first_token_s": None, "answer": "", "usage": None, "error": f"{type(e).__name__}: {e}"}


t0 = time.time() + 1
threads = [threading.Thread(target=ask, args=(m, t0)) for m in models]
for t in threads:
    t.start()
for t in threads:
    t.join()
for m in models:
    r = results[m]
    if r.get("error"):
        print(f"\n{m}: request failed: {r['error']}")
        continue
    u = r["usage"] or {}
    print(f"\n{m}: first answer token after {r['first_token_s']} s · {u.get('prompt_tokens', 0):,} input tokens, "
          f"{u.get('completion_tokens', 0):,} output\n  {r['answer']}")
answers_dir = os.path.join(HERE, "answers")
os.makedirs(answers_dir, exist_ok=True)
# Number after the highest existing answer, so deleting one never makes the next run overwrite another.
taken = [int(f[:-5]) for f in os.listdir(answers_dir) if re.fullmatch(r"\d+\.json", f)]
n = max(taken, default=0) + 1
json.dump({"question": a.question, "effort": a.effort, "results": results},
          open(os.path.join(answers_dir, f"{n}.json"), "w"), indent=1)
