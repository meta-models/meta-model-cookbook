# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Check a running relay end to end, without a browser, microphone or camera.

    python relay.py &          # in another terminal, or in the background
    python check.py            # both modes
    python check.py --mode look

It connects to the relay the way the page does, plays the camera with assets/test_frame.jpg (a hand holding a
yellow rubber duck up to the webcam), plays the microphone with assets/question.wav (a spoken "What am I holding up
to the camera?"), and checks the assistant's spoken answer. The API takes speech, not typed messages, so the
question is a recording: make_test_audio.py made it, and makes others.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import sys
import time
import wave
from pathlib import Path

import websockets

HERE = Path(__file__).resolve().parent
FRAME = (
    "data:image/jpeg;base64,"
    + base64.b64encode((HERE / "assets" / "test_frame.jpg").read_bytes()).decode()
)
QUESTION = HERE / "assets" / "question.wav"  # "What am I holding up to the camera?"
EXPECTED = ("duck",)
RATE = 24_000  # 16-bit mono PCM
CHUNK = RATE * 40 // 1000 * 2  # 40 ms of audio, in bytes, as the page sends it


def read_recording(path: Path) -> bytes:
    """The samples of a 24 kHz, mono, 16-bit WAV file: the format the API takes."""
    with wave.open(str(path), "rb") as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (RATE, 1, 2):
            raise SystemExit(
                f"{path} must be 24 kHz, mono, 16-bit: make it with make_test_audio.py"
            )
        return wav.readframes(wav.getnframes())


def event(event_type: str, **fields) -> str:
    return json.dumps({"type": event_type, "message": {"type": event_type, **fields}})


async def check(url: str, mode: str, timeout: float) -> bool:
    print(f"\n== {mode}")
    start = time.monotonic()
    seen: list[str] = []
    answers: list[str] = []
    # The relay accepts connections only from its own page, so send the page's origin, as a browser would.
    origin = url.replace("ws://", "http://", 1).replace("wss://", "https://", 1)
    origin = origin.split("/ws")[0]
    async with websockets.connect(url, origin=origin, max_size=None) as ws:
        await ws.send(json.dumps({"type": "app.start", "mode": mode}))
        asked = False
        # Recorded speech waiting to go out. Silence plays when it's empty, as from a quiet microphone.
        queued = bytearray()

        async def microphone() -> None:
            """Stand in for the page's microphone: 40 ms chunks in real time, silence between questions."""
            while True:
                chunk = bytes(queued[:CHUNK]).ljust(CHUNK, b"\x00")
                del queued[:CHUNK]
                audio = base64.b64encode(chunk).decode()
                await ws.send(event("input_audio_buffer.append", audio=audio))
                await asyncio.sleep(0.04)

        def ask() -> None:
            nonlocal asked
            asked = True
            queued.extend(read_recording(QUESTION))
            print(f"{time.monotonic() - start:5.1f}s  playing {QUESTION.name}")

        mic: asyncio.Task | None = None
        try:
            async with asyncio.timeout(timeout):
                async for raw in ws:
                    frame = json.loads(raw)
                    kind = frame.get("type", "")
                    message = frame.get("message") or {}
                    kind = message.get("type") or kind
                    t = f"{time.monotonic() - start:5.1f}s "
                    if kind == "session.created":
                        print(t, "session created")
                        mic = asyncio.create_task(microphone())
                        if mode == "notes":
                            await ws.send(
                                json.dumps({"type": "app.frame", "image": FRAME})
                            )  # one camera frame
                        else:
                            ask()
                    elif kind == "app.vision":
                        print(
                            t,
                            "camera note:",
                            frame.get("description")
                            or frame.get("error")
                            or "no change",
                        )
                        if not asked and frame.get("description"):
                            ask()
                    elif kind == "app.capture":
                        seen.append("capture")
                        await ws.send(
                            json.dumps(
                                {
                                    "type": "app.frame",
                                    "image": FRAME,
                                    "call_id": frame["call_id"],
                                }
                            )
                        )
                    elif kind == "app.tool_call":
                        seen.append("tool_call")
                        print(t, f"tool call: {frame['name']}({frame['arguments']})")
                    elif kind == "app.tool_output":
                        print(t, "tool output:", frame["output"])
                    elif (
                        kind == "conversation.item.input_audio_transcription.completed"
                    ):
                        print(t, "heard:", message.get("transcript", ""))
                    elif kind == "response.output_audio_transcript.done":
                        answers.append(message.get("transcript", ""))
                        print(t, "assistant:", answers[-1])
                        if asked and any(w in answers[-1].lower() for w in EXPECTED):
                            break
                    elif kind == "error":
                        print(t, "error:", message.get("error"))
                        print("FAIL")
                        return False
        except TimeoutError:
            print(f"timed out after {timeout:.0f}s")
        finally:
            if mic:
                mic.cancel()
    ok = any(w in " ".join(answers).lower() for w in EXPECTED)
    if mode == "look":
        ok = ok and "tool_call" in seen and "capture" in seen
    print("PASS" if ok else "FAIL")
    return ok


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="ws://localhost:8080/ws")
    parser.add_argument("--mode", choices=["notes", "look", "both"], default="both")
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args()
    modes = ["notes", "look"] if args.mode == "both" else [args.mode]
    results = [await check(args.url, mode, args.timeout) for mode in modes]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
