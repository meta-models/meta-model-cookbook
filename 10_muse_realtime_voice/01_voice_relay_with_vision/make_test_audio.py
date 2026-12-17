# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Record a spoken test question as a WAV file, with Muse Realtime Voice reading it aloud.

    python make_test_audio.py "What am I holding up to the camera?" assets/question.wav
    python make_test_audio.py "Can you open Notes and write hello?" question.wav --voice rain

Muse Realtime Voice takes speech, not typed messages, so a test that runs without a microphone streams a
recording in its place. This script makes one: it opens a session, asks the model to say your line word
for word, and saves the reply audio as a WAV file (24 kHz, mono, 16-bit), the format the API takes as
input. It checks the reply's transcript against your line and tries again if the model changed the
wording. Every recipe in this section ships its test recordings, made this way, and you can make your own.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import wave
from base64 import b64decode

import websockets

REALTIME_URL = "wss://api.meta.ai/v1/voice/realtime"
REALTIME_MODEL = "muse-realtime-voice-1.0"
RATE = 24_000  # 16-bit mono PCM, both ways
PAD_SECONDS = 0.25  # silence before and after the speech, so a recording doesn't start or stop mid-sound

INSTRUCTIONS = (
    "You record test audio. When a developer instruction gives you a line, say exactly that line, word for "
    "word, in a natural voice, as if you were a person asking it. Say nothing else: no greeting, no comment "
    "and no answer to the line."
)


def event(event_type: str, **fields) -> str:
    return json.dumps({"type": event_type, "message": {"type": event_type, **fields}})


def unwrap(raw: str | bytes) -> dict:
    frame = json.loads(raw)
    message = frame.get("message") if isinstance(frame.get("message"), dict) else {}
    return {"type": message.get("type") or frame.get("type") or "", **message}


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))


async def say(api_key: str, line: str, voice: str | None) -> tuple[bytes, str]:
    """One session: the model says the line. Returns the audio and its transcript."""
    audio_format = {"type": "audio/pcm", "rate": RATE}
    output: dict = {"format": audio_format}
    if voice:
        output["voice"] = voice
    handshake = {
        "model": REALTIME_MODEL,
        "authorization": {"access_token": api_key},  # bare key, no "Bearer " prefix
        "session": {
            "instructions": INSTRUCTIONS,
            "audio": {
                "input": {
                    "format": audio_format,
                    "turn_detection": {
                        "create_response": True,
                        "vad_settings": {
                            "type": "native_vad",
                            "endpointing_delay_ms": 600,
                        },
                    },
                },
                "output": output,
            },
        },
    }
    audio = bytearray()
    transcript = ""
    async with websockets.connect(REALTIME_URL, max_size=None, open_timeout=30) as ws:
        await ws.send(json.dumps(handshake))
        async with asyncio.timeout(60):
            async for raw in ws:
                message = unwrap(raw)
                kind = message["type"]
                if kind == "session.created":
                    # A developer instruction, then a request for a reply: the model speaks the line.
                    instruction = {
                        "type": "instruction",
                        "role": "developer",
                        "content": [
                            {
                                "type": "input_text",
                                "text": f"Say exactly this, and nothing else: {line}",
                            }
                        ],
                    }
                    await ws.send(event("conversation.item.create", item=instruction))
                    await ws.send(event("response.create"))
                elif kind == "response.output_audio.delta":
                    audio.extend(b64decode(message["delta"]))
                elif kind == "response.output_audio_transcript.done":
                    transcript = message.get("transcript", "")
                elif kind == "response.done":
                    break
                elif kind == "error":
                    raise RuntimeError(
                        (message.get("error") or {}).get("message") or str(message)
                    )
    return bytes(audio), transcript


def write_wav(path: str, pcm: bytes) -> float:
    pad = b"\x00\x00" * int(RATE * PAD_SECONDS)
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(pad + pcm + pad)
    return (len(pcm) + 2 * len(pad)) / 2 / RATE


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("line", help="what the recording should say")
    parser.add_argument("out", help="the WAV file to write")
    parser.add_argument(
        "--voice",
        help="a voice ID from https://dev.meta.ai/docs/muse-realtime-voice#voices, such as rain "
        "(default: the API's default voice)",
    )
    parser.add_argument(
        "--tries",
        type=int,
        default=3,
        help="attempts before giving up on an exact reading",
    )
    args = parser.parse_args()
    api_key = os.environ.get("MODEL_API_KEY")
    if not api_key:
        raise SystemExit(
            "Set MODEL_API_KEY first: export MODEL_API_KEY=<your Model API key>"
        )
    for attempt in range(1, args.tries + 1):
        audio, transcript = await say(api_key, args.line, args.voice)
        if audio and words(transcript) == words(args.line):
            seconds = write_wav(args.out, audio)
            print(f"Wrote {args.out} ({seconds:.1f} s): {transcript}")
            return 0
        print(
            f"Try {attempt}: the model said {transcript!r}, not the line. Trying again.",
            file=sys.stderr,
        )
    print(
        "Gave up: no exact reading. Try a shorter line, or another voice.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
