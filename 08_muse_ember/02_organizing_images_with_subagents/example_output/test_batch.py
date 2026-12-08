# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

# Written by the main agent to /tmp/test_api.py and run once before it wrote pipeline.py:
# one 8-photo request at 512 px with minimal reasoning, to check the request and the JSON reply.
import os, base64, io, json, time
import requests
from PIL import Image
BASE=os.environ["MODEL_API_BASE"].rstrip("/")
KEY=os.environ["MODEL_API_KEY"]; MODEL=os.environ["EMBER_MODEL"]
files=[f"IMG_{n:05d}.jpg" for n in [1,500,2000,4000,6000,8000,9500,10000]]
def b64(p):
    im=Image.open(p); im.thumbnail((512,512))
    if im.mode!="RGB": im=im.convert("RGB")
    buf=io.BytesIO(); im.save(buf,"JPEG",quality=85)
    return "data:image/jpeg;base64,"+base64.b64encode(buf.getvalue()).decode(), im.size
content=[{"type":"text","text":"For each of the 8 photos in order, return ONLY a JSON array of 8 objects {\"file\":<filename>,\"caption\":<one sentence>,\"album\":<one of: Food & Drink|Animals & Wildlife|Nature & Landscapes|Architecture & Buildings|Home & Interiors|Vehicles & Transport|Technology & Objects|People & Culture|Sports & Activities|Miscellaneous>,\"slug\":<short-kebab-name>}."}]
for f in files:
    u,s=b64(f"Photos/Inbox/{f}"); print(f,s,len(u))
    content.append({"type":"text","text":f})
    content.append({"type":"image_url","image_url":{"url":u}})
t=time.time()
r=requests.post(BASE+"/chat/completions",headers={"Authorization":f"Bearer {KEY}","Content-Type":"application/json"},
 json={"model":MODEL,"reasoning_effort":"minimal","messages":[{"role":"user","content":content}],"temperature":0},timeout=300)
print("status",r.status_code,"elapsed",round(time.time()-t,1))
print(r.text[:4000])
