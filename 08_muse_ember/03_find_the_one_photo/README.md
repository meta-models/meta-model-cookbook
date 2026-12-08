# Find the one photo: a whole photo library in one prompt

|  |  |
|---|---|
| **Section** | [Muse Ember](https://dev.meta.ai/docs/cookbook/muse-ember) |
| **Time to complete** | ~10 min to build the index for 10,000 photos, then under a minute per question |
| **Model** | `muse-ember-1.1` writes the index and answers; `muse-ember-1.0` optionally races it |
| **Harness** | Python scripts on Meta Model API (no agent) |
| **Prerequisites** | [series setup](../../README.md), the photos from [Organizing images with subagents](../02_organizing_images_with_subagents/), Python 3 with Pillow |

*A Meta Model Cookbook recipe: Muse Ember describes every photo in a 10,000-photo library once, then answers questions
about the whole library from a single prompt that holds every description.*

Search usually means an embedding index and a retrieval step. With a long context window you can skip both for a
library this size: put a short description of every photo into one request and ask in plain language. Muse Ember
1.1 has no long-context premium, so the same price per token applies to a 675K-token prompt as to a short one.

![The library: 10,000 photos, each described once by Muse Ember 1.1](assets/library.jpg)

## How it works

| Step | Script | What happens |
|---|---|---|
| Describe every photo | `build_index.py` | Sends 8 photos per request at 512 px with minimal reasoning effort, 12 requests at a time. Muse Ember returns a 40-to-50-word description per photo as JSON, matched to the photo by id. Writes `index.txt`, one line per photo: `IMG_xxxxx \| description`. |
| Ask the library | `ask.py` | Puts the whole index into one request, with the question at the end, and asks for the single best id and one sentence on why. With two `--model` flags, both models get the question on the same clock tick. |
| Check | `check.py` | Confirms every index line is well formed and every answer's id exists in the index, and prints the index line for each answer. No model call. |

Every question re-reads the full index. `ask.py` starts each request with a random nonce and its own
`prompt_cache_key`, so the time to the first answer token is a fresh read of about 675K tokens, not a cache hit. In
your own app you'd keep the index as a stable prefix and let prompt caching make repeat questions cheaper.

## Run it

```bash
cd 08_muse_ember/03_find_the_one_photo
pip install -r requirements.txt
export MODEL_API_KEY="<your Model API key>"

# 1. Photos: this recipe reads the photo recipe's download cache
python3 ../02_organizing_images_with_subagents/prepare/fetch_photos.py --limit=160   # drop --limit for all 10,000

# 2. Build the index (all fetched photos; --limit=48 for a quick first run)
python3 build_index.py

# 3. Ask
python3 ask.py "Find the photo of something up in the sky that looks like a sea creature."
python3 ask.py --model muse-ember-1.0 --model muse-ember-1.1 "Which photo would make the best cover for a book about old Japan?"

# 4. Check the index and the answers (a --limit index fails this check: photos are missing)
python3 check.py
```

Optional settings: `EMBER_MODEL` (default `muse-ember-1.1`, the model that writes the index), `MODEL_API_BASE`
(default `https://api.meta.ai/v1`) and, for `ask.py`, `--effort` (default `low`), `--index`, and `--workers` for
`build_index.py`.

**Rate limit.** During the free week, `muse-ember-1.1` is limited to 150 RPM and 3,000,000 TPM. `build_index.py`
defaults to 12 workers, which keeps it under 150 RPM, so describing 10,000 photos takes about 9–10 minutes. Lower
`--workers` if you still see 429s.

**Long-context billing.** `muse-ember-1.0` bills any request with more than 200K input tokens (cached input included)
at its long-context rates. The `--model muse-ember-1.0` comparison above therefore costs more per request than
`muse-ember-1.1`, which has no long-context premium. See [Muse Ember pricing](https://dev.meta.ai/docs/pricing-rate-limits#muse-ember-pricing).

## Reference run

One run of the scripts as shipped: `build_index.py` on all 10,000 photos, then the three questions below asked of
both models three times with `ask.py` (low reasoning effort, fresh prompt each time):

| Index | |
|---|---|
| Photos described | 10,000 of 10,000, 37–68 words each (median 48), in about 7 minutes with 16 workers (about 179 RPM, above the 150 RPM limit; the shipped default is 12) |
| Requests | 1,252 (1,250 batches of 8, plus 2 batches retried after a reply failed to parse) |
| Tokens | 2.70M input and 2.73M output (1.94M of it reasoning): about 270 in and 273 out per photo |
| Index size in one prompt | about 675K tokens |

| Question | `muse-ember-1.0` picks (3 rounds) | `muse-ember-1.1` picks (3 rounds) |
|---|---|---|
| Find the photo of something up in the sky that looks like a sea creature. | fish-shaped hot-air balloon, 3 of 3 | fish-shaped hot-air balloon, 3 of 3 |
| Find the photo of a musical instrument that looks like a piece of antique furniture. | ornate upright piano twice, cabinet gramophone once | cabinet gramophone twice, ornate upright piano once |
| Which photo would make the best cover for a book about old Japan? | gilded temple roofs twice, Japanese castle once | floating torii gate twice, Japanese castle once |

![The photos each model picked in the first round of the reference run](assets/answers.jpg)

The first answer token arrived after 12.9–15.7 s with `muse-ember-1.1` and after 47.0–63.9 s with `muse-ember-1.0`,
on the same 675K-token prompt. Each answer used 215–2,089 output tokens, most of them reasoning. Every answer named an
id in the index whose description fits the question; which of two fitting photos a model picks varies between runs.
Results vary: in an earlier run of the same questions, a model quoted the right description with an id that pointed
to a different photo, so check ids against the index (`check.py` does) before you act on an answer.

## What the model wrote

[`example_output/`](example_output/) has the first lines of the reference index and the first round of answers
from the reference run. The scripts don't use them.

## Troubleshooting

- **A batch fails to parse.** `build_index.py` retries a batch up to three times and stops with an error naming
  the batch if a description is still missing. Run it again: finished batches are saved in `index.partial.jsonl`
  as they complete, and the rerun picks up from there.
- **The answer names an id that isn't in the index, or the wrong photo.** Long-context answers can quote the right
  description with a wrong id. `check.py` prints the index line behind every answer; for an app, verify the id and
  ask again if it doesn't match.
- **400 on `ask.py`.** The index plus the answer must fit in the model's context window. A 10,000-photo index at
  40–50 words per photo is about 675K tokens; longer descriptions grow it quickly (50–70 words came to about 900K).
- **429 responses.** `muse-ember-1.1` is limited to 150 RPM during the free week. `build_index.py` defaults to 12 workers
  to stay under it. If you still get 429s, or your key has a lower limit, run it with a smaller `--workers`.

## Files

```
03_find_the_one_photo/
├── README.md
├── build_index.py          # Muse Ember describes every photo: index.txt, one line per photo
├── ask.py                  # one question over the whole index; --model twice to race two models
├── check.py                # index well formed, every answer id in the index (no model call)
├── requirements.txt
├── assets/                 # library.jpg (all 10,000 photos), answers.jpg (the reference run's picks)
└── example_output/         # the first lines of the reference index and the reference answers (not used by the scripts)
```

## Photos and credits

The photos are the 10,000 [Open Images V7](https://storage.googleapis.com/openimages/web/index.html) photos of
[Organizing images with subagents](../02_organizing_images_with_subagents/), licensed CC BY 2.0. Its
`prepare/photos_manifest.csv` lists the title, author and source of every photo. People were filtered out by dataset
labels and a screening pass. The images in this README show photos from this set.
