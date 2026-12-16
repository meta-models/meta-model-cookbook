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
