# Edit precisely, one change at a time

|  |  |
|---|---|
| **Section** | [Muse Image 2 and Muse Video 2](../) |
| **Time to complete** | ~10 min |
| **Model** | `muse-image-2.0` |
| **Language** | Python |
| **Prerequisites** | Python 3.10+, `requests`, `pillow`, and a `MODEL_API_KEY` (create one in the [Model API dashboard](https://dev.meta.ai/)). |

> [!NOTE]
> Generation is non-deterministic, so your results will differ.

Generate a poster for Kiln & Tide, a fictional ceramics brand. Then change exactly one thing per turn: first the headline, then the mug's glaze color. Each turn feeds the previous output back in as the image to edit. Subtracting consecutive turns shows what moved: blue is change, white is untouched.

**Flow:** Generate the poster → Edit 1: headline only → Edit 2: glaze color only → Diff maps

## The turns

| Turn 0 · generate | Turn 1 · “change only the headline to Winter Blend” | Turn 2 · “change only the glaze to a warm terracotta” |
|---|---|---|
| ![A product poster: a faceted deep teal mug with a cork band on a pale sand backdrop, under the headline Warm Up Season and the line Kiln & Tide · Handmade stoneware](assets/turn_0.webp) | ![The same poster with the headline changed to Winter Blend](assets/turn_1.webp) | ![The same poster with the mug's glaze changed to warm terracotta](assets/turn_2.webp) |

*Muse Image 2, three calls, each 1024x1536 (2:3 portrait). Shown here as WebP; the run saves PNG.*

## What changed

| What changed, turn 0 to 1: 2.8% of pixels | What changed, turn 1 to 2: 15.6% of pixels |
|---|---|
| ![Diff map from turn 0 to 1: the old and new headline words show in strong blue](assets/diff_01.webp) | ![Diff map from turn 1 to 2: the mug's glaze shows in strong blue](assets/diff_12.webp) |

A pixel counts toward the share when its red, green or blue value moves by more than 24 of 255. The map is stronger blue where the change is larger.

## How it works

- **One change per turn.** Each edit prompt names the one thing to change, says how it should look, and lists what must stay the same, every line of text included.
- **Feed each output back in.** The API keeps no history. Every turn after the first is a `/v1/images/edits` call with the previous turn's image as the only entry in `images`, sent inline as a base64 data URL.
- **Same size, lossless output.** Every call sets `size` to `1024x1536` and `output_format` to `png`. The turns line up pixel for pixel, and the diff maps show real changes, not compression noise.
- **Prove it with a diff map.** [`diff_map.py`](diff_map.py) subtracts consecutive turns. For each pixel it takes the largest change over red, green and blue, counts the pixel as changed when that is more than 24 of 255, and paints every difference in blue on white.
- **Why the largest channel.** A color swap can keep the brightness almost the same. Here the glaze went from about RGB (40, 55, 51) to (128, 57, 29): red rose by 88, but green barely moved. Averaging the channels into one gray value weakens a change like this: at a cutoff of 24 it would miss about a fifth of the recolored glaze, and at 40 about two-thirds. The largest channel counts nearly all of it.

## With an agent

Give your agent the [image generation skill](https://dev.meta.ai/docs/skills/image-generation.md) and the [Muse Image](https://dev.meta.ai/docs/muse-image) page, with this brief:

```text
Read https://dev.meta.ai/docs/skills/image-generation.md and https://dev.meta.ai/docs/muse-image.md, and follow the skill. Then use Muse Image 2 to make a clean editorial product poster for a fictional ceramics brand: a faceted ceramic mug in deep teal speckled glaze with a natural cork band around its base, on a pale sand-colored backdrop in soft window light, with the headline "Warm Up Season" at the top, the line "Kiln & Tide · Handmade stoneware" under it, and "Shop the winter collection" small at the bottom right. Then edit it twice, one change per turn, feeding each result back in as the image to edit: first change only the headline to "Winter Blend", then change only the mug's glaze to warm terracotta. Show what changed between turns with a diff map.
```

The reference run used this brief with the Muse Image page. The code below makes the same poster and edits directly through the API, one request per turn.

## Setup

Install the dependencies and set your key:

```bash
pip install -r requirements.txt  # requests, pillow
export MODEL_API_KEY="LLM|..."
```

These endpoints take JSON bodies with fields the OpenAI SDK does not model
(`images`, `reference_images`, `duration`, `ratio`), so this recipe sends each body as
written with `requests`. [`media_api.py`](media_api.py) holds the whole client: `image()`
posts a body to `/v1/images/generations`, or to `/v1/images/edits` when it carries `images`,
and saves the base64 image; `video()` creates a `/v1/videos` job, polls it until it is
`completed`, and downloads the MP4; `ref()` turns a local file into an image input; and
`upload()` sends a local file to `/v1/files` and returns its id. Model ids and the base URL
come from the environment (see **Settings**).

<details>
<summary>media_api.py</summary>

```python
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Send Muse Image 2 and Muse Video 2 requests to the Model API.

Images: POST /v1/images/generations makes an image from a prompt, and POST /v1/images/edits
edits or combines the images in `images`, named @Image1, @Image2 in the prompt. Videos:
POST /v1/videos creates a job that you poll, then download. Files: POST /v1/files uploads a
local image or clip and returns its id, for {"file_id": ...} inputs and previous_video.

Settings come from the environment: MODEL_API_KEY (required), and MUSE_IMAGE_MODEL,
MUSE_VIDEO_MODEL and MODEL_API_BASE_URL (defaults: muse-image-2.0, muse-video-2.0 and
https://api.meta.ai/v1).
"""

import base64
import os
import time
from pathlib import Path

import requests

API = os.environ.get("MODEL_API_BASE_URL", "https://api.meta.ai/v1").rstrip("/")
IMAGE_MODEL = os.environ.get("MUSE_IMAGE_MODEL", "muse-image-2.0")
VIDEO_MODEL = os.environ.get("MUSE_VIDEO_MODEL", "muse-video-2.0")
KEY = os.environ.get("MODEL_API_KEY")
if not KEY:
    raise SystemExit(
        "Set MODEL_API_KEY to your Model API key (create one at https://dev.meta.ai)"
    )
HEADERS = {"Authorization": f"Bearer {KEY}"}
MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
}


def _ok(r):
    """Raise with the API's own error message, not just the status code."""
    if not r.ok:
        raise RuntimeError(
            f"{r.request.method} {r.url} returned {r.status_code}: {r.text[:500]}"
        )
    return r


def ref(path):
    """An image input, {"image_url": data URL}, for `images` (edits) and `reference_images` (video)."""
    mime = MIME.get(Path(path).suffix.lower(), "image/webp")
    data = base64.b64encode(Path(path).read_bytes()).decode()
    return {"image_url": f"data:{mime};base64,{data}"}


def upload(path):
    """Upload a local image or clip and return its file id, for {"file_id": ...} inputs and previous_video."""
    with open(path, "rb") as f:
        r = requests.post(
            f"{API}/files",
            headers=HEADERS,
            data={"purpose": "user_data"},
            files={"file": f},
            timeout=300,
        )
    _ok(r)
    return r.json()["id"]


def image(body, out):
    """Send an image request and save the returned image (base64, WebP by default).

    A body with `images` goes to /images/edits; a body without goes to /images/generations.
    """
    endpoint = "edits" if "images" in body else "generations"
    r = requests.post(
        f"{API}/images/{endpoint}", headers=HEADERS, json=body, timeout=300
    )
    _ok(r)
    with open(out, "wb") as f:
        f.write(base64.b64decode(r.json()["data"][0]["b64_json"]))
    print(f"saved {out}")
    return out


def video(body, out, poll_seconds=10):
    """Send a video request body: create the job, poll it, download the MP4."""
    r = requests.post(f"{API}/videos", headers=HEADERS, json=body, timeout=60)
    _ok(r)
    job = r.json()
    started = time.time()
    while job["status"] in ("queued", "in_progress"):
        time.sleep(poll_seconds)
        r = requests.get(f"{API}/videos/{job['id']}", headers=HEADERS, timeout=60)
        if r.status_code == 404 and time.time() - started < 60:
            continue  # a brand-new job can take a few seconds to become visible
        _ok(r)
        job = r.json()
    if job["status"] != "completed":
        raise RuntimeError(f"video job ended as {job['status']}: {job.get('error')}")
    clip = requests.get(
        f"{API}/videos/{job['id']}/content", headers=HEADERS, timeout=300
    )
    _ok(clip)
    with open(out, "wb") as f:
        f.write(clip.content)
    print(f"saved {out}")
    return out
```

</details>

## Settings

`run.sh` reads these from the environment:

| Variable | Default | What it sets |
|---|---|---|
| `MODEL_API_KEY` | required | Your Model API key; create one in the [Model API dashboard](https://dev.meta.ai/) |
| `MUSE_IMAGE_MODEL` | `muse-image-2.0` | The image model |
| `MODEL_API_BASE_URL` | `https://api.meta.ai/v1` | Where the requests go |

## Run it

```bash
./run.sh            # three turns and two diff maps
python3 diff_map.py # redraw the diff maps from out/
```

Everything lands in `out/`: `turn_0.png`, `turn_1.png` and `turn_2.png`, and the diff maps `diff_01.png` and `diff_12.png`. [`run.py`](run.py) sends the request bodies under **The API calls**. A run makes 3 images and takes about half a minute.

## The API calls

**1 · Turn 0: generate the poster · `POST /v1/images/generations` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "A clean editorial product poster for a fictional ceramics brand. In the center, a faceted ceramic mug in a deep teal speckled glaze with a natural cork band around its base, standing on a pale sand-colored backdrop in soft window light, with a gentle soft shadow. Minimal, modern layout with generous negative space and a refined magazine feel. At the top, the headline \"Warm Up Season\" in large elegant serif type. Directly under the headline, a smaller line of text: \"Kiln & Tide · Handmade stoneware\". At the bottom right, in small type: \"Shop the winter collection\". No other text, no logos.",
  "size": "1024x1536",
  "output_format": "png"
}
```

**2 · Turn 1: change only the headline · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "Change only the headline at the top from \"Warm Up Season\" to \"Winter Blend\", in the same typeface, size, color and position. Keep everything else exactly as it is: the mug, its teal speckled glaze, the cork band, the backdrop, the light and shadows, the line \"Kiln & Tide · Handmade stoneware\" and the small \"Shop the winter collection\" at the bottom right.",
  "images": [
    {
      "image_url": "data:image/png;base64,<turn_0.png>"
    }
  ],
  "size": "1024x1536",
  "output_format": "png"
}
```

**3 · Turn 2: change only the glaze · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "Change only the mug's glaze color from deep teal to a warm terracotta, keeping its speckles, facets and sheen. Keep everything else exactly as it is: the mug's shape, the natural cork band, the backdrop, the light and shadows, and all of the text: \"Winter Blend\", \"Kiln & Tide · Handmade stoneware\" and \"Shop the winter collection\".",
  "images": [
    {
      "image_url": "data:image/png;base64,<turn_1.png>"
    }
  ],
  "size": "1024x1536",
  "output_format": "png"
}
```

These are the bodies `run.py` sends, prompts in full. In each edit, `image_url` carries the previous turn's PNG as a base64 data URL, which `ref()` builds from the saved file. Each response returns the image as base64 in `data[0].b64_json`, and `image()` saves it.

**4 · Diff maps · Python, runs locally**

```python
# Show what changed: subtract consecutive turns and color the difference (runs locally)
from PIL import Image, ImageChops, ImageOps


def diff_map(a, b, out, threshold=24):
    A = Image.open(a).convert("RGB")
    B = Image.open(b).convert("RGB").resize(A.size)
    r, g, b_ = ImageChops.difference(A, B).split()
    d = ImageChops.lighter(ImageChops.lighter(r, g), b_)  # largest change over R, G, B
    changed = sum(d.histogram()[threshold + 1 :]) / (A.width * A.height)
    ImageOps.colorize(
        d.point(lambda p: min(255, p * 4)), black="white", white="#0064E0"
    ).save(out)
    return changed


a = diff_map("out/turn_0.png", "out/turn_1.png", "out/diff_01.png")
b = diff_map("out/turn_1.png", "out/turn_2.png", "out/diff_12.png")
print(f"turn 0 to 1: {a:.1%} of pixels changed")
print(f"turn 1 to 2: {b:.1%} of pixels changed")
```

## Review the result

- **Text:** the headline reads “Warm Up Season” in turn 0 and “Winter Blend” after turn 1. “Kiln & Tide · Handmade stoneware” and “Shop the winter collection” read the same in every turn.
- **Glaze:** after turn 2 the mug is a warm terracotta, with its facets, speckles and cork band.
- **Where it changed:** in the diff maps, the strongest blue is the headline in turn 1 and the glaze in turn 2; in the reference run, 2.8% and 15.6% of pixels moved by more than 24 of 255.

## Next steps

- [Animate an explainer, stage by stage](../02_stage_by_stage_explainer/) uses the same one-change-per-edit idea to make video keyframes.
- [Tell a 30-second story with consistent characters](../01_multi_shot_story/) combines several references in one call.
- [Make a fast product ad from a single image](../03_single_image_product_ad/) starts a video from one edited image.
