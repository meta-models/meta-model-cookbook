# Animate an explainer, stage by stage

|  |  |
|---|---|
| **Section** | [Muse Image 2 and Muse Video 2](../) |
| **Time to complete** | ~20 min |
| **Models** | `muse-image-2.0`, `muse-video-2.0` |
| **Language** | Python |
| **Prerequisites** | Python 3.10+, `requests`, [ffmpeg](https://ffmpeg.org/) (for `--repair-from`), and a `MODEL_API_KEY` (create one in the [Model API dashboard](https://dev.meta.ai/)). |

> [!NOTE]
> Generation is non-deterministic, so your results will differ.

Both are stovetop brewers that use steam pressure to push water up. In the moka pot, water rises through the coffee and up a central column into the top chamber. In the siphon, it rises into the upper funnel, brews there, and is pulled back down through a filter as the lower flask cools. Muse Image 2 draws each stage first, changing only the liquids and the flames; Muse Video 2 animates through all four stages in one 20-second take, so the liquid moves the way it really does.

**Flow:** Stage 1 (generate) → stages 2, 3 and 4 (edits, each of the stage before) → Muse Video 2, one 20 s take through all four → review → optional repair: keep the first 15 s and regenerate the last 5 s as a continuation

## The stages

Each stage is a Muse Image 2 image at 1280x720, the clip's 16:9 size. Stages 2 to 4 are edits that change only the liquids and the right burner:

| Stage 1 · start | Stage 2 · rising | Stage 3 · burner off | Stage 4 · end |
|---|---|---|---|
| ![Stage 1: both burners lit, clear water below, dry grounds above](assets/stage1_start.webp) | ![Stage 2: coffee in the moka's top chamber, the siphon brewing in the upper funnel](assets/stage2_rising.webp) | ![Stage 3: the siphon's burner off, coffee running down into the lower flask](assets/stage3_burner_off.webp) | ![Stage 4: the moka's top chamber about 60 percent full, the siphon coffee in the lower flask](assets/stage4_end.webp) |

| Stage | In the clip | What it shows |
|---|---|---|
| 1 | the first frame | Both burners lit. Clear water in the moka's water chamber and in the siphon's lower flask; dry grounds in the filter basket and on the glass filter. |
| 2 | about 8 s | Coffee comes out of the moka's central column, and the collecting chamber is about a third full. The siphon's water is up in the upper funnel, brewing under a light-brown foam. |
| 3 | about 15 s | The moka's collecting chamber is about half full. The siphon's burner is off, and the coffee runs down the tube into the lower flask. |
| 4 | the last frame | The moka's collecting chamber is about 60 percent full, over a nearly empty water chamber. All the siphon coffee is in the lower flask, with a dome of spent grounds on the glass filter. |

## The clip

[![The explainer at 15 s: the moka pot's burner lit, the siphon's coffee draining into the lower flask. Select to play the clip.](assets/frame_15s.webp)](assets/moka_vs_siphon.mp4)

*Muse Video 2: one 20-second take through the four stages, with the stages as references. The reference run then regenerated the last 5 s as a continuation of the first 15 s and kept it. 1280x720 at 24 fps, with sound. Select the frame to play [`assets/moka_vs_siphon.mp4`](assets/moka_vs_siphon.mp4) (re-encoded for the repo).*

| 0 s · both burners lit | 5 s · coffee leaves the column | 8 s · the siphon brews | 13 s · the siphon's burner is off | 15 s · the siphon drains | 17.5 s · grounds left on the filter | 20 s · both done |
|---|---|---|---|---|---|---|
| ![Both burners lit: clear water below, dry grounds above](assets/frame_00s.webp) | ![Coffee runs down the moka's column; water reaches the siphon's upper funnel](assets/frame_05s.webp) | ![The moka's top chamber fills; the siphon brews under foam](assets/frame_08s.webp) | ![The siphon's burner is off and coffee starts down the tube](assets/frame_13s.webp) | ![The siphon's coffee drains into the lower flask](assets/frame_15s.webp) | ![The upper funnel is drained, with a dome of grounds on the filter](assets/frame_17_5s.webp) | ![The end: the moka about 60 percent full, the siphon coffee in the lower flask](assets/frame_20s.webp) |

## How it works

- **Draw each stage first.** Stage 1 is a generation at `1280x720`, the size of the 16:9 clip. Stages 2, 3 and 4 are edits (`/v1/images/edits`, with the stage before in `images`) that change only the liquids and the right burner and keep the devices, the burners, the layout and the labels. So every image the video gets shows the same scene, as the skill asks: make every reference agree. Stage 4 takes two edits: the first ends both brews, the second sets the moka pot's final levels.
- **Name every part, and quote every label.** The stage 1 prompt names each part the physics depends on, from bottom to top: the water chamber, the filter basket in its neck, the solid floor of the collecting chamber and the hollow central column. It quotes the six labels word for word and says they are the only text. The video prompt quotes them again and says they are already printed before the shot begins and stay unchanged.
- **Animate in one take.** For about 13 to 29 seconds with no dialogue, the skill says to make one take, not chunks. The four stages go in `reference_images`, and the prompt names them `@Image1` to `@Image4`, each with its moment: the first frame, about 8 s, about 15 s and the last frame. It asks for one continuous shot with no cuts, a locked-off camera, and no speech or music.
- **Give the motion a direction and a clock.** The prompt says where each level is at 8, 15 and 20 s, and that "the water in the bottom chamber only goes down and the coffee in the top chamber only goes up". The left burner burns "from the first frame to the last"; the siphon's burner switches off at 12 s, and "it is the only burner that goes out".
- **Review, then regenerate the end as a continuation when needed.** This is the skill's step for long clips. Watch the whole take. To give its end another take, keep the opening, cut at a quiet moment on whole 8-frame groups, and upload it with `/v1/files`. Then regenerate the rest as a continuation with `previous_video` and the last stage as the reference, join the two, and compare the result with the original. The reference run regenerated the last 5 s as a continuation of the first 15 s and kept it; `./run.sh --repair-from 15` does the same.

## With an agent

Give your agent the [image generation](https://dev.meta.ai/docs/skills/image-generation.md) and [video generation](https://dev.meta.ai/docs/skills/muse-video-2-guide.md) skills and this brief:

```text
Read https://dev.meta.ai/docs/skills/image-generation.md, https://dev.meta.ai/docs/skills/muse-video-2-guide.md, https://dev.meta.ai/docs/muse-image.md and https://dev.meta.ai/docs/muse-video.md, and follow the skills. Then use Muse Image 2 and Muse Video 2 to make a 20-second split-screen explainer with no speech and no music: a cutaway moka pot on the left and a glass siphon coffee maker on the right, each on a gas burner. In the moka pot, steam pressure pushes the water up through the coffee and the central column into the top chamber. In the siphon, the water rises into the upper funnel and brews there; when the burner switches off, the coffee is pulled back down through the filter into the lower flask. Label the parts "Water chamber", "Filter basket" and "Collecting chamber" on the left, and "Upper funnel", "Glass filter" and "Lower flask" on the right. Draw each stage as an image first, then animate between them.
```

The reference run used this brief with the video generation skill. The code below draws every stage with Muse Image 2 and animates between them with Muse Video 2.

## Setup

Install the dependencies and set your key:

```bash
pip install -r requirements.txt
export MODEL_API_KEY="LLM|..."
```

These endpoints take JSON bodies with fields the OpenAI SDK does not model
(`images`, `reference_images`, `duration`, `ratio`, `previous_video`), so this recipe sends
each body as written with `requests`. [`media_api.py`](media_api.py) holds the whole client:
`image()` posts a body to `/v1/images/generations`, or to `/v1/images/edits` when it carries
`images`, and saves the base64 image; `video()` creates a `/v1/videos` job, polls it until it
is `completed`, and downloads the MP4; `ref()` turns a local file into an image input; and
`upload()` sends a local file to `/v1/files` and returns its id, for `previous_video`. Model
ids and the base URL come from the environment (see **Settings**).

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
| `FFMPEG` | `ffmpeg` | The ffmpeg binary `run.py` uses for `--repair-from` |

## Run it

```bash
./run.sh                    # the stages and the 20-second take
./run.sh --repair-from 15   # keep the take's first 15 s, regenerate the last 5 s
```

Everything lands in `out/`: the stage images (`stage1_start.png`, `stage2_rising.png`, `stage3_burner_off.png`, `stage4_end.png`, and `stage4_draft.png` from stage 4's first edit) and the take, `moka_vs_siphon.mp4`. [`run.py`](run.py) sends the full prompts under **Exact prompts**, with local files sent inline as base64 data URLs. A run makes 5 images and 20 seconds of video and takes about 2 to 4 minutes.

**Regenerate the end.** Watch the take first. `--repair-from SECONDS` keeps the take's first SECONDS and regenerates the rest as a continuation, in whole seconds from 4 to 16 (at 24 fps, every second is three whole 8-frame groups). It works on the take already in `out/`, and makes one first if there is none. It writes the kept opening (`opening.mp4`), the continuation (`continuation.mp4`) and the joined clip (`moka_vs_siphon_repaired.mp4`). `--repair-from 15` adds 5 seconds of video and about a minute. Cut at a quiet moment in the sound. The continuation prompt describes the last 5 seconds; `run.py` puts in the number of seconds left, so for another cut, check that the rest of the prompt still fits.

## The API calls

**1 · Stage 1: name every part · `POST /v1/images/generations` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "A clean split-screen technical explainer illustration on a plain light warm-gray background, divided down the middle by a thin vertical white line. … Left half: an aluminum octagonal moka pot in a vertical cutaway, … From bottom to top: the bottom water chamber filled with clear water up to just below the brass safety valve; the funnel-shaped metal filter basket seated in the neck of the water chamber, … Right half: a glass siphon coffee maker in a slim metal stand: … Six labels in large, clean dark-gray sans-serif type, … These six labels are the only text; …",
  "size": "1280x720",
  "output_format": "png"
}
```

**2 · Stage 2: change only the liquids · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "The same explainer illustration a little later in both brewing processes. Change only the liquids, as follows. Left, moka pot: the water level in the bottom water chamber has dropped to about one third of the chamber; … Right, siphon: almost all of the water has risen up through the glass tube into the upper funnel, … Keep the two devices, the gas burners, the divider line, the background, the camera view and all six labels (…) with their leader lines exactly as they are.",
  "images": [
    {"image_url": "https://example.com/stage1_start.png"}
  ],
  "size": "1280x720",
  "output_format": "png"
}
```

**3 · Stage 3: the siphon's burner switches off · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "The same explainer illustration a little later in both brewing processes. Change only the liquids and the right burner, as follows. Left, moka pot: the top collecting chamber is now about two thirds full of dark brown coffee … Right, siphon: the right gas burner is switched off, its burner head dark with no flame. … Keep the two devices, … exactly as they are.",
  "images": [
    {"image_url": "https://example.com/stage2_rising.png"}
  ],
  "size": "1280x720",
  "output_format": "png"
}
```

**4 · Stage 4, first edit: the end of both brews · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "The same explainer illustration at the end of both brewing processes. Change only the liquids, as follows. … Right, siphon: the burner stays off with no flame. All of the coffee has been drawn down into the lower flask, … the upper funnel is empty except for a low dome of spent wet coffee grounds resting on the glass filter. Keep the two devices, … exactly as they are.",
  "images": [
    {"image_url": "https://example.com/stage3_burner_off.png"}
  ],
  "size": "1280x720",
  "output_format": "png"
}
```

**5 · Stage 4, second edit: the moka pot's final levels · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "Change only the moka pot on the left: raise the dark brown coffee in the top collecting chamber a little, to about 60 percent full; … and make the bottom water chamber hold only a thin clear layer of water … The siphon on the right stays exactly as it is.",
  "images": [
    {"image_url": "https://example.com/stage4_draft.png"}
  ],
  "size": "1280x720",
  "output_format": "png"
}
```

**6 · The take: one 20-second shot through the four stages · `POST /v1/videos` · request body**

```json
{
  "model": "muse-video-2.0",
  "prompt": "A 20-second split-screen explainer animation with no speech and no music, one continuous shot with no cuts and a locked-off static camera. It animates between the four stage drawings in order: it starts exactly on the stage drawing in @Image1, passes through the stage drawing in @Image2 at about 8 seconds and the stage drawing in @Image3 at about 15 seconds, and ends on the stage drawing in @Image4. … Left, moka pot: the left burner under the moka pot keeps burning with blue flames from the first frame to the last. … Throughout the clip the water in the bottom chamber only goes down and the coffee in the top chamber only goes up. … Right, siphon: … At 12 seconds the right burner under the siphon switches off and its blue flame goes out; it is the only burner that goes out. … Labels: six labels in dark-gray sans-serif type with thin leader lines, already printed on the background before the shot begins and unchanged throughout. … No speech, no music. … References: @Image1 is stage 1 and the first frame; @Image2 is stage 2, at about 8 seconds; @Image3 is stage 3, at about 15 seconds; @Image4 is stage 4 and the last frame.",
  "reference_images": [
    {"image_url": "https://example.com/stage1_start.png"},
    {"image_url": "https://example.com/stage2_rising.png"},
    {"image_url": "https://example.com/stage3_burner_off.png"},
    {"image_url": "https://example.com/stage4_end.png"}
  ],
  "duration": 20,
  "ratio": "16:9"
}
```

**7 · With `--repair-from 15`: upload the kept opening · `POST /v1/files` · multipart form**

```text
purpose=user_data
file=opening.mp4    the take's first 15 s: 360 frames at 24 fps, 1280x720, with sound
```

The response carries the file's id: `{"id": "file-…", "object": "file", "purpose": "user_data", …}`.

**8 · With `--repair-from 15`: the last 5 s as a continuation · `POST /v1/videos` · request body**

```json
{
  "model": "muse-video-2.0",
  "prompt": "Continue the previous video as one continuous shot with no cuts, with the same locked-off static camera and the same split-screen layout, no speech and no music. These are the last 5 seconds of the explainer, and they end on the stage drawing in @Image1. … The coffee in the top chamber stays in the top chamber. … A low dome of spent coffee grounds is left on the glass filter, inside the clear glass upper funnel, which stays in place on top of the flask. … References: @Image1 is the final stage drawing and the last frame.",
  "reference_images": [
    {"image_url": "https://example.com/stage4_end.png"}
  ],
  "previous_video": {"file_id": "file-…"},
  "duration": 5,
  "ratio": "16:9"
}
```

The bodies show each call's shape with shortened prompts (…) and placeholder URLs. Image edits and video calls take each image as an object such as `{"image_url": "…"}`, where the URL can be a data URL. `run.py` then joins the take's first 15 s and the continuation with ffmpeg, in one encode.

<details>
<summary>Exact prompts</summary>

**Stage 1 · image generate**

```text
A clean split-screen technical explainer illustration on a plain light warm-gray background, divided down the middle by a thin vertical white line. Realistic, softly lit cutaway-diagram style, viewed straight from the front at eye level; both devices are the same height and stand at the same level, each on its own small black gas burner with a ring of blue flames under it.

Left half: an aluminum octagonal moka pot in a vertical cutaway, with its front half cut away so the inside is visible. From bottom to top: the bottom water chamber filled with clear water up to just below the brass safety valve; the funnel-shaped metal filter basket seated in the neck of the water chamber, filled level to its rim with dark ground coffee, its narrow tube reaching down into the water; directly on top of the basket, the solid metal floor of the top collecting chamber with a round perforated metal filter plate pressed onto the coffee, so the coffee is fully enclosed between the two halves; and the top collecting chamber, still empty, with the hollow central column rising from the middle of its floor to just below the lid and open at its top. The cut edges of the metal walls show as thin clean cross-sections.

Right half: a glass siphon coffee maker in a slim metal stand: a round glass lower flask filled with clear water; the tall glass upper funnel seated in the flask's neck, its long glass tube reaching down into the water to near the bottom of the flask; a glass filter seated at the bottom of the upper funnel, over the top of the tube; and a small heap of dry ground coffee resting on the glass filter in the otherwise empty upper funnel.

Six labels in large, clean dark-gray sans-serif type, each with a thin straight leader line ending in a small dot on its part. On the left, in the empty space left of the moka pot, from top to bottom: "Collecting chamber" pointing to the top collecting chamber, "Filter basket" pointing to the filter basket, "Water chamber" pointing to the bottom water chamber. On the right, in the empty space right of the siphon, from top to bottom: "Upper funnel" pointing to the upper funnel, "Glass filter" pointing to the glass filter, "Lower flask" pointing to the lower flask. These six labels are the only text; everything else, including the background, the burners and the devices, carries no writing, numbers or logos.
```

**Stage 2 · image edit of stage 1**

```text
The same explainer illustration a little later in both brewing processes. Change only the liquids, as follows. Left, moka pot: the water level in the bottom water chamber has dropped to about one third of the chamber; the ground coffee in the filter basket is now dark and wet; dark brown coffee bubbles up out of the side opening near the top of the hollow central column and runs down the outside of the column into the top collecting chamber, which is about one third full of dark brown coffee with a thin light-brown crema. The space between the top of the column and the lid is clear and empty. Right, siphon: almost all of the water has risen up through the glass tube into the upper funnel, where it has mixed with the ground coffee into a dark brown brew that fills the funnel about two thirds of the way, with a thin layer of light-brown foam on top; the lower flask now holds only a shallow layer of clear water below the end of the tube, with small bubbles rising from the tube's tip. Both burners still burn with blue flames. Keep the two devices, the gas burners, the divider line, the background, the camera view and all six labels ("Collecting chamber", "Filter basket", "Water chamber", "Upper funnel", "Glass filter", "Lower flask") with their leader lines exactly as they are.
```

**Stage 3 · image edit of stage 2**

```text
The same explainer illustration a little later in both brewing processes. Change only the liquids and the right burner, as follows. Left, moka pot: the top collecting chamber is now about two thirds full of dark brown coffee with a light-brown crema; the coffee surface stays below the top of the hollow central column, whose upper part still rises clearly above the coffee, and a last trickle of coffee runs out of the side opening near the top of the column; and the bottom water chamber holds only a shallow layer of water at its very bottom. The left burner still burns with blue flames. Right, siphon: the right gas burner is switched off, its burner head dark with no flame. The coffee is being drawn back down through the glass filter: the brew in the upper funnel has sunk to about half its previous level, and dark brown coffee streams out of the bottom end of the glass tube into the lower flask, which is now about half full of dark brown coffee. Keep the two devices, the gas burners, the divider line, the background, the camera view and all six labels ("Collecting chamber", "Filter basket", "Water chamber", "Upper funnel", "Glass filter", "Lower flask") with their leader lines exactly as they are.
```

**Stage 4, first edit · image edit of stage 3**

```text
The same explainer illustration at the end of both brewing processes. Change only the liquids, as follows. Left, moka pot: unchanged, the top collecting chamber stays about two thirds full of dark brown coffee below the top of the central column, and the bottom water chamber nearly empty; the left burner still burns with blue flames. Right, siphon: the burner stays off with no flame. All of the coffee has been drawn down into the lower flask, which is now filled with dark brown coffee to the same level the clear water had at the start; the upper funnel is empty except for a low dome of spent wet coffee grounds resting on the glass filter. Keep the two devices, the gas burners, the divider line, the background, the camera view and all six labels ("Collecting chamber", "Filter basket", "Water chamber", "Upper funnel", "Glass filter", "Lower flask") with their leader lines exactly as they are.
```

**Stage 4, second edit · image edit of the first**

```text
Change only the moka pot on the left: raise the dark brown coffee in the top collecting chamber a little, to about 60 percent full; the upper part of the hollow central column, including its side opening, still stands well above the light-brown crema surface; and make the bottom water chamber hold only a thin clear layer of water over a clean, bright aluminum floor with clean walls. The left burner still burns with blue flames. Keep the two devices, the gas burners, the divider line, the background, the camera view and all six labels ("Collecting chamber", "Filter basket", "Water chamber", "Upper funnel", "Glass filter", "Lower flask") with their leader lines exactly as they are. The siphon on the right stays exactly as it is.
```

**The take · video, 20 s, stages 1 to 4 as references**

```text
A 20-second split-screen explainer animation with no speech and no music, one continuous shot with no cuts and a locked-off static camera. It animates between the four stage drawings in order: it starts exactly on the stage drawing in @Image1, passes through the stage drawing in @Image2 at about 8 seconds and the stage drawing in @Image3 at about 15 seconds, and ends on the stage drawing in @Image4. All four drawings show the same scene: a cutaway aluminum moka pot on a gas burner in the left half and a glass siphon coffee maker on a gas burner in the right half, divided by a thin vertical white line, on a plain light warm-gray background. The devices, the burners, the layout and the labels stay exactly as drawn; only the liquids, the bubbles and the right burner's flame change.

Left, moka pot: the left burner under the moka pot keeps burning with blue flames from the first frame to the last. From 0 to 3 seconds the water in the bottom water chamber heats and small bubbles form. From 3 seconds, steam pressure pushes the water up through the coffee and the central column into the top chamber: the water goes up the filter basket's tube and through the ground coffee, which stays packed in the filter basket and darkens, and dark brown coffee bubbles out of the side opening near the top of the hollow central column and runs down into the top collecting chamber. The water level in the bottom water chamber falls steadily: about one third full at 8 seconds, a shallow layer at 15 seconds, a thin layer over the bare floor at 20 seconds. At the same time the coffee level in the top collecting chamber rises steadily: about one third full at 8 seconds, about half full at 15 seconds and about 60 percent full at 20 seconds, with the top of the column always standing above the coffee. Throughout the clip the water in the bottom chamber only goes down and the coffee in the top chamber only goes up.

Right, siphon: from 0 to 3 seconds the water in the lower flask heats over the blue flame and starts to bubble. From 3 to 8 seconds the water rises up through the glass tube into the upper funnel, the level in the lower flask falling as the funnel fills, and the water soaks the ground coffee and turns dark brown. From 8 to 12 seconds the coffee brews in the upper funnel, gently bubbling under a light-brown foam, while a shallow layer of water stays in the flask below the end of the tube. At 12 seconds the right burner under the siphon switches off and its blue flame goes out; it is the only burner that goes out. From 12 to 20 seconds the coffee is pulled back down through the glass filter and the tube into the lower flask: the level in the upper funnel sinks while dark brown coffee streams out of the bottom end of the tube and the lower flask fills up, leaving a low dome of spent coffee grounds on the glass filter.

Labels: six labels in dark-gray sans-serif type with thin leader lines, already printed on the background before the shot begins and unchanged throughout. On the left, from top to bottom, they read exactly "Collecting chamber", "Filter basket" and "Water chamber"; on the right, from top to bottom, "Upper funnel", "Glass filter" and "Lower flask". The background, the devices and the burners carry no other writing.

Sound: only the soft hiss of the gas flames, the bubbling and gurgling of the liquids, and a click as the right burner switches off. No speech, no music.

References: @Image1 is stage 1 and the first frame; @Image2 is stage 2, at about 8 seconds; @Image3 is stage 3, at about 15 seconds; @Image4 is stage 4 and the last frame.
```

**The continuation · video, 5 s, with `--repair-from 15` (`run.py` puts in the seconds left)**

```text
Continue the previous video as one continuous shot with no cuts, with the same locked-off static camera and the same split-screen layout, no speech and no music. These are the last 5 seconds of the explainer, and they end on the stage drawing in @Image1.

Left, moka pot: the left burner under the moka pot keeps burning with blue flames to the last frame. Steam pressure pushes the last of the water up through the coffee and the central column into the top chamber: a last gentle sputter of coffee comes out of the side opening near the top of the hollow central column and runs down into the top collecting chamber, whose coffee level rises slightly to about 60 percent full, with the top of the column standing above the coffee. The bottom water chamber ends with only a thin layer of water over its bare floor. The coffee in the top chamber stays in the top chamber.

Right, siphon: the right burner under the siphon stays off. The coffee keeps being pulled back down through the glass filter and the tube into the lower flask: the level in the upper funnel sinks until the funnel is empty, while dark brown coffee streams out of the bottom end of the tube and the lower flask fills up. A low dome of spent coffee grounds is left on the glass filter, inside the clear glass upper funnel, which stays in place on top of the flask.

Labels: the six labels in dark-gray sans-serif type with thin leader lines stay exactly as they are, unchanged to the last frame. On the left, from top to bottom, they read exactly "Collecting chamber", "Filter basket" and "Water chamber"; on the right, from top to bottom, "Upper funnel", "Glass filter" and "Lower flask". The background, the devices and the burners carry no other writing.

Sound: only the soft hiss of the left gas flame and the gurgling of the liquids. No speech, no music.

References: @Image1 is the final stage drawing and the last frame.
```

</details>

## Review the result

Watch the clip zoomed in on each brewer. In the reference run, both burners are lit at the start, the water rises through the moka pot's central column and into the siphon's upper funnel, the siphon's coffee is drawn back down through the filter after its burner switches off, and all six labels stay in place and legible from the first frame to the last.

After `--repair-from`, `run.py` prints the repaired clip's length, frame size, frame rate and whether it has sound. To look closer, pull frames with ffmpeg, four per second:

```bash
mkdir -p out/frames
ffmpeg -i out/moka_vs_siphon_repaired.mp4 -vf fps=4 out/frames/%03d.png
```

## Next steps

- [Tell a 30-second story with consistent characters](../01_multi_shot_story/) passes character sheets instead of stages.
- [Make a fast product ad from a single image](../03_single_image_product_ad/) makes a 20-second take from one opening frame.
- [Edit precisely, one change at a time](../04_precise_multi_turn_edit/) proves what an edit changed with a diff map.
