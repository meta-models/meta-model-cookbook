# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Show what changed: subtract consecutive turns and color the difference (runs locally).

A pixel's change is its largest difference over red, green and blue, from 0 to 255. A pixel
counts as changed when that is more than 24. The map paints every difference in blue on
white, stronger where the change is larger.

python diff_map.py   # compares out/turn_0.png, out/turn_1.png and out/turn_2.png
"""

from pathlib import Path

from PIL import Image, ImageChops, ImageOps

OUT = Path(__file__).parent / "out"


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


if __name__ == "__main__":
    a = diff_map(OUT / "turn_0.png", OUT / "turn_1.png", OUT / "diff_01.png")
    b = diff_map(OUT / "turn_1.png", OUT / "turn_2.png", OUT / "diff_12.png")
    print(f"turn 0 to 1: {a:.1%} of pixels changed")
    print(f"turn 1 to 2: {b:.1%} of pixels changed")
