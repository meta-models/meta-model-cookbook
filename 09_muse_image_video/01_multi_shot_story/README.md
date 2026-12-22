# Tell a 30-second story with consistent characters

|  |  |
|---|---|
| **Section** | [Muse Image 2 and Muse Video 2](../) |
| **Time to complete** | ~20 min |
| **Models** | `muse-image-2.0`, `muse-video-2.0` |
| **Language** | Python |
| **Prerequisites** | Python 3.10+, `requests`, `ffmpeg` (for `--repair-from`), and a `MODEL_API_KEY` (create one in the [Model API dashboard](https://dev.meta.ai/)). |

> [!NOTE]
> Generation is non-deterministic, so your results will differ.

On a snowy morning, Pip, a felt hedgehog puppet, opens a tiny tea shop and turns the door sign to "OPEN". Pip spots Wren, a felt sparrow, on the frosty window ledge, carries it inside and pours it the first cup of the day. Muse Image 2 makes a character sheet for each puppet. Muse Video 2 makes the whole 30-second story in one take, with only the two sheets as references and no speech or music. After a review, the reference run regenerated the ending from 22 s as a continuation and kept it. An agent made this run from the brief under [With an agent](#with-an-agent), following the video generation skill. The code below sends the same requests.

**Flow:** Pip sheet + Wren sheet (Muse Image 2) → Muse Video 2, one 30-second take in five shots → review → the ending from 22 s regenerated as a continuation (8 s) → joined with ffmpeg, 30 s

## The character sheets

| Pip | Wren |
|---|---|
| ![Pip, a felt hedgehog puppet in a mustard knitted scarf: front, side and back views and a head close-up](assets/pip_sheet.webp) | ![Wren, a felt sparrow puppet in a red bobble hat: front, side and back views and a head close-up](assets/wren_sheet.webp) |

*Muse Image 2, 2048x1152, shown at 1400 px wide: front, side and back views and a head close-up, at the same scale, with no labels.*

## The film

https://github.com/user-attachments/assets/f63c6ffe-e399-43ce-8b0f-e375e3893bac

*Muse Video 2 from the two sheets: 30 s at 1280x720 and 24 fps, with sound. Seconds 22 to 30 come from the 8-second continuation.*

| 1.5 s · "PIP'S TEA" | 8 s · "CLOSED" | 9.5 s · "OPEN" | 14 s · Wren on the ledge | 17.5 s · scooped up | 25.5 s · the first cup |
|---|---|---|---|---|---|
| ![Pip opens the door under the PIP'S TEA sign on a snowy street at dawn](assets/frame_01_5s.webp) | ![The sign on the door reads CLOSED](assets/frame_08s.webp) | ![Pip has turned the door sign to OPEN](assets/frame_09_5s.webp) | ![Wren sits on the frosty window ledge](assets/frame_14s.webp) | ![Pip scoops Wren up in both paws](assets/frame_17_5s.webp) | ![Pip pours tea into Wren's cup at the counter](assets/frame_25_5s.webp) |

## How it works

- **Character sheets first.** The skill says to make a multi-angle sheet for each character before the video. Each Muse Image 2 sheet shows the puppet from the front, the side and the back, plus a head close-up, at the same scale on a plain background with no labels. Each prompt gives the puppet an explicit size (Pip about 20 cm, Wren about 10 cm), as the skill advises for non-human characters.
- **The sheets go in by file id.** Both sheets are uploaded once with `/v1/files`. Every video request passes them in `reference_images` as `{"file_id": …}`, Pip first and Wren second. The prompt names each one at first mention, "Pip from @Image1" and "Wren from @Image2", and ends with a short References list.
- **One long take, then repair the end.** Above about 20 seconds, the skill suggests segments of about 20 seconds or less (about 10 seconds when the scene has many beats), for example each extending the previous one. It also describes starting from one long take, which has no seams, and repairing its end; this recipe takes that route. The reference run followed an earlier version of the skill, so an agent following the current one may split the story into segments instead. The prompt keeps the brief's own words as its core and adds a list of five shots.
- **Say what to hear and what to read.** The prompt says "No speech. No music." and names the sounds it wants: wind, crunching snow, a door bell, a kettle and tea pouring. It quotes the exact words on each sign, says which surface each is on and that the lettering stays unchanged through every camera move, and names the surfaces that stay blank.
- **Review, then regenerate the ending as a continuation.** This is the skill's review-and-repair step: keep the good opening, cut at a quiet moment, and regenerate the rest as a continuation of it. The reference run regenerated the ending from 22 s as a continuation and kept it. It sent seconds 2 to 22 of the take as `previous_video` (at 24 fps and 1280x720, in whole 8-frame groups). It passed the same two sheets again, started the prompt with "Hard cut to inside the warm, cozy tea shop", and asked for 8 seconds. ffmpeg then joined the first 22 seconds and the new 8 into one 30-second film, which was compared with the original take before it was kept.

## With an agent

Give your agent the [image generation](https://dev.meta.ai/docs/skills/image-generation.md) and [video generation](https://dev.meta.ai/docs/skills/muse-video-2-guide.md) skills and this brief:

```text
Read https://dev.meta.ai/docs/skills/image-generation.md, https://dev.meta.ai/docs/skills/muse-video-2-guide.md, https://dev.meta.ai/docs/muse-image.md and https://dev.meta.ai/docs/muse-video.md, and follow the skills. Then use Muse Image 2 and Muse Video 2 to make a 30-second stop-motion-style story with no speech and no music. Pip, a felt hedgehog puppet in a mustard knitted scarf, opens a tiny tea shop on a snowy street at dawn. The sign above the door reads "PIP'S TEA", and Pip turns the door sign to "OPEN". Pip spots Wren, a felt sparrow puppet in a red bobble hat, on the frosty window ledge, brings it inside and pours it the first cup of the day. Make a character sheet for Pip and one for Wren first, then make the video from the sheets.
```

The reference run used this brief with the video generation skill. The code below makes the same story directly through the API: a character sheet for each character first, then the whole story in one take; `./run.sh --repair-from 22` regenerates its end as a continuation, as the video skill describes.

## Setup

Install the dependencies and set your key:

```bash
pip install -r requirements.txt
export MODEL_API_KEY="LLM|..."
```

These endpoints take JSON bodies with fields the OpenAI SDK does not model
(`images`, `reference_images`, `previous_video`, `duration`, `ratio`), so this recipe sends
each body as written with `requests`. [`media_api.py`](media_api.py) holds the whole client:
`image()` posts a body to `/v1/images/generations`, or to `/v1/images/edits` when it carries
`images`, and saves the base64 image; `video()` creates a `/v1/videos` job, polls it until it
is `completed`, and downloads the MP4; `upload()` sends a local file to `/v1/files` and
returns its id, for `{"file_id": …}` inputs and `previous_video`; and `ref()` turns a local
file into an inline image input. Model ids and the base URL come from the environment
(see **Settings**).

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
| `FFMPEG` | `ffmpeg` | The ffmpeg binary `run.py --repair-from` uses |

## Run it

```bash
./run.sh                    # the two sheets and the 30-second take
./run.sh --repair-from 22   # keep 0 to 22 s of the take, regenerate the rest, join the two
```

Everything lands in `out/`: `pip_sheet.png`, `wren_sheet.png`, `file_ids.json` (the sheets' file ids) and the take, `pips_tea.mp4`. Watch the take before you repair it.

`--repair-from SECONDS` keeps the take up to that second and regenerates the rest as a continuation. It adds `pips_tea_tail.mp4` (the part sent as `previous_video`), the new ending `pips_tea_ending.mp4` and the joined film `pips_tea_repaired.mp4`. It reuses the sheets, their file ids and the take in `out/`; on an empty `out/` it makes them first. Pick a quiet moment in the sound, at or before the part you want to replace, and change `ENDING` in [`run.py`](run.py) to describe what happens from there. `--ending-gain DB` sets the volume change for the new ending's sound; the default, -3.4, is what the reference run used.

[`run.py`](run.py) sends the full prompts under **Exact prompts**. A run makes 2 images and 30 seconds of video and takes about 3 to 5 minutes. `--repair-from 22` adds 8 seconds of video and about 2 to 3 minutes (2 images and 38 seconds of video in all, on an empty `out/`).

## The API calls

**1 · Pip's character sheet · `POST /v1/images/generations` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "Character sheet for a stop-motion animation puppet, photographed in a studio. Pip, a handmade felt hedgehog puppet about 20 cm (8 inches) tall, … and a mustard-yellow knitted scarf wrapped once around the neck with two fringed ends hanging down the front. … Four views of the same puppet side by side on one sheet, … a full-body front view, a full-body side view in profile facing left, a full-body back view, and a close-up head shot of the face. Plain warm off-white seamless background. No text or labels.",
  "size": "2048x1152",
  "output_format": "png"
}
```

**2 · Wren's character sheet · `POST /v1/images/generations` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "Character sheet for a stop-motion animation puppet, photographed in a studio. Wren, a handmade felt sparrow puppet about 10 cm (4 inches) tall: … and a red knitted bobble hat with a folded brim and a red pom-pom on top. … Four views of the same puppet side by side on one sheet, … Plain warm off-white seamless background. No text or labels.",
  "size": "2048x1152",
  "output_format": "png"
}
```

**3 · Upload both sheets · `POST /v1/files`**

One multipart form per sheet, with `purpose` set to `user_data` and the PNG in `file`. Each call returns the file's id, such as `{"id": "file-abc123", …}`.

**4 · The whole story in one take · `POST /v1/videos` · request body**

```json
{
  "model": "muse-video-2.0",
  "prompt": "Stop-motion animation of handmade felt puppets on a miniature set, … No speech. No music. Only soft natural sounds: wind, crunching snow, a door bell, a kettle and tea pouring.\n\nPip from @Image1, a felt hedgehog puppet in a mustard knitted scarf, opens a tiny tea shop on a snowy street at dawn. … Pip spots Wren from @Image2, a felt sparrow puppet in a red bobble hat, on the frosty window ledge, brings it inside and pours it the first cup of the day.\n\nShot by shot:\n1. Wide shot of a snowy miniature street at dawn, … a painted wooden sign above the door that reads exactly \"PIP'S TEA\". …\n2. Close shot of the door: … \n5. Inside the warm, cozy tea shop, … \n\nAll lettering is already painted before the first shot and stays unchanged through every camera move: … The window glass and the walls are blank.\n\nPip is about 20 cm (8 inches) tall and Wren about 10 cm (4 inches) tall. …\n\nReferences:\n@Image1: character sheet of Pip, the felt hedgehog puppet.\n@Image2: character sheet of Wren, the felt sparrow puppet.",
  "reference_images": [
    {"file_id": "file-abc123"},
    {"file_id": "file-def456"}
  ],
  "duration": 30,
  "ratio": "16:9"
}
```

**5 · With `--repair-from 22`: upload the tail · `POST /v1/files`**

ffmpeg cuts seconds 2 to 22 of the take: 480 frames, a whole number of 8-frame groups, at 24 fps and 1280x720, with the sound starting on the first frame. It is uploaded the same way as the sheets and returns a file id, such as `file-ghi789`.

**6 · The new ending as a continuation · `POST /v1/videos` · request body**

```json
{
  "model": "muse-video-2.0",
  "prompt": "Hard cut to inside the warm, cozy tea shop, after Pip has carried Wren in through the door in the previous video. Wren from @Image2, … sits on the wooden counter next to a tiny teacup. Pip from @Image1, … lifts a small teapot and pours steaming tea into the cup, the first cup of the day. Wren looks up at Pip.\n\nStop-motion animation of handmade felt puppets on a miniature set, … No speech. No music. Only soft natural sounds: a kettle and tea pouring.\n\n… References:\n@Image1: character sheet of Pip, the felt hedgehog puppet.\n@Image2: character sheet of Wren, the felt sparrow puppet.",
  "previous_video": {"file_id": "file-ghi789"},
  "reference_images": [
    {"file_id": "file-abc123"},
    {"file_id": "file-def456"}
  ],
  "duration": 8,
  "ratio": "16:9"
}
```

**7 · Join the opening and the new ending · ffmpeg**

The first 22 s (528 frames) of the take, then the 8-second ending, encoded once. The ending's sound is lowered by 3.4 dB, with 10 ms fades on each side of the cut. Both clips carry the same color tags, so no color conversion is needed.

The bodies show each call's shape with shortened prompts (…) and placeholder file ids: `file-abc123` is Pip's sheet, `file-def456` is Wren's sheet and `file-ghi789` is the tail. Video calls take each image as an object such as `{"file_id": "…"}` or `{"image_url": "…"}`, and the clip to continue in `previous_video`.

<details>
<summary>Exact prompts</summary>

**Pip's character sheet · image generate**

```text
Character sheet for a stop-motion animation puppet, photographed in a studio. Pip, a handmade felt hedgehog puppet about 20 cm (8 inches) tall, standing upright on two short legs: a round body covered in layered brown felt spines, a soft cream felt face and belly, small black bead eyes, a dark brown felt nose on a short pointed snout, small rounded felt ears, tiny cream felt paws, and a mustard-yellow knitted scarf wrapped once around the neck with two fringed ends hanging down the front. Visible stitching and felt fibers, handcrafted texture. Four views of the same puppet side by side on one sheet, evenly spaced, at the same scale and in the same soft, even studio light: a full-body front view, a full-body side view in profile facing left, a full-body back view, and a close-up head shot of the face. Plain warm off-white seamless background. No text or labels.
```

**Wren's character sheet · image generate**

```text
Character sheet for a stop-motion animation puppet, photographed in a studio. Wren, a handmade felt sparrow puppet about 10 cm (4 inches) tall: a plump round body in warm brown felt with darker brown streaked wing feathers, a cream-white felt breast, a short pointed dark gray beak, small black bead eyes, thin dark wire legs with tiny felt-wrapped feet, a short fanned tail, and a red knitted bobble hat with a folded brim and a red pom-pom on top. Visible stitching and felt fibers, handcrafted texture. Four views of the same puppet side by side on one sheet, evenly spaced, at the same scale and in the same soft, even studio light: a full-body front view, a full-body side view in profile facing left, a full-body back view, and a close-up head shot of the face. Plain warm off-white seamless background. No text or labels.
```

**The story · video, 30 s**

```text
Stop-motion animation of handmade felt puppets on a miniature set, with the slightly stepped motion and the tactile felt and knit textures of real stop-motion. No speech. No music. Only soft natural sounds: wind, crunching snow, a door bell, a kettle and tea pouring.

Pip from @Image1, a felt hedgehog puppet in a mustard knitted scarf, opens a tiny tea shop on a snowy street at dawn. The sign above the door reads "PIP'S TEA", and Pip turns the door sign to "OPEN". Pip spots Wren from @Image2, a felt sparrow puppet in a red bobble hat, on the frosty window ledge, brings it inside and pours it the first cup of the day.

Shot by shot:
1. Wide shot of a snowy miniature street at dawn, pink and gold light, snow falling gently. The tiny tea shop has a green wooden door with a glass pane, a frosty front window with a snowy ledge, and a painted wooden sign above the door that reads exactly "PIP'S TEA". Pip opens the door from inside and steps onto the doorstep.
2. Close shot of the door: a small sign hanging on the door reads "CLOSED". Pip turns it around so that it reads "OPEN".
3. Pip looks along the shopfront and spots Wren, sitting on the frosty window ledge, fluffed up against the cold.
4. Pip gently scoops Wren up in both paws and carries it inside through the door.
5. Inside the warm, cozy tea shop, Wren sits on the wooden counter next to a tiny teacup. Pip lifts a small teapot and pours steaming tea into the cup, the first cup of the day. Wren looks up at Pip.

All lettering is already painted before the first shot and stays unchanged through every camera move: the sign above the door reads exactly "PIP'S TEA" on one line, and the door sign reads exactly "OPEN" after Pip turns it. The window glass and the walls are blank.

Pip is about 20 cm (8 inches) tall and Wren about 10 cm (4 inches) tall. Pip wears the mustard knitted scarf and Wren wears the red bobble hat in every shot.

References:
@Image1: character sheet of Pip, the felt hedgehog puppet.
@Image2: character sheet of Wren, the felt sparrow puppet.
```

**The new ending · video, 8 s, continuing the take from 22 s**

```text
Hard cut to inside the warm, cozy tea shop, after Pip has carried Wren in through the door in the previous video. Wren from @Image2, a felt sparrow puppet in a red bobble hat, sits on the wooden counter next to a tiny teacup. Pip from @Image1, a felt hedgehog puppet in a mustard knitted scarf, lifts a small teapot and pours steaming tea into the cup, the first cup of the day. Wren looks up at Pip.

Stop-motion animation of handmade felt puppets on a miniature set, with the slightly stepped motion and the tactile felt and knit textures of real stop-motion. No speech. No music. Only soft natural sounds: a kettle and tea pouring.

Pip is about 20 cm (8 inches) tall and Wren about 10 cm (4 inches) tall. Pip wears the mustard knitted scarf and Wren wears the red bobble hat in every shot.

References:
@Image1: character sheet of Pip, the felt hedgehog puppet.
@Image2: character sheet of Wren, the felt sparrow puppet.
```

</details>

<details>
<summary>The two ffmpeg commands for --repair-from 22</summary>

```bash
# 5. The tail: frames 48 to 527 (seconds 2 to 22) of the take
ffmpeg -i out/pips_tea.mp4 -filter_complex "[0:v]trim=start_frame=48:end_frame=528,setpts=PTS-STARTPTS[v];[0:a]atrim=start=2:end=22,asetpts=PTS-STARTPTS[a]" \
  -map "[v]" -map "[a]" -c:v libx264 -preset slow -crf 12 -pix_fmt yuv420p -r 24 \
  -colorspace smpte170m -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 256k -ac 2 -ar 48000 -movflags +faststart out/pips_tea_tail.mp4

# 7. The join: 22 s of the take, then the 8 s ending with its sound lowered by 3.4 dB
ffmpeg -i out/pips_tea.mp4 -i out/pips_tea_ending.mp4 -filter_complex "[0:v]trim=start_frame=0:end_frame=528,setpts=PTS-STARTPTS[v0];[1:v]setpts=PTS-STARTPTS[v1];[0:a]atrim=start=0:end=22,asetpts=PTS-STARTPTS,afade=t=out:st=21.99:d=0.01[a0];[1:a]atrim=start=0:end=8,asetpts=PTS-STARTPTS,volume=-3.4dB,afade=t=in:st=0:d=0.01[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" \
  -map "[v]" -map "[a]" -c:v libx264 -preset slow -crf 14 -pix_fmt yuv420p -r 24 \
  -colorspace smpte170m -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 256k -ac 2 -ar 48000 -movflags +faststart out/pips_tea_repaired.mp4
```

</details>

## Review the result

Watch and listen to the take before you repair it. In the reference run:

- **Characters:** Pip keeps the mustard scarf and Wren the red bobble hat in every shot, and both match their sheets.
- **Lettering:** the sign reads "PIP'S TEA", and the door sign turns from "CLOSED" to "OPEN".
- **Story:** all five beats play in the order of the brief, with scene cuts at 6.5, 11.4 and 22.0 s.
- **Sound:** wind, a door bell, chirps, footsteps and the tea pouring, with no speech or music.

After `--repair-from`, `run.py` prints the joined film's length, frame size, frame rate and whether it has sound. To find the scene cuts, use ffmpeg scene detection (threshold 0.3):

```bash
ffmpeg -i out/pips_tea_repaired.mp4 -vf "select='gt(scene,0.3)',showinfo" -f null - 2>&1 | grep -o 'pts_time:[0-9.]*'
```

## Next steps

- [Animate an explainer, stage by stage](../02_stage_by_stage_explainer/) draws each stage first and animates them in one take.
- [Make a fast product ad from a single image](../03_single_image_product_ad/) turns one product photo into a product sheet, an opening frame and an end card.
- [Edit precisely, one change at a time](../04_precise_multi_turn_edit/) changes one thing per turn and proves it with a diff map.
