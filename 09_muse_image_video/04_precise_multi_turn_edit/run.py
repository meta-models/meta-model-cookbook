# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Edit precisely, one change at a time: one change per turn, then show it with a diff map.

Generates a poster, changes only the headline, then only the glaze, feeding each output back
in as the image to edit. Writes the three turns and two diff maps to out/.

    MODEL_API_KEY="LLM|..." ./run.sh
"""

from pathlib import Path

from diff_map import diff_map
from media_api import IMAGE_MODEL, image, ref

OUT = Path(__file__).parent / "out"
SIZE = "1024x1536"  # 2:3 portrait; every turn keeps the same pixel grid
FORMAT = "png"  # lossless, so the diff maps show real changes, not compression noise

TURN_0 = (
    "A clean editorial product poster for a fictional ceramics brand. "
    "In the center, a faceted ceramic mug in a deep teal speckled glaze with "
    "a natural cork band around its base, standing on a pale sand-colored "
    "backdrop in soft window light, with a gentle soft shadow. Minimal, "
    "modern layout with generous negative space and a refined magazine feel. "
    'At the top, the headline "Warm Up Season" in large elegant serif type. '
    "Directly under the headline, a smaller line of text: "
    '"Kiln & Tide · Handmade stoneware". '
    'At the bottom right, in small type: "Shop the winter collection". '
    "No other text, no logos."
)

TURN_1 = (
    'Change only the headline at the top from "Warm Up Season" to '
    '"Winter Blend", in the same typeface, size, color and position. '
    "Keep everything else exactly as it is: the mug, its teal speckled "
    "glaze, the cork band, the backdrop, the light and shadows, the line "
    '"Kiln & Tide · Handmade stoneware" and the small '
    '"Shop the winter collection" at the bottom right.'
)

TURN_2 = (
    "Change only the mug's glaze color from deep teal to a warm terracotta, "
    "keeping its speckles, facets and sheen. Keep everything else exactly as "
    "it is: the mug's shape, the natural cork band, the backdrop, the light "
    "and shadows, and all of the text: "
    '"Winter Blend", "Kiln & Tide · Handmade stoneware" and '
    '"Shop the winter collection".'
)


def main():
    OUT.mkdir(exist_ok=True)

    # Turn 0: generate the poster.
    turn0 = image(
        {
            "model": IMAGE_MODEL,
            "prompt": TURN_0,
            "size": SIZE,
            "output_format": FORMAT,
        },
        OUT / "turn_0.png",
    )

    # Turn 1: change only the headline. The API keeps no history, so the
    # previous turn goes in images, as a base64 data URL.
    turn1 = image(
        {
            "model": IMAGE_MODEL,
            "prompt": TURN_1,
            "images": [ref(turn0)],
            "size": SIZE,
            "output_format": FORMAT,
        },
        OUT / "turn_1.png",
    )

    # Turn 2: change only the glaze, editing turn 1.
    turn2 = image(
        {
            "model": IMAGE_MODEL,
            "prompt": TURN_2,
            "images": [ref(turn1)],
            "size": SIZE,
            "output_format": FORMAT,
        },
        OUT / "turn_2.png",
    )

    # Show what changed between turns.
    a = diff_map(turn0, turn1, OUT / "diff_01.png")
    b = diff_map(turn1, turn2, OUT / "diff_12.png")
    print(f"turn 0 to 1: {a:.1%} of pixels changed")
    print(f"turn 1 to 2: {b:.1%} of pixels changed")


if __name__ == "__main__":
    main()
