# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Make the hero image of the Muse Code recipe with a direct Muse Image 2 call.

Muse Code's image tool sends its requests to the image endpoints; this script sends the hero
picture straight to /v1/images/edits, for an agent or app of your own.

    MODEL_API_KEY="LLM|..." ./run.sh
"""

from pathlib import Path

from media_api import IMAGE_MODEL, image, ref

HERE = Path(__file__).parent
INPUTS = HERE / "assets" / "inputs"
OUT = HERE / "out"

HERO = (
    "Wide website hero banner for Pip's Tea: the felt hedgehog from "
    "@Image1 pours tea in the snowy shop from @Image2, with the "
    "left third calm and dark enough for white text."
)


def main():
    OUT.mkdir(exist_ok=True)
    image(
        {
            "model": IMAGE_MODEL,
            "prompt": HERO,
            "images": [
                ref(INPUTS / "pip_sheet.webp"),
                ref(INPUTS / "snow_set.webp"),
            ],
            "size": "1536x1024",
        },
        OUT / "hero.webp",
    )


if __name__ == "__main__":
    main()
