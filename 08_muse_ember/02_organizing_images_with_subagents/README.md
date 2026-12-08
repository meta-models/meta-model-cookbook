# Organizing images with subagents

|  |  |
|---|---|
| **Section** | [Muse Ember](https://dev.meta.ai/docs/cookbook/muse-ember) |
| **Time to complete** | ~15 min, plus a few minutes to download the photos |
| **Model** | `muse-ember-1.1` plans the job, writes the pipeline, and runs the 16 workers and every photo request |
| **Harness** | Muse Code (the `muse` CLI) |
| **Prerequisites** | [series setup](../../README.md), Muse Code, Python 3 with Pillow |

*A Meta Model Cookbook recipe: one prompt in Muse Code, where Muse Ember writes a photo pipeline and coordinates 16
copies of itself to sort a 10,000-photo camera roll.*

Sorting a camera roll is a job people actually have, and 10,000 photos is far too many to do by hand. Here the
workspace starts with nothing but the photos, and Muse Code gets one prompt:

```
Caption, rename and sort all the photos in Photos/Inbox into albums. First caption a small sample to choose the albums, then write one pipeline script in the workspace that sends 8 photos per muse-ember request at 512 px with minimal reasoning effort, and have 16 muse-ember subagents run it in parallel on their shards. The Model API is OpenAI-compatible: base URL in $MODEL_API_BASE, key in $MODEL_API_KEY, model id in $EMBER_MODEL.
```

No instructions file, no scripts, and one model: Muse Ember 1.1 is the main agent that plans the work and the 16
subagents that do it.

![The live board during the run: 16 Muse Ember subagents caption, rename and sort 10,000 photos](assets/live_board.gif)

![The albums after the run, with every photo captioned and renamed](assets/albums_after.jpg)

*The board, screenshots and captured output are from actual runs of this prompt; because the model is non-deterministic, your results may differ.
In the run shown, the main agent renamed and moved the photos in one step at the end, so the board replays each
worker's progress from the run's request log.*

## How the work splits

| Step | Who | What happens |
|---|---|---|
| Choose the albums | Main agent (Muse Ember) | Looks at a sample of 32 photos itself, 8 directly and 24 on two contact sheets it makes, and picks the albums |
| Write the pipeline | Main agent | Sends one 8-photo test request, writes `pipeline.py` in the workspace and tests it on one batch |
| Fan out | Main agent | Splits the photos into 16 shards and spawns 16 subagents in one step, each with a one-command task |
| Label every photo | 16 subagents on Muse Ember | Each runs `pipeline.py` on its shard. The script sends 8 photos per request to Muse Ember, which returns a caption, an album and a short name for each |
| Sort and check | Main agent | Renames and moves every photo into its album, confirms all of them are filed and reports the album counts |

The main agent makes the decisions that need judgment and are made once: the albums, the script, the split. The
subagents repeat the one that is made 10,000 times: what is in this photo. In our run the main agent made 24 calls,
the subagents' own turns took 34, and the pipeline sent 1,251 photo requests, all to Muse Ember.

The prompt names the three settings that keep the photo work small: 8 photos per request, 512 px images and
minimal reasoning effort. Without them, an earlier one-line run sent one photo per request with default
reasoning: 11,477 requests and 4.99M output tokens (4.40M of them reasoning), against 1,251 requests and 0.67M
output tokens with the prompt above.

## Run it

```bash
cd 08_muse_ember/02_organizing_images_with_subagents
pip install -r requirements.txt

export MODEL_API_KEY="<your Model API key>"   # used by the pipeline Muse Ember writes
export META_API_KEY="$MODEL_API_KEY"           # used by Muse Code (or run `muse login`)

# 1. Photos: start with 160 for a quick run; drop --limit for all 10,000 (~770 MB)
python3 prepare/fetch_photos.py --limit=160

# 2. One prompt in Muse Code
./run.sh              # interactive window with the prompt filled in
# ./run.sh exec       # or headless

# 3. Check the result
python3 check.py

# Start over (keeps the downloaded photos)
python3 prepare/fetch_photos.py --limit=160 --reset
```

`run.sh` starts Muse Code inside `workspace/`, so the main agent sees only `Photos/Inbox`. Optional settings:
`EMBER_MODEL` (default `muse-ember-1.1`), `COORDINATOR_MODEL` (default: the same as `EMBER_MODEL`),
`COORDINATOR_EFFORT` (default `high`) and `MODEL_API_BASE` (default `https://api.meta.ai/v1`). To plan with Muse
Wonder instead, as in the first version of this recipe, set `COORDINATOR_MODEL=muse-wonder-1.0 COORDINATOR_EFFORT=low`.

**Use a key you can share with an agent.** The agents can read `MODEL_API_KEY`, because the pipeline they write needs
it, and `--yolo` approves their shell commands without asking. Run `run.sh` only in this recipe's folder.

## The Muse Code settings this needs

`run.sh` passes them on the command line, so nothing in your Muse Code config changes:

| Setting | Why |
|---|---|
| `--model muse-ember-1.1 --reasoning-effort high` | Muse Ember is the main model too: it plans, writes the scripts and supervises. High effort applies to the main agent only; the workers run at low effort and the photo requests at minimal. |
| `--agents` with a generic `ember-worker` | A worker that knows nothing about photos: the main agent writes its task. The default `general-purpose` subagent gets the same definition, so every worker runs at low effort with a 20-turn limit even if the main agent doesn't name `ember-worker`. |
| `agents.execution_capacity=17` | Muse Code runs 7 subagents at once by default (8 slots including the main agent). The main agent plus 16 workers needs 17. |
| `run.workflow_trigger_mode="off"` | Keeps the main agent from switching to Workflow mode, which adds helper agents of its own. |
| `provider_retry.*` | Retries a busy endpoint after 2–4 seconds instead of waiting up to a minute. |
| `--parallel-tool-calls` | Lets the main agent spawn all 16 workers in one step. |
| `--yolo` | Auto-approves the shell commands the agents run. |

## What you get

- **Albums:** `workspace/Photos/<album>/`, with every photo renamed from its caption. The album names, the naming scheme
  and any index files are the main agent's choices, so they vary between runs.
- **The pipeline:** `workspace/pipeline.py`, written by the main agent during the run.
- **A check:** `check.py` reports how many photos were filed, the album sizes and a sample of new names. It reads the
  folders, so it works whatever layout the main agent picks.

[`example_output/`](example_output/) has the files the main agent wrote in our 10,000-photo run: how it chose the
albums, its test request, `pipeline.py`, the 16 worker tasks and its final report. `run.sh` does not use them.

## Reference run

One run on all 10,000 photos:

| | |
|---|---|
| Photos captioned, renamed and sorted | 10,000 of 10,000, into 10 albums the main agent chose from a 32-photo sample |
| Main agent (Muse Ember) | 24 calls: 1.36M input (92% cached), 17K output |
| Muse Ember photo requests | 1,251, all succeeded with no retries: every one with 8 photos, 10,008 images in total at 512 px (one test request included) |
| Muse Ember photo tokens | 2.97M input and 0.67M output (0.15M reasoning): about 296 in and 67 out per photo |
| Muse Ember subagents' own turns | 34 calls: 1.09M input (75% cached), 4K output |
| Album agreement with the dataset's own labels | about 87% |

The main agent's albums were Nature & Landscapes (1,906), Technology & Objects (1,657), Animals & Wildlife (1,518),
Food & Drink (1,468), Vehicles & Transport (1,189), Architecture & Buildings (1,033), Home & Interiors (966),
People & Culture (185: books, art and events; the set has no people as subjects), Sports & Activities (48) and
Miscellaneous (30). To score them we mapped each one to the closest of the 8 albums we derived from the Open Images
labels and counted the photos that landed in the matching album. The figure is approximate and a lower bound: most
disagreements are photos whose main subject differs from the dataset label, or that fit two albums (a kitchen counter
full of food).

## Troubleshooting

- **The main agent captions every photo itself instead of fanning out.** Start Muse Code from `workspace/` (as `run.sh`
  does) and keep the prompt as written: it asks for the sample, the script and the 16 subagents explicitly.
- **Subagents ran with the wrong model.** Check that `EMBER_MODEL` names a model your Muse Code offers
  (`muse-ember-1.1` by default).
- **A batch comes back with the wrong number of photos.** The pipeline in our run matched replies to photos by file
  name, so one missing entry never shifted the others. If your run's pipeline stops on such a batch, ask the main
  agent to match by file name or to request a JSON schema with exactly 8 items.
- **429 responses.** Until 11:59pm Pacific Time on December 15, 2026, while Muse Ember 1.1 is free, `muse-ember-1.1`
  is limited to 150 requests per minute and 3,000,000 tokens per minute for each team
  ([rate limits](https://dev.meta.ai/docs/pricing-rate-limits#rate-limits)). Our 10,000-photo run peaked at about
  340 requests per minute, so expect 429s until then. The pipelines written in our runs retried on errors. To stay
  under the limit, add "keep the pipeline under 150 requests per minute in total" to the prompt. With every request
  paced to 150 per minute, our run of all 10,000 photos took about 11 minutes.
- **Results look different from ours.** They will: the main agent chooses the albums and the file layout each run.
  `check.py` tells you whether every photo was filed.

## Files

```
02_organizing_images_with_subagents/
├── README.md
├── run.sh                  # Muse Code with Muse Ember as the main agent, a generic Muse Ember worker and the prompt
├── check.py                # how many photos were filed, album sizes, sample names
├── requirements.txt
├── assets/                 # live_board.gif, albums_after.jpg
├── example_output/         # what the main agent wrote in our 10,000-photo run (not used by run.sh)
│   ├── sample_sheets.py
│   ├── test_batch.py
│   ├── pipeline.py
│   ├── worker_briefs.json
│   └── final_message.md
└── prepare/
    ├── fetch_photos.py     # downloads the photos, fills workspace/Photos/Inbox, --reset to start over
    └── photos_manifest.csv # 10,000 Open Images ids with title, author and license
```

## Photos and credits

The photos come from [Open Images V7](https://storage.googleapis.com/openimages/web/index.html) (validation and test
splits), licensed CC BY 2.0. `prepare/photos_manifest.csv` lists the title, author and source of every photo, and
`fetch_photos.py` writes the credits for the photos you download to `prepare/CREDITS.csv`. People were filtered out by
dataset labels and a screening pass. The board and the screenshot show photos from this set.
