# Muse Image 2 and Muse Video 2

Recipes where Muse Image 2 builds the look and Muse Video 2 moves it: make stills, edit them until the look is right, then hand them to the video endpoint as references and keyframes, and continue a clip from where it ends.

> [!NOTE]
> Generation is non-deterministic, so your results will differ.

## Using an agent

If an agent writes your prompts, point it at the [image generation](https://dev.meta.ai/docs/skills/image-generation.md) and [video generation](https://dev.meta.ai/docs/skills/muse-video-2-guide.md) skills, the model team's prompting guides, along with the [Muse Image](https://dev.meta.ai/docs/muse-image) and [Muse Video](https://dev.meta.ai/docs/muse-video) pages. The image skill covers references, photorealistic stills, precise edits and output size; the video skill covers every way to make a video, from text, reference images, audio, editing and extension to multi-clip stories, and what to do when a result is off. Each recipe below has a brief to give your agent with the skills, next to the code that makes the same result through the API.

## Recipes

| # | Recipe | What it does |
|---|--------|--------------|
| [01](01_multi_shot_story/) | Tell a 30-second story with consistent characters | Make a character sheet for each character with Muse Image 2, shoot the 30-second story in one Muse Video 2 take from the two sheets, and regenerate the ending as a continuation when it needs it. |
| [02](02_stage_by_stage_explainer/) | Animate an explainer, stage by stage | Draw each stage of a moka pot vs. siphon explainer with Muse Image 2, animate them in one 20-second Muse Video 2 take, and regenerate the last seconds as a continuation when they need it. |
| [03](03_single_image_product_ad/) | Make a fast product ad from a single image | Turn one product photo into a product sheet, an opening frame and an end card with Muse Image 2, then make the whole 20-second ad in one continuous Muse Video 2 shot. |
| [04](04_precise_multi_turn_edit/) | Edit precisely, one change at a time | Change one thing per turn, feeding each output back in as a reference, and prove what changed with a diff map. |
| [05](05_muse_code_image_tool/) | Build with Muse Code's image and video tools | Give Muse Code one design brief and the video generation skill: it builds a one-page site with four images and a looping hero video, using project files as references and checking each result before it uses it. |

## Run a recipe

Each folder is self-contained: `run.sh` makes everything in `out/`.

```bash
cd 01_multi_shot_story
pip install -r requirements.txt
export MODEL_API_KEY="LLM|..."
./run.sh
```

| Variable | Default | What it sets |
|---|---|---|
| `MODEL_API_KEY` | required | Your Model API key; create one in the [Model API dashboard](https://dev.meta.ai/) |
| `MUSE_IMAGE_MODEL` | `muse-image-2.0` | The image model |
| `MUSE_VIDEO_MODEL` | `muse-video-2.0` | The video model (recipes 01 to 03) |
| `MODEL_API_BASE_URL` | `https://api.meta.ai/v1` | Where the requests go |
| `FFMPEG` | `ffmpeg` | The ffmpeg binary recipes 01 and 02 use for `--repair-from` |

## How these recipes call the API

Images and video, one flow. Each recipe folder carries the same small client, `media_api.py`, that sends the request bodies shown in its README.

| Endpoint | What it is for |
|---|---|
| `POST /v1/images/generations` | Generate an image from a prompt. One request returns the finished image as base64 (WebP by default). |
| `POST /v1/images/edits` | Edit or combine images: pass 1 to 10 in `images` and name them `@Image1`, `@Image2` in the prompt. Returns the image the same way. |
| `POST /v1/files` | Upload a local image or clip. The returned id goes in `{"file_id": "…"}` inputs and in `previous_video`. |
| `POST /v1/videos` | Create a video job from a prompt and up to 20 `reference_images`: character and product sheets, or keyframes. 4 to 30 s at 720p. To continue a clip, pass it in `previous_video`. Poll `GET /v1/videos/{id}` until it is `completed`, then download `GET /v1/videos/{id}/content`. |

| Parameter | Endpoint | How the recipes use it |
|---|---|---|
| `model` | all | `muse-image-2.0`, `muse-video-2.0` |
| `prompt` | all | In edits and video calls, name each input `@Image1`, `@Image2` and so on, counting from 1 in the order sent. Tags are case-sensitive, and a tag beyond the number of inputs returns a 400 error. |
| `images` | image edits | 1 to 10: the image to edit or the images to combine, each an object such as `{"image_url": "…"}` (a URL or data URL) or `{"file_id": "…"}`. |
| `reference_images` | video | Up to 20: the sheets and keyframes a video must match, each an object such as `{"image_url": "…"}` (a URL or data URL) or `{"file_id": "…"}`. |
| `previous_video` | video | A clip to continue, such as `{"file_id": "…"}`. The result holds only the new footage, so join it on yourself. Recipes 01 and 02 use it to regenerate an ending. |
| `size` | images | `"WxH"` or `"auto"`. The recipes use `2048x1152` for character and product sheets, `1280x720` (16:9, like the clips) for frames and stages, `1024x1536` for the poster and `1536x1024` for the site images. |
| `output_format` | images | The recipes ask for `png`; the default is WebP. |
| `duration`, `ratio` | video | The recipes use 30- and 20-second takes and 8- and 5-second continuations (whole seconds from 4 to 30; default 10), all `16:9`. Output is 720p, the default and only `resolution`. |

Send a request body with cURL:

```bash
export MODEL_API_KEY="LLM|..."

# Images: generate. To edit or combine, send a body with `images` to /v1/images/edits instead.
# The image comes back as base64 in data[0].b64_json.
curl https://api.meta.ai/v1/images/generations \
  -H "Authorization: Bearer $MODEL_API_KEY" \
  -H "Content-Type: application/json" \
  -d @body.json | jq -r '.data[0].b64_json' | base64 --decode > image.webp

# Video: create a job, poll until "status": "completed", then download the MP4.
curl https://api.meta.ai/v1/videos \
  -H "Authorization: Bearer $MODEL_API_KEY" \
  -H "Content-Type: application/json" \
  -d @body.json
# → {"id": "video_abc123", "status": "queued", ...}
curl https://api.meta.ai/v1/videos/video_abc123 -H "Authorization: Bearer $MODEL_API_KEY"
curl -L https://api.meta.ai/v1/videos/video_abc123/content \
  -H "Authorization: Bearer $MODEL_API_KEY" -o clip.mp4
```
