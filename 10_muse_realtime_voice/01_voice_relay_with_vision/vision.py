# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Camera vision with Muse Ember, through the OpenAI SDK.

describe() feeds the camera-notes loop: it describes a frame, or replies NO_CHANGE when nothing that
matters has changed since the last description, so the conversation doesn't fill with near-identical
notes. answer() serves the look_at_camera tool: one fresh frame, one question.
"""

from __future__ import annotations

import os
import time

from openai import APIError, AsyncOpenAI

VISION_MODEL = "muse-ember-1.1"
NO_CHANGE = "NO_CHANGE"

DESCRIBE_PROMPT = (
    "You are the eyes of a voice assistant. In one or two short sentences, describe what the camera sees "
    "that matters for a conversation: objects, especially anything held up to the camera, readable text, and "
    "the setting. Don't describe people's faces, expressions or identity. Don't speculate beyond what's visible."
)
COMPARE_PROMPT = (
    'Your description of the previous frame was: "{previous}"\n'
    "Compare the current frame below with it. Reply with a new description of the current frame only if "
    "something has changed that would matter in a conversation: a new object in hand or in view, an object put "
    "down or taken away, new text in view, or a different setting. Ignore small changes in pose, lighting or "
    f"framing. Otherwise reply with exactly {NO_CHANGE}.\n\nCurrent frame:"
)
ANSWER_PROMPT = (
    "You are the eyes of a voice assistant. Answer the question about this camera frame in one or two short "
    "sentences, from what's visible only. If the frame can't answer it, say briefly what you can see instead. "
    "Don't describe people's faces, expressions or identity.\n\nQuestion: {question}"
)

# Created on first use, so importing this module doesn't need the key.
client: AsyncOpenAI | None = None


class VisionError(RuntimeError):
    pass


def _client() -> AsyncOpenAI:
    global client
    if client is None:
        # The OpenAI SDK does not auto-read MODEL_API_KEY, so pass it explicitly.
        client = AsyncOpenAI(
            base_url="https://api.meta.ai/v1", api_key=os.environ["MODEL_API_KEY"]
        )
    return client


def _image(data_url: str) -> dict:
    return {"type": "image_url", "image_url": {"url": data_url}}


async def _ask(content: list[dict]) -> str:
    try:
        response = await _client().chat.completions.create(
            model=VISION_MODEL,
            messages=[{"role": "user", "content": content}],
            # Minimal reasoning keeps each description quick, and descriptions don't need more.
            reasoning_effort="minimal",
            max_completion_tokens=1000,
        )
    except APIError as e:
        raise VisionError(f"{VISION_MODEL} request failed: {e}") from None
    text = (response.choices[0].message.content or "").strip()
    if not text:
        raise VisionError(f"{VISION_MODEL} returned no text")
    return text


async def describe(
    image: str, previous: str | None = None, previous_image: str | None = None
) -> tuple[str, float]:
    """Return (description or NO_CHANGE, seconds). Pass the last described frame and its description."""
    start = time.monotonic()
    content: list[dict] = [{"type": "text", "text": DESCRIBE_PROMPT}]
    if previous and previous_image:
        # Show the model both frames, so it compares images rather than guessing from text.
        content += [
            {"type": "text", "text": "Previous frame:"},
            _image(previous_image),
            {"type": "text", "text": COMPARE_PROMPT.format(previous=previous)},
        ]
    content.append(_image(image))
    text = await _ask(content)
    if text.strip(" .").upper() == NO_CHANGE:
        text = NO_CHANGE
    return text, time.monotonic() - start


async def answer(image: str, question: str) -> tuple[str, float]:
    """Return (answer, seconds): the look_at_camera tool's answer about one fresh frame."""
    start = time.monotonic()
    prompt = ANSWER_PROMPT.format(question=question.strip() or "What can you see?")
    text = await _ask([{"type": "text", "text": prompt}, _image(image)])
    return text, time.monotonic() - start
