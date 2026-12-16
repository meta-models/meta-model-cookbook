# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Make a fast 20-second product ad from a single image.

Muse Image 2 turns your product photo into a product sheet (the can from three angles), an
end card and an opening frame. Muse Video 2 then makes the whole ad in one continuous
20-second take, with the photo, the sheet and both keyframes as references. Each local image
is uploaded once and sent by file id. Writes everything to out/.

    MODEL_API_KEY="LLM|..." ./run.sh [--product my_product.png]
"""

import argparse
from pathlib import Path

from media_api import IMAGE_MODEL, VIDEO_MODEL, image, upload, video

HERE = Path(__file__).parent
OUT = HERE / "out"

PRODUCT_SHEET = (
    "A product reference sheet of the can from @Image1, shown three times side by "
    "side at the same scale on a plain white studio background with soft, even "
    "light: on the left, the front view exactly as in @Image1; in the middle, the "
    "same can rotated about 30 degrees to the left; on the right, the same can "
    "rotated about 30 degrees to the right. In the rotated views the label wraps "
    "around the round body of the can, so the letters nearest the edge are "
    "narrower, foreshortened by the curve, and the whole word stays readable. Keep "
    "the can exactly as in @Image1 in every view: a tall slim 16 oz aluminum can "
    "with a pale butter-yellow matte body covered in small water droplets, a silver "
    "lid with a pull tab and a silver base, a white wave logo, the word "
    '"BRIGHTWATER" in white bold condensed capitals below the wave, and "YUZU '
    'SPARKLING" in green capitals between two short green lines below that. The '
    'lettering reads exactly "BRIGHTWATER" and "YUZU SPARKLING" in every view. The '
    "background is plain and blank."
)

END_CARD = (
    "A photorealistic advertising end card at the height of the can. The can from "
    "@Image1, shown from three angles in @Image2, stands upright on the wet stone "
    "edge of a turquoise swimming pool in bright sunshine, the last droplets of a "
    "big splash falling around it and the turquoise water glittering behind it. The "
    "can stands in the right third of the frame. On the left, over the softly "
    "out-of-focus turquoise water, large title text in white bold condensed "
    'capitals reads exactly "BRIGHTWATER", and directly below it, in smaller white '
    'type, the line "Bright by nature." The water, stone and sky carry no other '
    "writing. Keep the can exactly as in @Image1: a tall slim pale butter-yellow "
    "matte aluminum can beaded with water droplets, a silver lid with a pull tab "
    'and a silver base, a white wave logo, "BRIGHTWATER" in white bold condensed '
    'capitals and "YUZU SPARKLING" in green capitals between two short green lines '
    "below it. The can faces the camera and its lettering reads exactly "
    '"BRIGHTWATER" and "YUZU SPARKLING".'
)

OPENING_FRAME_DRAFT = (
    "A photorealistic advertising photo, close up, the camera slightly above the "
    "can and looking down a little, so the silver lid and pull tab show as in "
    "@Image1. The can from @Image1, shown from three angles in @Image2, stands "
    "upright, nestled among ripe yellow yuzu fruit and glossy green leaves on a "
    "sunlit branch of a yuzu tree. Bright, clear late-morning sunlight filters "
    "through the leaves; behind it a yuzu orchard stretches away, softly out of "
    "focus. Keep the can exactly as in @Image1, with the same slim proportions and "
    "the same soft, pale butter-yellow color: a tall slim matte aluminum can beaded "
    "with water droplets, with a tapered neck under a silver lid, the pull tab "
    'visible on top, and a silver base, a white wave logo, "BRIGHTWATER" in white '
    'bold condensed capitals and "YUZU SPARKLING" in green capitals between two '
    "short green lines below it. The can faces the camera and its lettering reads "
    'exactly "BRIGHTWATER" and "YUZU SPARKLING".'
)

OPENING_FRAME = (
    "Change the color of the can's body in @Image1 to the soft, pale butter-yellow "
    "of the can in @Image2, a muted, creamy yellow. Keep the rest of @Image1 as it "
    'is, including the lettering "BRIGHTWATER" and "YUZU SPARKLING" on the can.'
)

AD = (
    "A 20-second ad for BRIGHTWATER sparkling water, in one continuous, fast-moving "
    "shot, no cuts, no speech. Start on the can from @Image1 among yuzu fruit on a "
    "sunlit branch, exactly as in the first frame @Image3. The camera pulls away "
    "and flies low and fast through the sunlit yuzu orchard, racing between the "
    "trees, and out over a turquoise pool, skimming just above the glittering water "
    "toward a second can of the same drink standing still on the stone edge of the "
    "pool, visible ahead as the camera approaches. The camera lands on that can, "
    "rushing in close to it, as a big splash of pool water erupts high behind and "
    "around it, sparkling droplets flying through the sunlight. Then the camera "
    "settles, and in the last three seconds it finishes on the end card from "
    "@Image4: the can standing at the pool's edge on the right, and on the left, "
    "over the turquoise water, large white bold condensed capitals reading exactly "
    '"BRIGHTWATER" with the line "Bright by nature." in smaller white type directly '
    "below it. The end card lettering stays still and unchanged until the end. The "
    "trees, water and sky carry no other writing.\n\n"
    "Keep the can exactly as in @Image1 and @Image2 throughout: a tall slim pale "
    "butter-yellow matte can beaded with water droplets, a silver lid with a pull "
    'tab, a silver base, a white wave logo, "BRIGHTWATER" in white bold condensed '
    'capitals and "YUZU SPARKLING" in green capitals between two short green lines '
    'below it. The lettering on the can reads exactly "BRIGHTWATER" and "YUZU '
    'SPARKLING" and stays unchanged through the camera moves and the splash.\n\n'
    "Sound: upbeat instrumental music, rushing air, and the big splash. No "
    "speech.\n\n"
    "References: @Image1 is the product photo of the can; @Image2 shows the same "
    "can from three angles; @Image3 is the first frame; @Image4 is the final end "
    "card frame."
)


def main():
    parser = argparse.ArgumentParser(description="Product ad from one image")
    parser.add_argument(
        "--product",
        type=Path,
        default=HERE / "assets" / "inputs" / "product.webp",
        help="your product photo; default: the Brightwater can in assets/inputs/",
    )
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)

    # 1. Upload the product photo once; every request below refers to it by file id.
    product = upload(args.product)

    # 2. The product sheet: the can from three angles, made from the photo.
    sheet_png = image(
        {
            "model": IMAGE_MODEL,
            "prompt": PRODUCT_SHEET,
            "images": [{"file_id": product}],
            "size": "2048x1152",
            "output_format": "png",
        },
        OUT / "product_sheet.png",
    )
    sheet = upload(sheet_png)

    # 3. The end card keyframe, made from the photo and the sheet.
    end_card_png = image(
        {
            "model": IMAGE_MODEL,
            "prompt": END_CARD,
            "images": [{"file_id": product}, {"file_id": sheet}],
            "size": "1280x720",
            "output_format": "png",
        },
        OUT / "end_card.png",
    )

    # 4. The opening frame keyframe, made from the photo and the sheet...
    draft_png = image(
        {
            "model": IMAGE_MODEL,
            "prompt": OPENING_FRAME_DRAFT,
            "images": [{"file_id": product}, {"file_id": sheet}],
            "size": "1280x720",
            "output_format": "png",
        },
        OUT / "opening_frame_draft.png",
    )
    draft = upload(draft_png)

    # 5. ...then one edit takes the can's color from the photo and keeps the rest.
    opening_png = image(
        {
            "model": IMAGE_MODEL,
            "prompt": OPENING_FRAME,
            "images": [{"file_id": draft}, {"file_id": product}],
            "size": "1280x720",
            "output_format": "png",
        },
        OUT / "opening_frame.png",
    )

    # 6. The whole ad in one continuous 20-second take: the photo and the sheet keep the can
    #    on-model, and the two keyframes set the first frame and the end card.
    end_card = upload(end_card_png)
    opening = upload(opening_png)
    video(
        {
            "model": VIDEO_MODEL,
            "prompt": AD,
            "reference_images": [
                {"file_id": product},
                {"file_id": sheet},
                {"file_id": opening},
                {"file_id": end_card},
            ],
            "duration": 20,
            "ratio": "16:9",
        },
        OUT / "brightwater_ad.mp4",
    )


if __name__ == "__main__":
    main()
