# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""A WebSocket relay between a browser and Muse Realtime Voice, with camera vision from Muse Ember.

    python relay.py                 # then open http://localhost:8080
    python relay.py --port 9000

The browser never sees your key or the session settings. For each visitor, the relay:

1. checks who is connecting (a stand-in here: replace authenticate() with your sign-in),
2. opens a Muse Realtime Voice session with its own handshake: key, instructions and delegation,
3. accepts only microphone audio from the browser, and rebuilds each event itself,
4. gives the voice model eyes, in one of two ways the page picks at Start:
   - "notes": the page streams camera frames, Muse Ember describes each one, and every change goes
     into the conversation as a developer note ("Camera: ...");
   - "look": server-side delegation with a look_at_camera tool. When the user asks about what they're
     showing, the voice model delegates, the delegation model calls the tool, and the relay answers it
     with Muse Ember and one fresh frame,
5. closes both sockets together.

It accepts WebSocket connections only from its own page (the Origin header), and holds microphone audio
until the session has started.

It also tells the page what happens behind the scenes (app.* events) so you can watch it work. A
production relay would keep those on the server.
"""

from __future__ import annotations

import argparse
import asyncio
import http
import json
import os
import uuid
from collections import Counter
from pathlib import Path

import vision
import websockets
from websockets.asyncio.server import ServerConnection, serve
from websockets.datastructures import Headers
from websockets.http11 import Request, Response

REALTIME_URL = "wss://api.meta.ai/v1/voice/realtime"
REALTIME_MODEL = "muse-realtime-voice-1.0"
DELEGATION_MODEL = "muse-ember-1.1"  # runs the look_at_camera tool calls; leave it out for the server's default
RATE = 24_000  # 16-bit mono PCM, both ways

INSTRUCTIONS = (
    "You are a friendly voice assistant. Keep answers short and conversational."
)
NOTES_INSTRUCTIONS = (
    "\n\nWhen the user's camera is on, you'll get developer notes starting with \"Camera:\" that describe what "
    "it shows right now. Treat them as what you can see, and use them when they're relevant. Don't comment on "
    "every update, and never mention the notes themselves."
)
LOOK_TOOL = {
    "type": "function",
    "name": "look_at_camera",
    "description": (
        "Look through the user's camera right now and answer a question about what it shows. "
        "Call it for any question about what the user sees, holds or has around them."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "question": {
                "type": "string",
                "description": "What to find out, in the user's words.",
            }
        },
        "required": ["question"],
    },
}
# What the delegation model is told (delegation.responses.instructions).
LOOK_BACKEND_INSTRUCTIONS = (
    "You see through the user's camera for a voice assistant. Use look_at_camera for anything about what the "
    "user sees, holds or has around them, and never guess what the camera shows. Answer in one or two plain "
    "sentences: the voice assistant reads your answer aloud."
)

# A browser may send microphone audio (input_audio_buffer.append) and nothing else. The relay rebuilds each event and
# drops everything else, so a browser can't change the instructions, add developer notes or answer tool calls. The
# API doesn't take typed user messages: test with a recording instead (make_test_audio.py, check.py).
# The API rejects a text item over 1,024 tokens. Trimming to 3,500 characters keeps English text under that.
MAX_TEXT_CHARS = 3_500
MAX_AUDIO_CHARS = (
    64_000  # base64 audio in one append; the page sends 40 ms, about 2,600 characters
)
MAX_FRAME_CHARS = 2_000_000  # a JPEG data URL; the page sends about 50 KB
MAX_MESSAGE_BYTES = (
    4 * 2**20
)  # the largest WebSocket message the relay accepts from a browser
LOOK_FRAME_TIMEOUT = (
    5  # seconds to wait for the page's frame before telling the model the camera is off
)
MAX_SESSIONS_PER_USER = 2

STATIC = Path(__file__).resolve().parent / "static"
CONTENT_TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}

active: Counter[str] = Counter()


# ---- Wire format: every frame after the handshake is an envelope with the event under "message".


def event(event_type: str, **fields) -> str:
    return json.dumps(
        {
            "event_id": f"evt_{uuid.uuid4().hex}",
            "type": event_type,
            "message": {"type": event_type, **fields},
        }
    )


def developer_note(text: str) -> dict:
    """A developer instruction: added to the conversation silently, for the model to use when it's relevant."""
    return {
        "type": "instruction",
        "role": "developer",
        "content": [{"type": "input_text", "text": text}],
    }


def clip(text: str, limit: int = MAX_TEXT_CHARS) -> str:
    """Trim text to the limit at a word boundary, so an item is never rejected for its length."""
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:") + "..."


def unwrap(raw: str | bytes) -> dict:
    """The event inside a frame, with its type set."""
    frame = json.loads(raw)
    message = frame.get("message") if isinstance(frame.get("message"), dict) else {}
    return {"type": message.get("type") or frame.get("type") or "", **message}


def handshake(api_key: str, mode: str) -> dict:
    """The first frame on the upstream socket. The key goes in bare, with no "Bearer " prefix."""
    audio_format = {"type": "audio/pcm", "rate": RATE}
    session: dict = {
        "instructions": INSTRUCTIONS + (NOTES_INSTRUCTIONS if mode == "notes" else ""),
        "audio": {
            "input": {
                "format": audio_format,
                # The server detects the end of each turn and replies on its own.
                "turn_detection": {
                    "create_response": True,
                    "vad_settings": {"type": "native_vad", "endpointing_delay_ms": 600},
                },
            },
            "output": {"format": audio_format},
        },
    }
    if mode == "look":
        session["delegation"] = {
            "type": "RESPONSES",
            "responses": {
                "model": DELEGATION_MODEL,
                "instructions": LOOK_BACKEND_INSTRUCTIONS,
                "reasoning": {"effort": "low"},
                "tools": [LOOK_TOOL],
            },
        }
    return {
        "model": REALTIME_MODEL,
        "authorization": {"access_token": api_key},
        "session": session,
    }


# ---- HTTP: the page, and who's connecting.


def authenticate(request: Request) -> str | None:
    """Stand-in for your app's sign-in: return the user's ID, or None to refuse the connection.

    Everyone is "local-user" here. In a real app, check your session cookie or token from the request.
    """
    return "local-user"


def serve_static(connection: ServerConnection, request: Request) -> Response | None:
    """Serve the page on plain HTTP requests; let /ws through to the relay."""
    path = request.path.split("?")[0]
    if path == "/ws":
        return None
    file = (STATIC / ("index.html" if path == "/" else path.lstrip("/"))).resolve()
    if file.parent != STATIC or not file.is_file() or file.suffix not in CONTENT_TYPES:
        return connection.respond(http.HTTPStatus.NOT_FOUND, "Not found\n")
    body = file.read_bytes()
    headers = Headers(
        [
            ("Content-Type", f"{CONTENT_TYPES[file.suffix]}; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
        ]
    )
    return Response(http.HTTPStatus.OK, "OK", headers, body)


# ---- One visitor's session.


class Session:
    def __init__(
        self,
        page: ServerConnection,
        voice: websockets.ClientConnection,
        user: str,
        mode: str,
    ):
        self.page, self.voice, self.user, self.mode = page, voice, user, mode
        # Microphone audio waits for session.created: anything sent before it would arrive in one burst.
        self.live = False
        # Camera notes: the description task, and the last description with its frame.
        self.describing: asyncio.Task | None = None
        self.last_description: str | None = None
        self.last_frame: str | None = None
        # Look tool: frames the page owes us (call_id -> future), and each delegation step's tool calls:
        # delegation_id -> {"calls": call_ids in arrival order, "outputs": call_id -> output, "sent": how many
        # outputs have gone out, "paused": the delegation model is waiting for them}.
        self.frames: dict[str, asyncio.Future] = {}
        self.pending: dict[str, dict] = {}
        self.tasks: set[asyncio.Task] = set()

    def log(self, text: str) -> None:
        print(f"[{self.user}] {text}", flush=True)

    async def to_page(self, event_type: str, **fields) -> None:
        """Behind-the-scenes news for the page's conversation view."""
        try:
            await self.page.send(json.dumps({"type": event_type, **fields}))
        except websockets.ConnectionClosed:
            pass

    def spawn(self, coro) -> None:
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def run(self) -> None:
        directions = [
            asyncio.create_task(self.page_to_voice()),
            asyncio.create_task(self.voice_to_page()),
        ]
        # When either side disconnects, close both.
        await asyncio.wait(directions, return_when=asyncio.FIRST_COMPLETED)
        for task in [*directions, self.describing, *self.tasks]:
            if task is not None:
                task.cancel()

    # ---- Browser -> Muse Realtime Voice

    async def page_to_voice(self) -> None:
        async for raw in self.page:
            try:
                frame = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(frame, dict):
                continue
            if frame.get("type") == "app.frame":
                self.on_frame(frame)
                continue
            message = frame.get("message")
            event_type = message.get("type") if isinstance(message, dict) else None
            if event_type == "input_audio_buffer.append":
                audio = message.get("audio")
                # Rebuild the event with the audio only. Drop it until the session has started.
                if (
                    self.live
                    and isinstance(audio, str)
                    and len(audio) <= MAX_AUDIO_CHARS
                ):
                    await self.voice.send(
                        event("input_audio_buffer.append", audio=audio)
                    )

    def on_frame(self, frame: dict) -> None:
        image = frame.get("image")
        valid = (
            isinstance(image, str)
            and image.startswith("data:image/jpeg;base64,")
            and len(image) <= MAX_FRAME_CHARS
        )
        waiting = self.frames.get(frame.get("call_id") or "")
        if (
            waiting is not None
        ):  # a fresh frame for look_at_camera; no image means the camera is off
            if not waiting.done():
                waiting.set_result(image if valid else None)
        elif (
            valid
            and self.mode == "notes"
            and (self.describing is None or self.describing.done())
        ):
            self.describing = asyncio.create_task(self.describe(image))

    async def describe(self, image: str) -> None:
        """Muse Ember describes the frame; a change goes into the conversation as a developer note."""
        try:
            text, seconds = await vision.describe(
                image, self.last_description, self.last_frame
            )
        except vision.VisionError as e:
            self.log(f"camera: {e}")
            await self.to_page("app.vision", error=str(e))
            return
        if text == vision.NO_CHANGE:
            await self.to_page("app.vision", unchanged=True, seconds=round(seconds, 1))
            return
        self.last_description, self.last_frame = text, image
        note = clip(f"Camera: {text}")
        await self.voice.send(
            event("conversation.item.create", item=developer_note(note))
        )
        await self.to_page("app.vision", description=text, seconds=round(seconds, 1))
        await self.to_page("app.note", text=note)

    # ---- Muse Realtime Voice -> browser

    async def voice_to_page(self) -> None:
        async for raw in self.voice:
            message = unwrap(raw)
            event_type = message["type"]
            if event_type == "session.created":
                # It reports the session's settings: instructions, delegation and tools. The page only needs
                # to know the session has started.
                self.live = True
                await self.page.send(event("session.created"))
                continue
            if event_type == "delegation.tool_call":
                await self.on_tool_call(message)
            elif event_type == "delegation.response.done":
                await self.on_delegation_done(message)
            # Tool traffic stays between this server and the API.
            if not event_type.startswith("delegation."):
                await self.page.send(raw)

    async def on_tool_call(self, message: dict) -> None:
        delegation_id, call_id = message["delegation_id"], message["call_id"]
        name, arguments = message.get("name", ""), message.get("arguments") or "{}"
        state = self.pending.setdefault(
            delegation_id, {"calls": [], "outputs": {}, "sent": 0, "paused": False}
        )
        state["calls"].append(call_id)
        self.log(f"tool call {name}({arguments})")
        await self.to_page(
            "app.tool_call", call_id=call_id, name=name, arguments=arguments
        )
        if name == "look_at_camera":
            # It takes a moment, so it runs in a task; the output may arrive after the pause.
            self.spawn(self.look_at_camera(delegation_id, call_id, arguments))
        else:
            await self.tool_output(
                delegation_id, call_id, json.dumps({"error": f"unknown tool {name}"})
            )

    async def look_at_camera(
        self, delegation_id: str, call_id: str, arguments: str
    ) -> None:
        """Ask the page for a fresh frame, then have Muse Ember answer the question about it."""
        try:
            question = str(json.loads(arguments).get("question") or "")
        except (ValueError, AttributeError):
            question = ""
        frame = asyncio.get_running_loop().create_future()
        self.frames[call_id] = frame
        await self.to_page("app.capture", call_id=call_id)
        try:
            image = await asyncio.wait_for(frame, LOOK_FRAME_TIMEOUT)
            if image is None:
                raise TimeoutError
            output, _ = await vision.answer(image, question)
        except TimeoutError:
            output = "The camera is off, so nothing can be seen right now."
        except vision.VisionError as e:
            output = f"The camera couldn't be read: {e}"
        finally:
            self.frames.pop(call_id, None)
        await self.tool_output(delegation_id, call_id, output)

    async def tool_output(self, delegation_id: str, call_id: str, output: str) -> None:
        """Keep a finished tool's output, and send every output that's next in line.

        The server matches outputs to calls by the order they arrive, not by call_id, so outputs go out in
        the order the calls came, even when a later tool finishes first.
        """
        state = self.pending.get(delegation_id)
        if state is None:  # the delegation ended (cancelled, superseded or failed)
            self.log(f"dropped the output for {call_id}: its delegation has ended")
            return
        state["outputs"][call_id] = clip(output)
        while (
            state["sent"] < len(state["calls"])
            and state["calls"][state["sent"]] in state["outputs"]
        ):
            next_call = state["calls"][state["sent"]]
            await self.send_tool_output(next_call, state["outputs"][next_call])
            state["sent"] += 1
        await self.continue_if_ready(delegation_id)

    async def send_tool_output(self, call_id: str, output: str) -> None:
        # Tool outputs are text, wrapped as {"type": "text", "value": ...}.
        item = {
            "type": "function_call_output",
            "call_id": call_id,
            "output": {"type": "text", "value": output},
        }
        await self.voice.send(event("delegation.item.create", item=item))
        await self.to_page("app.tool_output", call_id=call_id, output=output)

    async def on_delegation_done(self, message: dict) -> None:
        """A delegation step ended. With output_text, that's the answer, which the voice model speaks. A
        cancelled, superseded or failed delegation is over. Otherwise, if the step called tools, the model is
        waiting for their outputs: once every one has gone out, let it continue."""
        delegation_id = message.get("delegation_id", "")
        status = message.get("status")
        state = self.pending.get(delegation_id)
        if message.get("output_text") or status in (
            "cancelled",
            "superseded",
            "failed",
        ):
            self.pending.pop(delegation_id, None)
            if status in ("cancelled", "superseded", "failed"):
                self.log(f"delegation {status}")
            return
        if state is None:  # the step called no tools, so there's nothing to wait for
            return
        state["paused"] = True
        await self.continue_if_ready(delegation_id)

    async def continue_if_ready(self, delegation_id: str) -> None:
        state = self.pending.get(delegation_id)
        if (
            state is not None
            and state["paused"]
            and state["sent"] == len(state["calls"])
        ):
            del self.pending[delegation_id]
            # No ID needed: the server finds the delegation from the outputs' call_ids.
            await self.voice.send(event("delegation.response.create"))


async def start_mode(page: ServerConnection) -> str:
    """The page's first frame says which way to see: {"type": "app.start", "mode": "notes" | "look"}."""
    try:
        frame = json.loads(await asyncio.wait_for(page.recv(), 10))
    except (TimeoutError, ValueError, websockets.ConnectionClosed):
        return "notes"
    mode = (
        frame.get("mode")
        if isinstance(frame, dict) and frame.get("type") == "app.start"
        else None
    )
    return mode if mode in ("notes", "look") else "notes"


async def relay(page: ServerConnection) -> None:
    user = authenticate(page.request)
    if user is None:
        await page.close(1008, "Sign in first")
        return
    if active[user] >= MAX_SESSIONS_PER_USER:
        await page.close(1008, "Too many sessions")
        return
    active[user] += 1
    try:
        mode = await start_mode(page)
        try:
            voice = await websockets.connect(
                REALTIME_URL, max_size=None, open_timeout=30
            )
        except (OSError, websockets.InvalidHandshake, TimeoutError) as e:
            print(f"[{user}] couldn't reach Muse Realtime Voice: {e}", flush=True)
            await page.close(1011, "Couldn't reach Muse Realtime Voice")
            return
        async with voice:
            await voice.send(json.dumps(handshake(os.environ["MODEL_API_KEY"], mode)))
            print(f"[{user}] session opened ({mode})", flush=True)
            await Session(page, voice, user, mode).run()
        print(f"[{user}] session closed", flush=True)
    finally:
        active[user] -= 1


async def main(host: str, port: int) -> None:
    # Browsers let any site open a WebSocket to any address, localhost included, so accept connections only
    # from this relay's own page. In production, list your site's origin, such as "https://example.com".
    origins = [f"http://localhost:{port}", f"http://127.0.0.1:{port}"]
    async with serve(
        relay,
        host,
        port,
        origins=origins,
        max_size=MAX_MESSAGE_BYTES,
        process_request=serve_static,
    ):
        print(f"Open http://localhost:{port}", flush=True)
        await asyncio.get_running_loop().create_future()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="interface to listen on (default: this machine only)",
    )
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    if not os.environ.get("MODEL_API_KEY"):
        raise SystemExit(
            "Set MODEL_API_KEY first: export MODEL_API_KEY=<your Model API key>"
        )
    try:
        asyncio.run(main(args.host, args.port))
    except KeyboardInterrupt:
        print("\nStopped.")
