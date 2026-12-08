# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

# Run by the main agent as an inline script (python3 - << 'PY' ... PY) to choose the albums.
# It puts 24 random photos on two labelled contact sheets; the main agent then viewed the sheets itself,
# along with 8 photos it opened directly.
from PIL import Image, ImageDraw
import random
random.seed(7)
idx = sorted(random.sample(range(1,10001), 24))
print(idx)
# 2 contact sheets of 12 (4 cols x 3 rows), thumb 256 wide with label
for s in range(2):
    chunk=idx[s*12:(s+1)*12]
    sheet=Image.new("RGB",(4*260,3*220),"white")
    d=ImageDraw.Draw(sheet)
    for i,n in enumerate(chunk):
        p=f"Photos/Inbox/IMG_{n:05d}.jpg"
        im=Image.open(p); im.thumbnail((256,190))
        x=(i%4)*260; y=(i//4)*220
        sheet.paste(im,(x+2,y+22)); d.text((x+6,y+4),f"IMG_{n:05d}",fill="black")
    sheet.save(f"/tmp/sample_{s}.jpg",quality=85)
    print(f"/tmp/sample_{s}.jpg", chunk)
