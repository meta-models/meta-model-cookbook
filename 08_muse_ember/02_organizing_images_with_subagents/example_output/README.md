# Example output: what Muse Ember wrote in our run

`run.sh` does not use these files. Every run writes its own pipeline, so your albums, scripts and file names will differ.
They are here so you can see what the one-line prompt produced in our 10,000-photo run, with Muse Ember as the main
agent and as all 16 subagents.

| File | What it is |
|---|---|
| `sample_sheets.py` | How the main agent chose the albums. It opened 8 photos directly, then ran this script to put 24 random photos on two labelled contact sheets, viewed the sheets itself and picked 10 albums. |
| `test_batch.py` | One 8-photo request at 512 px with `reasoning_effort: "minimal"`, sent before the pipeline was written, to check the request and the JSON reply. |
| `pipeline.py` | The pipeline script the main agent wrote in the workspace (289 lines). The 16 subagents ran it unchanged, one shard each: `python3 pipeline.py --shard N --num-shards 16`. Each request sends 8 photos and gets back a caption, an album and a short name for each. At the end the main agent ran `python3 pipeline.py --organize` once to rename every photo to `Photos/<album>/<short-name>-<original-name>.jpg` and write `Photos/captions.csv`. |
| `worker_briefs.json` | The 16 tasks the main agent gave the subagents. Each worker gets one command and owns one shard. |
| `final_message.md` | The main agent's report at the end of the run. |

The scripts read `MODEL_API_BASE`, `MODEL_API_KEY` and `EMBER_MODEL` from the environment, as the prompt tells them to.
In `pipeline.py` and `worker_briefs.json`, the local endpoint and workspace path of our test machine are replaced with
the default endpoint and "the workspace".
