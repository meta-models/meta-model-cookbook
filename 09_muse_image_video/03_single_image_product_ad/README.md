# Make a fast product ad from a single image

|  |  |
|---|---|
| **Section** | [Muse Image 2 and Muse Video 2](../) |
| **Time to complete** | ~15 min |
| **Models** | `muse-image-2.0`, `muse-video-2.0` |
| **Language** | Python |
| **Prerequisites** | Python 3.10+, `requests` and a `MODEL_API_KEY` (create one in the [Model API dashboard](https://dev.meta.ai/)). |

> [!NOTE]
> Generation is non-deterministic, so your results will differ.

Start with the product photo you already have. Muse Image 2 turns it into a product sheet: the can from three angles. Then it makes two keyframes from the photo and the sheet: an opening frame, with the can among yuzu fruit on a sunlit branch, and an end card, with the can at a pool's edge and the brand's words beside it. Muse Video 2 gets all four images and makes the whole 20-second ad in one continuous, fast-moving shot. The camera pulls away from the can on the branch, flies low through the orchard and out over a turquoise pool, rushes in to a second can on the pool's edge as a big splash erupts, and settles on the end card. One photo in; every other image comes from it. The product is the fictional Brightwater sparkling water, shown in a generated product photo; pass your own photo with `--product`.

**Flow:** Product photo → product sheet (Muse Image 2 edit) → end card and opening frame (edits of the photo and the sheet) → Muse Video 2, 20 s, one shot, with the photo, the sheet and both keyframes as references

## The inputs and the images

| Your product photo | The product sheet, made from the photo |
|---|---|
| ![A pale-yellow Brightwater yuzu sparkling water can on a gray background](assets/inputs/product.webp) | ![The same can three times on white: from the front and turned about 30 degrees each way](assets/product_sheet.webp) |
| **The opening frame** (keyframe for the start) | **The end card** (keyframe for the last seconds) |
| ![The can among yuzu fruit and leaves on a sunlit branch, an orchard behind it](assets/opening_frame.webp) | ![The can on a pool's stone edge, with BRIGHTWATER and Bright by nature on the left](assets/end_card.webp) |

## The ad

[![The end card: BRIGHTWATER, Bright by nature, beside the can at the pool's edge. Select to play the clip.](assets/poster.webp)](assets/brightwater_ad.mp4)

*Muse Video 2, 20 s, one continuous take with four references (the photo, the sheet and both keyframes): 1280x720 at 24 fps, with sound. Select the frame to play [`assets/brightwater_ad.mp4`](assets/brightwater_ad.mp4) (re-encoded for the repo).*

| 4 s · the orchard | 8.5 s · out over the pool | 11 s · the can ahead | 13 s · the splash | 19.9 s · the end card |
|---|---|---|---|---|
| ![The camera races low between the yuzu trees](assets/frame_04s.webp) | ![The camera leaves the orchard over the pool deck](assets/frame_08_5s.webp) | ![A second can stands on the pool's stone edge ahead](assets/frame_11s.webp) | ![A splash of pool water erupts around the can](assets/frame_13s.webp) | ![The end card: BRIGHTWATER and Bright by nature beside the can](assets/frame_19_9s.webp) |

## How it works

- **A product sheet keeps the can on-model.** The skill says sheets work better than single photos for props, so the first edit turns the photo into a sheet: the can from the front and turned about 30 degrees each way, with the label wrapping the curve and both lines of lettering readable. The video request still sends the photo first, because real photos carry the strongest identity.
- **Two keyframes, paired with the product references.** The opening frame sets the start (the can on a sunlit yuzu branch) and the end card sets the last seconds (the can at the pool's edge with the brand's words). The skill says to build keyframes from the same images as the sheet. So both are edits of the photo and the sheet, and the video request sends all four images: photo, sheet, opening frame and end card. The opening frame gets one more short edit that takes the can's color from the photo and keeps everything else, so every reference shows the same can.
- **Exact words, in quotes.** Every word that must appear is quoted in the prompts: "BRIGHTWATER" and "YUZU SPARKLING" on the can, and "BRIGHTWATER" with "Bright by nature." below it on the end card. The prompts also say which surface each line is on, that the lettering stays unchanged through the camera moves and the splash, and that the trees, water and sky carry no other writing. The end card image already carries the same words, so read its lettering before it goes into the video request.
- **One continuous 20-second take.** For 13 to 29 seconds with no dialogue, the skill says to make one take, not chunks. The prompt asks for "one continuous, fast-moving shot, no cuts, no speech", walks through each move in order, and gives the end card the last three seconds.
- **Name each reference, and keep the brief's words.** Each image is named at its first mention ("the can from @Image1", "the first frame @Image3", "the end card from @Image4"), and the prompt ends with a References list. The rest keeps the brief's own words and order, with the references and constraints added around them.

## With an agent

Give your agent the [image generation](https://dev.meta.ai/docs/skills/image-generation.md) and [video generation](https://dev.meta.ai/docs/skills/muse-video-2-guide.md) skills and this brief:

```text
Read https://dev.meta.ai/docs/skills/image-generation.md, https://dev.meta.ai/docs/skills/muse-video-2-guide.md, https://dev.meta.ai/docs/muse-image.md and https://dev.meta.ai/docs/muse-video.md, and follow the skills. Then use Muse Image 2 and Muse Video 2 to make a 20-second ad for my sparkling water from this product photo, in one continuous, fast-moving shot with no speech: start on the can among yuzu fruit on a sunlit branch, fly low through the orchard and out over a turquoise pool, land on the can at the pool's edge as a big splash erupts, and finish on an end card that reads "BRIGHTWATER" with "Bright by nature." below it. Keep the can exactly as in the photo.
```

The ad above came from this brief, with the video generation skill. The code below sends the same requests directly through the API: a product sheet and two keyframes first, then the whole ad in one continuous take, as the video skill recommends for a single action of up to about 30 seconds without dialogue.

## Setup

Install the dependencies and set your key:

```bash
pip install -r requirements.txt
export MODEL_API_KEY="LLM|..."
```

These endpoints take JSON bodies with fields the OpenAI SDK does not model
(`images`, `reference_images`, `duration`, `ratio`), so this recipe sends each body as
written with `requests`. [`media_api.py`](media_api.py) holds the whole client: `image()`
posts a body to `/v1/images/generations`, or to `/v1/images/edits` when it carries `images`,
and saves the base64 image; `video()` creates a `/v1/videos` job, polls it until it is
`completed`, and downloads the MP4; `upload()` sends a local file to `/v1/files` and returns
its id for `{"file_id": …}` inputs; and `ref()` turns a local file into an inline image input.
Model ids and the base URL come from the environment (see **Settings**).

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
| `MUSE_VIDEO_MODEL` | `muse-video-2.0` | The video model |
| `MODEL_API_BASE_URL` | `https://api.meta.ai/v1` | Where the requests go |

## Run it

The Brightwater product photo ships in [`assets/inputs/`](assets/inputs/). Pass your own with `--product`, and change the product description and the quoted words in the prompts to match it.

```bash
./run.sh                            # the Brightwater can
./run.sh --product my_product.png   # your product
```

Everything lands in `out/`: `product_sheet.png`, `end_card.png`, `opening_frame_draft.png`, `opening_frame.png` and `brightwater_ad.mp4`. [`run.py`](run.py) sends the full prompts under **Exact prompts**. It uploads each local image once and sends it by its file id. A run makes 4 images and 20 seconds of video and takes about 3 to 6 minutes.

## The API calls

`run.py` first uploads the product photo with `POST /v1/files` (form fields `purpose=user_data` and `file`) and gets back its id. Each image it makes is uploaded the same way before a later request uses it. The bodies below use placeholder ids such as `file-product`.

**1 · The product sheet: the can from three angles · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "A product reference sheet of the can from @Image1, shown three times side by side at the same scale on a plain white studio background with soft, even light: … In the rotated views the label wraps around the round body of the can, … Keep the can exactly as in @Image1 in every view: … The lettering reads exactly \"BRIGHTWATER\" and \"YUZU SPARKLING\" in every view. The background is plain and blank.",
  "images": [
    {"file_id": "file-product"}
  ],
  "size": "2048x1152",
  "output_format": "png"
}
```

**2 · The end card keyframe, from the photo and the sheet · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "A photorealistic advertising end card at the height of the can. The can from @Image1, shown from three angles in @Image2, stands upright on the wet stone edge of a turquoise swimming pool … On the left, over the softly out-of-focus turquoise water, large title text in white bold condensed capitals reads exactly \"BRIGHTWATER\", and directly below it, in smaller white type, the line \"Bright by nature.\" The water, stone and sky carry no other writing. Keep the can exactly as in @Image1: … its lettering reads exactly \"BRIGHTWATER\" and \"YUZU SPARKLING\".",
  "images": [
    {"file_id": "file-product"},
    {"file_id": "file-sheet"}
  ],
  "size": "1280x720",
  "output_format": "png"
}
```

**3 · The opening frame keyframe, from the photo and the sheet · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "A photorealistic advertising photo, close up, the camera slightly above the can and looking down a little, so the silver lid and pull tab show as in @Image1. The can from @Image1, shown from three angles in @Image2, stands upright, nestled among ripe yellow yuzu fruit and glossy green leaves on a sunlit branch of a yuzu tree. … Keep the can exactly as in @Image1, with the same slim proportions and the same soft, pale butter-yellow color: … its lettering reads exactly \"BRIGHTWATER\" and \"YUZU SPARKLING\".",
  "images": [
    {"file_id": "file-product"},
    {"file_id": "file-sheet"}
  ],
  "size": "1280x720",
  "output_format": "png"
}
```

**4 · The opening frame: the can's color from the photo · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "Change the color of the can's body in @Image1 to the soft, pale butter-yellow of the can in @Image2, a muted, creamy yellow. Keep the rest of @Image1 as it is, including the lettering \"BRIGHTWATER\" and \"YUZU SPARKLING\" on the can.",
  "images": [
    {"file_id": "file-draft"},
    {"file_id": "file-product"}
  ],
  "size": "1280x720",
  "output_format": "png"
}
```

**5 · The whole ad in one 20-second take · `POST /v1/videos` · request body**

```json
{
  "model": "muse-video-2.0",
  "prompt": "A 20-second ad for BRIGHTWATER sparkling water, in one continuous, fast-moving shot, no cuts, no speech. Start on the can from @Image1 among yuzu fruit on a sunlit branch, exactly as in the first frame @Image3. The camera pulls away and flies low and fast through the sunlit yuzu orchard, … The camera lands on that can, rushing in close to it, as a big splash of pool water erupts high behind and around it, … in the last three seconds it finishes on the end card from @Image4: … large white bold condensed capitals reading exactly \"BRIGHTWATER\" with the line \"Bright by nature.\" in smaller white type directly below it. The end card lettering stays still and unchanged until the end. …\n\nKeep the can exactly as in @Image1 and @Image2 throughout: …\n\nSound: upbeat instrumental music, rushing air, and the big splash. No speech.\n\nReferences: @Image1 is the product photo of the can; @Image2 shows the same can from three angles; @Image3 is the first frame; @Image4 is the final end card frame.",
  "reference_images": [
    {"file_id": "file-product"},
    {"file_id": "file-sheet"},
    {"file_id": "file-opening-frame"},
    {"file_id": "file-end-card"}
  ],
  "duration": 20,
  "ratio": "16:9"
}
```

The bodies show each call's shape with shortened prompts (…) and placeholder file ids. The video request leaves out `resolution`, so it stays at its default, 720p. Image edits and video calls also take an image inline, as `{"image_url": "…"}` with a URL or a data URL.

<details>
<summary>Exact prompts</summary>

**The product sheet · image edit**

```text
A product reference sheet of the can from @Image1, shown three times side by side at the same scale on a plain white studio background with soft, even light: on the left, the front view exactly as in @Image1; in the middle, the same can rotated about 30 degrees to the left; on the right, the same can rotated about 30 degrees to the right. In the rotated views the label wraps around the round body of the can, so the letters nearest the edge are narrower, foreshortened by the curve, and the whole word stays readable. Keep the can exactly as in @Image1 in every view: a tall slim 16 oz aluminum can with a pale butter-yellow matte body covered in small water droplets, a silver lid with a pull tab and a silver base, a white wave logo, the word "BRIGHTWATER" in white bold condensed capitals below the wave, and "YUZU SPARKLING" in green capitals between two short green lines below that. The lettering reads exactly "BRIGHTWATER" and "YUZU SPARKLING" in every view. The background is plain and blank.
```

**The end card · image edit**

```text
A photorealistic advertising end card at the height of the can. The can from @Image1, shown from three angles in @Image2, stands upright on the wet stone edge of a turquoise swimming pool in bright sunshine, the last droplets of a big splash falling around it and the turquoise water glittering behind it. The can stands in the right third of the frame. On the left, over the softly out-of-focus turquoise water, large title text in white bold condensed capitals reads exactly "BRIGHTWATER", and directly below it, in smaller white type, the line "Bright by nature." The water, stone and sky carry no other writing. Keep the can exactly as in @Image1: a tall slim pale butter-yellow matte aluminum can beaded with water droplets, a silver lid with a pull tab and a silver base, a white wave logo, "BRIGHTWATER" in white bold condensed capitals and "YUZU SPARKLING" in green capitals between two short green lines below it. The can faces the camera and its lettering reads exactly "BRIGHTWATER" and "YUZU SPARKLING".
```

**The opening frame · image edit**

```text
A photorealistic advertising photo, close up, the camera slightly above the can and looking down a little, so the silver lid and pull tab show as in @Image1. The can from @Image1, shown from three angles in @Image2, stands upright, nestled among ripe yellow yuzu fruit and glossy green leaves on a sunlit branch of a yuzu tree. Bright, clear late-morning sunlight filters through the leaves; behind it a yuzu orchard stretches away, softly out of focus. Keep the can exactly as in @Image1, with the same slim proportions and the same soft, pale butter-yellow color: a tall slim matte aluminum can beaded with water droplets, with a tapered neck under a silver lid, the pull tab visible on top, and a silver base, a white wave logo, "BRIGHTWATER" in white bold condensed capitals and "YUZU SPARKLING" in green capitals between two short green lines below it. The can faces the camera and its lettering reads exactly "BRIGHTWATER" and "YUZU SPARKLING".
```

**The opening frame, the can's color · image edit**

```text
Change the color of the can's body in @Image1 to the soft, pale butter-yellow of the can in @Image2, a muted, creamy yellow. Keep the rest of @Image1 as it is, including the lettering "BRIGHTWATER" and "YUZU SPARKLING" on the can.
```

**The ad · video, 20 s**

```text
A 20-second ad for BRIGHTWATER sparkling water, in one continuous, fast-moving shot, no cuts, no speech. Start on the can from @Image1 among yuzu fruit on a sunlit branch, exactly as in the first frame @Image3. The camera pulls away and flies low and fast through the sunlit yuzu orchard, racing between the trees, and out over a turquoise pool, skimming just above the glittering water toward a second can of the same drink standing still on the stone edge of the pool, visible ahead as the camera approaches. The camera lands on that can, rushing in close to it, as a big splash of pool water erupts high behind and around it, sparkling droplets flying through the sunlight. Then the camera settles, and in the last three seconds it finishes on the end card from @Image4: the can standing at the pool's edge on the right, and on the left, over the turquoise water, large white bold condensed capitals reading exactly "BRIGHTWATER" with the line "Bright by nature." in smaller white type directly below it. The end card lettering stays still and unchanged until the end. The trees, water and sky carry no other writing.

Keep the can exactly as in @Image1 and @Image2 throughout: a tall slim pale butter-yellow matte can beaded with water droplets, a silver lid with a pull tab, a silver base, a white wave logo, "BRIGHTWATER" in white bold condensed capitals and "YUZU SPARKLING" in green capitals between two short green lines below it. The lettering on the can reads exactly "BRIGHTWATER" and "YUZU SPARKLING" and stays unchanged through the camera moves and the splash.

Sound: upbeat instrumental music, rushing air, and the big splash. No speech.

References: @Image1 is the product photo of the can; @Image2 shows the same can from three angles; @Image3 is the first frame; @Image4 is the final end card frame.
```

</details>

## Review the result

In the reference run:

- **One shot:** no cuts, from the branch to the end card.
- **Product:** the can keeps its shape, color, wave logo, "BRIGHTWATER" and "YUZU SPARKLING" on the branch and at the pool.
- **End card:** "BRIGHTWATER" and "Bright by nature." fade in at about 15.5 s and hold to the end.
- **Sound:** upbeat instrumental music, rushing air and the splash, with no speech.

To check for cuts, use ffmpeg scene detection (threshold 0.3); a one-shot ad prints nothing:

```bash
ffmpeg -i out/brightwater_ad.mp4 -vf "select='gt(scene,0.3)',showinfo" -f null - 2>&1 | grep -o 'pts_time:[0-9.]*'
```

## Next steps

- [Tell a 30-second story with consistent characters](../01_multi_shot_story/) makes a character sheet for each character, then a 30-second story from the sheets.
- [Animate an explainer, stage by stage](../02_stage_by_stage_explainer/) pins a keyframe at both ends of each clip when the motion has to follow rules.
- [Edit precisely, one change at a time](../04_precise_multi_turn_edit/) changes one thing per turn and proves it with a diff map.
