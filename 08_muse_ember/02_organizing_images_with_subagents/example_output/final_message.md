All 10,000 photos are captioned, renamed, and sorted. Inbox is empty.

**Sample → albums:** I captioned 32 photos spread across the range (sprinkle pastry, scoreboard, building render, Mt. Fuji, camera lens, fish on salt, classical columns, pecan pie, plus vehicles, animals, interiors, plants). That gave 10 albums: Food & Drink, Animals & Wildlife, Nature & Landscapes, Architecture & Buildings, Home & Interiors, Vehicles & Transport, Technology & Objects, People & Culture, Sports & Activities, Miscellaneous.

**Pipeline:** [pipeline.py](pipeline.py) sends 8 photos per request, resized to 512 px longest side, `reasoning_effort="minimal"`, via the OpenAI-compatible API at `$MODEL_API_BASE` with `$MODEL_API_KEY` and model `$EMBER_MODEL`. Batches are assigned round-robin to shards (`batch % 16`), each shard appends only to its own file under `results/`, and the run is resumable.

**Parallel run:** 16 muse-ember subagents ran shards 0–15 in parallel — shards 0–1 captioned 632 photos each, shards 2–15 624 each, with 0 error records and 0 empty captions.

**Sorted result** (verified: 10,000 files, 10,000 unique catalog rows, none missing):

- Nature & Landscapes: 1,906
- Technology & Objects: 1,657
- Animals & Wildlife: 1,518
- Food & Drink: 1,468
- Vehicles & Transport: 1,189
- Architecture & Buildings: 1,033
- Home & Interiors: 966
- People & Culture: 185
- Sports & Activities: 48
- Miscellaneous: 30

Photos now live in album folders under `Photos/` with descriptive names such as `Food & Drink/sprinkle-cupcake-IMG_00001.jpg`. Captions and the original→new name mapping are in `captions.csv`. I spot-checked sorted photos against their captions (e.g. smoked-salmon salad, Microsoft curved keyboard) and they match.
