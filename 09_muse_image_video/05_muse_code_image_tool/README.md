# Build with Muse Code's image and video tools

|  |  |
|---|---|
| **Section** | [Muse Image 2 and Muse Video 2](../) |
| **Time to complete** | ~20 min |
| **Models** | `muse-image-2.0`, `muse-video-2.0` |
| **Harness** | Muse Code |
| **Language** | HTML and CSS (written by Muse Code); Python for the direct call |
| **Prerequisites** | [Muse Code](../../04_muse_code/) 1.5.0 or later, with its image and video tools; Python 3.10+ with `pillow` (to copy the input sheets as PNG). For [`direct_call.py`](direct_call.py): `requests` and a `MODEL_API_KEY` (create one in the [Model API dashboard](https://dev.meta.ai/)). |

> [!NOTE]
> Generation is non-deterministic, so your results will differ.

In Muse Code, image and video generation are built-in tools. The coding model calls them with a prompt and, when you point it at files in your project, with those files as references. Images land in `generated_images/` and videos in `generated_videos/`, and both come back to the model, so it can check them before it uses them. Here one prompt, written as a design brief, asks Muse Code to build a one-page site for Pip's Tea with a looping hero video, reusing the Pip's Tea character sheets, set and storyboard frame in [`assets/inputs/`](assets/inputs/) so Pip and Wren stay on-model. Before it writes the video prompt, Muse Code reads the [video generation skill](https://dev.meta.ai/docs/skills/muse-video-2-guide.md), the model team's prompting guide.

**Flow:** One prompt → Muse Code reads the skill and plans the page → Image tool × 4 → Video tool × 1 → Checks each image and the video → index.html + styles.css

## Run it

Copy the character sheets, the set and the storyboard frame into a new project as PNG, start Muse Code, and paste the prompt:

```bash
mkdir -p pips-tea/assets
python3 -c "from PIL import Image; [Image.open(f'assets/inputs/{n}.webp').save(f'pips-tea/assets/{n}.png') for n in ('pip_sheet', 'wren_sheet', 'snow_set', 'storyboard')]"
cd pips-tea
muse   # then paste the prompt below
```

**Prompt (paste into Muse Code)**

```text
Build a polished one-page website for Pip's Tea, a tiny tea shop run by the felt hedgehog in assets/pip_sheet.png.

Art direction: cozy, wintry and handmade. Take the palette from the pictures (cream, deep teal, mustard, berry red), pair an elegant serif for headings with a clean sans for text, and use generous space, rounded cards and soft shadows.

Sections:
- A full-bleed hero with a nav, the headline "Tea for snowy mornings.", one line of copy and two buttons, over a looping hero video with a dark gradient so the white text reads
- The chalkboard menu next to a typeset price list
- "Meet the regulars": cards for Pip and Wren, each with a one-line quote
- A story band that uses assets/storyboard.png and links to the short film
- A footer with opening hours

Use your image tool for every new picture, and pass the matching files in assets/ as image_paths so the characters stay on-model:
- a wide hero still of Pip pouring tea in the snowy shop from assets/snow_set.png, with the left third calm and dark enough for white text; it is also the hero video's poster
- a chalkboard menu that reads exactly: PIP'S TEA, Snowmelt Green $3, Ember Chai $4, Honey Oolong $4
- a card of Pip from assets/pip_sheet.png and a card of Wren from assets/wren_sheet.png

Use your video tool for the hero video: a calm 10-second shot of Pip pouring tea for Wren at the counter of the snowy shop that loops well, with assets/pip_sheet.png, assets/wren_sheet.png and assets/snow_set.png as references. Before you write the video prompt, read https://dev.meta.ai/docs/skills/muse-video-2-guide.md, the video generation skill, and follow it.

Look at each image and the video before you use them, and regenerate any where a character is off-model or the text is wrong. Make the page responsive down to 390 px wide and add a gentle CSS snowfall over the hero. Write index.html and styles.css with no frameworks, and keep the images in generated_images/ and the video in generated_videos/. Check the layout at desktop and phone widths before you finish, then tell me how to open the page.
```

*In the reference run, the skill was a local copy of the same file.*

## What Muse Code made

| Tool | Asks for | References |
|---|---|---|
| `image_generation` | Wide hero still of Pip pouring tea, with the left third dark for the headline | snow_set.png, pip_sheet.png |
| `image_generation` | Chalkboard menu with four exact text lines | snow_set.png |
| `image_generation` | Pip with a teacup, for the regulars card | pip_sheet.png |
| `image_generation` | Wren beside a teacup, for the regulars card | wren_sheet.png |
| `video_generation` | 10-second hero loop of Pip pouring tea for Wren | pip_sheet.png, wren_sheet.png, snow_set.png, and the hero still as the composition keyframe |

| Hero still, from the set and the Pip sheet | Menu, from the set | Pip, from the Pip sheet | Wren, from the Wren sheet |
|---|---|---|---|
| ![Website hero: Pip pours tea in the snowy tea shop, with the left third dark](assets/hero.webp) | ![A chalkboard menu: PIP'S TEA, Snowmelt Green $3, Ember Chai $4, Honey Oolong $4](assets/menu.webp) | ![Pip holding a teacup at the counter](assets/pip_card.webp) | ![Wren in its red bobble hat beside a teacup](assets/wren_card.webp) |

*The copies here are downscaled to 1400x933.*

[![The hero video: Pip pours tea from a copper kettle while Wren watches from the counter. Select to play the clip.](assets/hero_loop.webp)](assets/hero_loop.mp4)

*Muse Video 2, 10 s, one take that loops: 1280x720 at 24 fps, with sound. Select the frame to play [`assets/hero_loop.mp4`](assets/hero_loop.mp4) (a 960x540 copy).*

## The video prompt Muse Code wrote

After reading the skill, Muse Code wrote this prompt for its video tool:

```text
One continuous shot, no cuts, static locked-off camera. Inside the cozy miniature snowy tea shop: Pip from @Image1, a hand-stitched felt hedgehog with brown wool-loop spines, cream face and a mustard-yellow knit scarf, stands behind the wooden counter on the right of frame and gently pours steaming tea from a small copper kettle into a white teacup, a thin steady stream, steam curling upward. Wren from @Image2, a small grey felt sparrow in a red knit beanie with a cream pom-pom, sits on the counter watching the pour, head tilting softly. Snow drifts past the lace-curtained window behind them, warm lamplight glows, hanging lavender sways almost imperceptibly. Calm, slow, seamless motion that loops cleanly from end back to start: the pour, steam and snowfall hold steady throughout. Use @Image4 for the target composition and framing; the left third stays calm, dark and empty. No speech, no music, gentle teashop ambience only. References: Pip is the hedgehog from @Image1; Wren is the sparrow from @Image2; the snowy shop set is @Image3; the composition keyframe is @Image4.
```

It follows the skill's guidance:

- **Names each reference and says what it is for:** "Pip from @Image1", "Wren from @Image2", and a short References list at the end.
- **Pairs the keyframe with the character sheets:** the hero still sets the composition, and the sheets carry each character's look.
- **Asks for one continuous shot** at about 10 seconds, the length the skill recommends for one action.
- **States the sound:** no speech and no music.

## The page

![Pip's Tea hero at desktop and phone widths: the headline Tea for snowy mornings over the looping video](assets/page.webp)

*Screenshots Muse Code took of its own page while it checked the layout, at 1440 px and 390 px wide.*

## Review the result

In the reference run:

- **Menu text:** all four lines render as asked: “PIP’S TEA”, “Snowmelt Green $3”, “Ember Chai $4”, “Honey Oolong $4”.
- **Characters:** Pip keeps the caramel felt, wool-loop spines and mustard scarf, and Wren keeps the red bobble hat, in every image and through the whole video, matching the sheets.
- **Video:** 10 s at 1280x720 and 24 fps, with sound; the camera stays still, and the first and last frames match closely, so the clip loops.
- **Size:** every image is 1536×1024.

## Under the hood

For developers building their own agent: Muse Code's image tool sends one request per image, to `POST /v1/images/generations`, or to `POST /v1/images/edits` with the files in `image_paths` as `images`. Its video tool sends the files in `reference_image_paths` as `reference_images`, then polls the job and saves the MP4.

**What Muse Code's video tool sends · `POST /v1/videos` · request body**

```json
{
  "model": "muse-video-2.0",
  "prompt": "One continuous shot, no cuts, static locked-off camera. Inside the cozy miniature snowy tea shop: Pip from @Image1 … References: Pip is the hedgehog from @Image1; Wren is the sparrow from @Image2; the snowy shop set is @Image3; the composition keyframe is @Image4.",
  "reference_images": [
    {"image_url": "data:image/png;base64,<assets/pip_sheet.png>"},
    {"image_url": "data:image/png;base64,<assets/wren_sheet.png>"},
    {"image_url": "data:image/png;base64,<assets/snow_set.png>"},
    {"image_url": "data:image/jpeg;base64,<generated_images/hero.jpg>"}
  ],
  "duration": 10,
  "ratio": "16:9"
}
```

To make a hero image without Muse Code, send the same kind of request to the image endpoint yourself:

**A hero image as a direct call · `POST /v1/images/edits` · request body**

```json
{
  "model": "muse-image-2.0",
  "prompt": "Wide website hero banner for Pip's Tea: the felt hedgehog from @Image1 pours tea in the snowy shop from @Image2, with the left third calm and dark enough for white text.",
  "images": [
    {"image_url": "https://example.com/pip_sheet.webp"},
    {"image_url": "https://example.com/snow_set.webp"}
  ],
  "size": "1536x1024"
}
```

[`direct_call.py`](direct_call.py) sends this body with the sheets in [`assets/inputs/`](assets/inputs/) as base64 data URLs, using the client in [`media_api.py`](media_api.py):

```bash
pip install -r requirements.txt
export MODEL_API_KEY="LLM|..."
./run.sh          # writes out/hero.webp
```

## Settings

`run.sh` reads these from the environment:

| Variable | Default | What it sets |
|---|---|---|
| `MODEL_API_KEY` | required | Your Model API key; create one in the [Model API dashboard](https://dev.meta.ai/) |
| `MUSE_IMAGE_MODEL` | `muse-image-2.0` | The image model |
| `MODEL_API_BASE_URL` | `https://api.meta.ai/v1` | Where the requests go |

One Muse Code run makes 4 images and 10 s of video. `run.sh` makes 1 image.

## Next steps

- [Tell a 30-second story with consistent characters](../01_multi_shot_story/) makes Pip and Wren's character sheets and a 30-second story from them.
- [Make a fast product ad from a single image](../03_single_image_product_ad/) turns one image into a finished 20-second clip.
- The [image generation](https://dev.meta.ai/docs/skills/image-generation.md) and [video generation](https://dev.meta.ai/docs/skills/muse-video-2-guide.md) skills hold the model team's prompting guidance, for any agent you build with. To have Muse Code follow the image skill too, add it next to the video skill in the prompt.
