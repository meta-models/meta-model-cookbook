# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Talk to your coding agent: Muse Realtime Voice in front of Muse Code, through client-side delegation.

    python voice_coding_agent.py --repo ~/code/my-project            # talk (use headphones)
    python voice_coding_agent.py --repo ./demo --audio assets/request.wav   # a recorded request, no microphone

When you ask for something in the code, the voice model hands the request to this app (client-side delegation)
and keeps talking. The app runs Muse Code headless in your repo, turns its steps into quiet "Agent:" notes so the
voice model can say how it's going, and hands the result back for the voice model to speak.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import wave
from pathlib import Path

import websockets

REALTIME_URL = "wss://api.meta.ai/v1/voice/realtime"
REALTIME_MODEL = "muse-realtime-voice-1.0"
RATE = 24_000  # 16-bit mono PCM, both ways
CHUNK = RATE * 40 // 1000  # 40 ms of samples

INSTRUCTIONS = (
    "You are a friendly voice assistant for a developer, working alongside their coding agent. Keep answers short "
    "and conversational: one or two sentences."
)
# What the voice model may hand over (session.delegation_instructions). Without it, the model doesn't delegate.
# The capabilities section follows the API's recommended template; the other sections are this app's own rules.
DELEGATION_INSTRUCTIONS = """## Delegated Backend Capabilities

The backend is a coding agent working in the user's project, {repo}. It can:
- Read and explain the project's code.
- Edit files to fix bugs or make changes.
- Run commands, such as the tests.

## When to delegate

Delegate anything the user wants looked at, changed, tested or explained in their code or project, and say briefly \
that you're on it. Coding tasks take a while, so keep talking with the user meanwhile. Don't delegate requests to \
stop or cancel, or the user's yes or no to a confirmation: the app handles those itself.

## Progress notes

Developer notes starting "Agent:" report the agent's progress. Use them if the user asks how it's going, and don't \
read them out otherwise. When a developer instruction asks you to confirm a task or give an update, do it in one \
short sentence.
"""
# The prompt Muse Code gets for each hand-off.
TASK_PROMPT = (
    "A voice assistant handed you this request from its conversation with the user (most recent last):\n\n"
    "{conversation}\n\n"
    "Do what the user asked in this repository. As you work, say in a sentence what you're about to do before each "
    "step. When you finish, give a short spoken report in three to five plain sentences that the voice assistant "
    "can read aloud: what you found, what you changed and why, and the result of running the tests (or that you "
    "couldn't run them). No markdown, code or file links."
)
STOP_WORDS = re.compile(
    r"^\W*(stop|cancel|halt|abort)\b|\bstop (the|that|it)\b|\bcancel (the|that|it)\b",
    re.IGNORECASE,
)
YES_WORDS = re.compile(
    r"\b(yes|yeah|yep|sure|go ahead|do it|okay|ok|please do|sounds good)\b",
    re.IGNORECASE,
)
NO_WORDS = re.compile(
    r"\b(no|nope|don't|do not|cancel|stop|never mind|not now)\b", re.IGNORECASE
)
NOTE_GAP = 5  # seconds: at most one progress note this often
UPDATE_GAP = 20  # seconds: at most one spoken progress update this often
APPROVAL_TIMEOUT = 60  # seconds: no answer counts as no
MAX_ANSWER_WORDS = 6  # a longer turn isn't taken as a yes or no: "Okay, can you fix the tests?" isn't approval
# The agent's own report, before the app adds the changed files.
MAX_ANSWER_CHARS = 1_000
# Text items over 1,024 tokens are rejected. Trimming to 3,500 characters keeps English text under that.
MAX_ITEM_CHARS = 3_500
STOP_GRACE = 5  # seconds between asking the agent's processes to stop and killing them


def read_recording(path: Path) -> bytes:
    """The samples of a 24 kHz, mono, 16-bit WAV file: the format the API takes."""
    with wave.open(str(path), "rb") as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (RATE, 1, 2):
            raise SystemExit(f"{path} must be 24 kHz, mono, 16-bit")
        return wav.readframes(wav.getnframes())


def event(event_type: str, **fields) -> str:
    """Every frame after the handshake is an envelope with the event under "message"."""
    return json.dumps(
        {
            "event_id": f"evt_{uuid.uuid4().hex}",
            "type": event_type,
            "message": {"type": event_type, **fields},
        }
    )


def unwrap(raw: str | bytes) -> dict:
    frame = json.loads(raw)
    message = frame.get("message") if isinstance(frame.get("message"), dict) else {}
    return {"type": message.get("type") or frame.get("type") or "", **message}


def handshake(api_key: str, repo: Path) -> dict:
    audio_format = {"type": "audio/pcm", "rate": RATE}
    return {
        "model": REALTIME_MODEL,
        "authorization": {"access_token": api_key},  # bare, with no "Bearer " prefix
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
                "output": {"format": audio_format},
            },
            # Client-side delegation: hand-offs come to this app, which runs its own agent.
            "delegation": {"type": "CLIENT"},
            "delegation_instructions": DELEGATION_INSTRUCTIONS.format(repo=repo.name),
        },
    }


def plain(text: str) -> str:
    """Make an agent's answer easy to speak: no markdown links, code marks or long lists."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # [label](link) -> label
    text = re.sub(r"[`*#>]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:MAX_ANSWER_CHARS]


def clip(text: str, limit: int = MAX_ITEM_CHARS) -> str:
    """Keep a text item under the server's limit, cutting at a word boundary."""
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0] + "…"


def describe_step(payload: dict) -> str | None:
    """One Muse Code tool result, in a few words."""
    facts = payload.get("correlation_facts") or {}
    tool, ok = facts.get("tool_name", ""), facts.get("outcome") != "failure"
    edit = payload.get("edit_facts") or {}
    if edit.get("path"):
        return (
            f"edited {edit['path']} (+{edit.get('added', 0)} -{edit.get('removed', 0)})"
        )
    first = (payload.get("text") or "").splitlines()[0] if payload.get("text") else ""
    if tool == "read_file":
        match = re.search(r"`([^`]+)`", first)
        return f"read {match.group(1)}" if match else "read a file"
    if tool in ("bash", "shell", "exec_command"):
        return "ran a command" + ("" if ok else ", which failed")
    return f"used {tool}" + ("" if ok else ", which failed") if tool else None


class CodingAgent:
    """Runs Muse Code headless (`muse exec --json`) for one request, and reports its progress."""

    def __init__(self, muse: str, repo: Path, model: str | None, max_steps: int):
        self.muse, self.repo, self.model, self.max_steps = muse, repo, model, max_steps
        self.process: asyncio.subprocess.Process | None = None
        self.stopped = False
        self.edited: list[str] = []  # files the agent edited, in order

    async def run(self, prompt: str, on_progress) -> tuple[str, str]:
        """Return (answer, status), status being "completed", "stopped" or "failed". Calls
        on_progress(kind, text) with kind "remark" (the agent's own words between steps) or "step"."""
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(prompt)
        command = [self.muse, "exec", "--json", "--workspace", str(self.repo), "--prompt-file", f.name,
                   # No one can answer approval prompts in headless mode. Muse Code's OS sandbox stays on, so the
                   # agent can only write inside the repo and a temp folder.
                   "--disable-approval", "--max-model-steps", str(self.max_steps)]  # fmt: skip
        if self.model:
            command += ["--model", self.model]
        # Its own process group, so "stop" also ends the commands the agent started, such as a test run.
        self.process = await asyncio.create_subprocess_exec(
            *command,
            cwd=self.repo,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            start_new_session=True,
        )
        final, terminal, streamed = "", "", []
        assert self.process.stdout is not None
        try:
            while True:
                try:
                    line = await asyncio.wait_for(self.process.stdout.readline(), 1)
                except TimeoutError:
                    # A process that outlived Muse Code can hold the pipe open: don't wait for it after a stop.
                    if self.stopped and self.process.returncode is not None:
                        break
                    continue
                if not line:
                    break
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                kind, payload = (
                    record.get("payload_type", ""),
                    record.get("payload") or {},
                )
                if kind == "tool.result":
                    # Text before a tool call is the agent thinking aloud: report it as a remark, and keep only
                    # what it writes after its last tool call as the answer.
                    if remark := plain("".join(streamed))[:300]:
                        await on_progress("remark", remark)
                    streamed = []
                    edit = payload.get("edit_facts") or {}
                    if path := edit.get("path"):
                        # Paths can come back absolute: say them relative to the project.
                        edit["path"] = path = self.relative(path)
                        if path not in self.edited:
                            self.edited.append(path)
                    if step := describe_step(payload):
                        await on_progress("step", step)
                elif kind == "run.output.delta":
                    streamed.append(payload.get("text", ""))
                elif kind.startswith("run.terminal"):
                    terminal = payload.get("terminal", "")
                    final = payload.get("text") or payload.get("reason") or ""
            await self.process.wait()
        finally:
            os.unlink(f.name)
        answer = plain("".join(streamed) or final)
        if self.stopped:
            return (
                "Stopped the coding agent, as the user asked. Some files may already have changed.",
                "stopped",
            )
        if self.process.returncode != 0 or terminal not in ("", "completed"):
            return (
                f"The coding agent didn't finish. {answer or 'It gave no reason.'}",
                "failed",
            )
        return answer or "The coding agent finished without a summary.", "completed"

    def relative(self, path: str) -> str:
        try:
            return str(Path(path).resolve().relative_to(self.repo.resolve()))
        except ValueError:
            return path  # outside the project, or already relative

    def changed_files(self) -> str:
        """The app's own record of which files changed, to go with the agent's report."""
        return ", ".join(self.edited)

    def stop(self) -> None:
        """End the run: ask Muse Code and everything it started to stop, and kill them if they haven't soon after."""
        if not self.process or self.process.returncode is not None:
            return
        self.stopped = True
        self.signal(signal.SIGTERM)
        asyncio.get_running_loop().call_later(STOP_GRACE, self.signal, signal.SIGKILL)

    def signal(self, sig: int) -> None:
        if self.process is None:
            return
        try:
            # The group start_new_session made, led by Muse Code.
            os.killpg(self.process.pid, sig)
        except ProcessLookupError:
            pass  # already gone


class VoiceSession:
    def __init__(self, ws, args):
        self.ws, self.args = ws, args
        self.repo = Path(args.repo).resolve()
        self.transcript: list[tuple[str, str]] = []
        self.task: asyncio.Task | None = None
        self.agent: CodingAgent | None = None
        # User turns, numbered. The final transcript of a spoken turn can arrive after the voice model has
        # replied or handed over, so each turn's text is also built from the transcription deltas as they arrive.
        self.turn = 0  # the latest user turn
        self.turn_text = ""  # what's been heard of it so far
        self.turn_recorded = True  # its final text is in self.transcript
        # Spoken turns still waiting for their final transcript, oldest first.
        self.unfinished: list[int] = []
        # Approval: the question's reply, and the last turn before it ended. Only a later turn can answer.
        self.approval: asyncio.Future | None = None  # waiting for the user's yes or no
        # response.create for the question is out, so its reply is the next one.
        self.question_sent = False
        self.question_reply: str | None = None
        self.question_turn = 0  # the latest user turn when the question started
        self.answers_after: int | None = None  # set when the question's reply ends
        # The turn that answered, and the answer.
        self.approval_reply: tuple[int, bool] | None = None
        self.replying = False
        self.user_speaking = False
        # Progress: steps wait here until the next note, and spoken updates are spaced out.
        self.pending_notes: list[str] = []
        self.last_note = 0.0
        self.last_update = 0.0
        self.result_sent = False  # a result is out, so the next reply speaks it
        self.result_reply: str | None = None
        self.done = (
            asyncio.Event()
        )  # set once the first result has been spoken (--exit-after-task)
        # Playback: reply audio waits here for the speaker callback.
        self.playback = bytearray()
        # With --audio: the recording, waiting to go out in place of the microphone.
        self.recording = bytearray()
        self.lock = threading.Lock()
        self.drop_audio = False

    # ---- Conversation

    def heard(self, role: str, text: str, turn: int | None = None) -> None:
        """A finished turn: the assistant's, or the user's, with its turn number."""
        text = text.strip()
        if role == "User" and turn == self.turn:
            self.turn_text, self.turn_recorded = text, True
        if not text:
            return
        print(f"{'You' if role == 'User' else 'Assistant'}: {text}", flush=True)
        self.transcript = [*self.transcript, (role, text)][-10:]
        if role != "User":
            return
        if self.approval and not self.approval.done():
            self.answer_approval(text, turn)
        elif (
            self.agent
            and self.task
            and not self.task.done()
            and STOP_WORDS.search(text)
        ):
            print("  (stopping the coding agent)", flush=True)
            self.agent.stop()  # "stop" while the agent works ends the run

    def answer_approval(self, text: str, turn: int) -> bool:
        """Take a user turn as the answer to the approval question if it can be one: a short yes or no, said
        after the question was asked. A request said earlier ("Okay, can you fix the tests?"), or the question
        itself heard back through the microphone, doesn't count."""
        if not self.approval or self.approval.done() or self.answers_after is None:
            return False
        if turn <= self.answers_after or len(text.split()) > MAX_ANSWER_WORDS:
            return False
        # "No" first: "not now, okay?" is a no.
        for words, answer in ((NO_WORDS, False), (YES_WORDS, True)):
            if words.search(text):
                self.approval_reply = (turn, answer)
                self.approval.set_result(answer)
                return True
        return False

    def current_request(self) -> str:
        """The latest user turn, finished or not."""
        return self.turn_text

    def recent_turns(self) -> list[tuple[str, str]]:
        """The conversation so far, with the latest user turn even if its final transcript hasn't arrived."""
        if self.turn_recorded or not self.turn_text:
            return self.transcript
        return [*self.transcript, ("User", self.turn_text)]

    def typed(self, line: str) -> None:
        """A line typed in the terminal: y or n answers an approval. The API doesn't take typed messages."""
        line = line.strip()
        if not line:
            return
        if (
            self.approval
            and not self.approval.done()
            and line.lower() in ("y", "yes", "n", "no")
        ):
            self.approval.set_result(line.lower() in ("y", "yes"))
        else:
            print(
                "  (Talk to ask for something: typed messages aren't supported.)",
                flush=True,
            )

    async def request_reply(self) -> None:
        """Ask for a reply to the item just added. Sent while a reply is running, it waits for that reply to end.
        Every call follows a new item: after a reply, a response.create with nothing new is rejected."""
        await self.ws.send(event("response.create"))

    async def developer(self, text: str, reply: bool = False) -> None:
        """A developer instruction. Without a reply it's a quiet note the model uses if asked; with one, the
        model acts on it now."""
        item = {
            "type": "instruction",
            "role": "developer",
            "content": [{"type": "input_text", "text": clip(text)}],
        }
        await self.ws.send(event("conversation.item.create", item=item))
        if reply:
            await self.request_reply()

    async def deliver(self, delegation_id: str, answer: str) -> None:
        """Hand the result back: a delegation_output item, then response.create so the model says it. Both can be
        sent while the model is still talking; the reply with the result follows."""
        item = {
            "type": "commentary",
            "role": "delegation_output",
            "delegation_id": delegation_id,
            "content": [{"type": "input_text", "text": clip(answer)}],
        }
        await self.ws.send(event("conversation.item.create", item=item))
        await self.ws.send(event("response.create"))

    # ---- Client-side delegation

    async def on_delegation(self, delegation_id: str) -> None:
        # The hand-off can arrive before the turn's final transcript, so read the turn as heard so far.
        last_user = self.current_request()
        running = self.task is not None and not self.task.done()
        if self.approval and not self.approval.done():
            self.answer_approval(last_user, self.turn)
        answered = (
            self.approval_reply is not None and self.approval_reply[0] == self.turn
        )
        if (self.approval and not self.approval.done()) or answered:
            # The voice model handed over the user's answer to the approval question: heard() already has it.
            approved = self.approval_reply[1] if answered else None
            replies = {
                True: "The coding agent is starting now.",
                False: "Okay, the coding agent won't run.",
            }
            await self.deliver(
                delegation_id, replies.get(approved, "Waiting for the user's answer.")
            )
        elif STOP_WORDS.search(last_user):
            # The voice model handed over the "stop" itself: heard() has already stopped any run.
            answer = (
                "Stopping the coding agent now."
                if running
                else "The coding agent isn't running anything."
            )
            await self.deliver(delegation_id, answer)
        elif running:
            await self.deliver(
                delegation_id,
                "The coding agent is still working on the last request. Say stop to cancel it.",
            )
        else:
            self.task = asyncio.create_task(self.run_agent(delegation_id))

    async def approve(self, request: str) -> bool:
        """Ask by voice, with the terminal as a fallback. No answer within APPROVAL_TIMEOUT counts as no."""
        print(f"\n{'=' * 72}\n  Approve this coding task? Say yes or no, or type y or n and press Return.\n"
              f"  {request[:200]}\n{'=' * 72}", flush=True)  # fmt: skip
        self.approval = asyncio.get_running_loop().create_future()
        self.question_reply, self.answers_after = None, None
        # The next reply is the question; answers count once it has ended.
        self.question_sent = True
        await self.developer(
            "Before the coding agent starts, ask the user in one short question whether it should go ahead with "
            f'this: "{request[:300]}". Then wait for their answer, and don\'t delegate it.',
            reply=True,
        )
        try:
            ok = await asyncio.wait_for(self.approval, APPROVAL_TIMEOUT)
        except TimeoutError:
            ok = False
        finally:
            self.approval, self.question_sent = None, False
        print(f"  {'Approved' if ok else 'Not approved'}.", flush=True)
        return ok

    async def run_agent(self, delegation_id: str) -> None:
        # The hand-off carries only an ID: the request is in the conversation, so pass the recent turns.
        conversation = "\n".join(
            f"{role}: {text}" for role, text in self.recent_turns()[-6:]
        )
        request = self.current_request() or "the request"
        self.pending_notes = []  # notes left over from an earlier task don't belong to this one
        print(f"\n↳ Handed to the coding agent, in {self.repo}", flush=True)
        if not self.args.yes and not await self.approve(request):
            await self.deliver(
                delegation_id,
                "The user didn't approve running the coding agent, so nothing changed.",
            )
            self.result_sent = True
            return
        self.agent = CodingAgent(
            self.args.muse, self.repo, self.args.model, self.args.max_steps
        )
        started = time.monotonic()
        try:
            answer, status = await self.agent.run(
                TASK_PROMPT.format(conversation=conversation), self.on_progress
            )
        except FileNotFoundError:
            answer, status = (
                f"Muse Code isn't installed: no {self.args.muse} command found.",
                "failed",
            )
        if changed := self.agent.changed_files():
            answer += f" Files changed: {changed}."
        print(
            f"  agent {status} in {time.monotonic() - started:.0f}s: {answer}\n",
            flush=True,
        )
        await self.deliver(delegation_id, answer)
        self.result_sent = True

    async def on_progress(self, kind: str, text: str) -> None:
        """The agent's progress: always printed, sent to the voice model as quiet notes, and now and then spoken."""
        print(f"  agent{' says' if kind == 'remark' else ''}: {text}", flush=True)
        self.pending_notes.append(
            f"the agent says: {text}" if kind == "remark" else text
        )
        now = time.monotonic()
        if now - self.last_note >= NOTE_GAP:
            self.last_note = now
            await self.developer(clip("Agent: " + "; ".join(self.pending_notes)))
            self.pending_notes = []
        # A short spoken update when the agent says something or edits a file, spaced out and never over the user.
        speak = kind == "remark" or text.startswith("edited")
        if (
            speak
            and not self.args.quiet
            and now - self.last_update >= UPDATE_GAP
            and not self.replying
            and not self.user_speaking
        ):
            self.last_update = now
            await self.developer(
                f"Give the user a one-sentence spoken update on the coding agent's progress: {text[:300]}. Don't "
                "ask a question.",
                reply=True,
            )

    # ---- Events from Muse Realtime Voice

    async def receive(self) -> None:
        async for raw in self.ws:
            message = unwrap(raw)
            kind = message["type"]
            if kind == "session.created":
                print(f"Connected. Working in {self.repo}.", flush=True)
                if self.args.audio:
                    self.recording.extend(read_recording(self.args.audio))
            elif kind == "response.created":
                self.replying = True
                self.drop_audio = False
                reply_id = (message.get("response") or {}).get("id", "")
                if self.question_sent and self.question_reply is None:
                    self.question_reply, self.question_turn = reply_id, self.turn
                if self.result_sent and self.result_reply is None:
                    self.result_reply = reply_id
            elif kind == "response.done":
                self.replying = False
                response = message.get("response") or {}
                reply_id = response.get("id", "")
                if self.question_reply is not None and reply_id == self.question_reply:
                    # The question has been asked: only a later turn answers it. If the user talked over it, the
                    # turn that cut it off counts too, since the model won't ask again.
                    cut_off = response.get("status") == "cancelled"
                    self.answers_after = self.question_turn if cut_off else self.turn
            elif (
                kind == "response.output_audio.delta"
                and not self.drop_audio
                and not self.args.audio
            ):
                with self.lock:
                    self.playback.extend(base64.b64decode(message["delta"]))
            elif kind == "input_audio_buffer.speech_started":
                # A new user turn. If the model is talking, the server stops it; drop what's buffered here too.
                self.turn += 1
                self.turn_text, self.turn_recorded = "", False
                self.unfinished.append(self.turn)
                self.user_speaking = True
                self.drop_audio = True
                with self.lock:
                    self.playback.clear()
            elif kind == "input_audio_buffer.speech_stopped":
                self.user_speaking = False
            elif kind == "conversation.item.input_audio_transcription.delta":
                if not self.turn_recorded:
                    self.turn_text += message.get("delta", "")
            elif kind == "conversation.item.input_audio_transcription.completed":
                self.user_speaking = False
                turn = self.unfinished.pop(0) if self.unfinished else self.turn
                self.heard("User", message.get("transcript", ""), turn)
            elif kind == "response.output_audio_transcript.done":
                self.heard("Assistant", message.get("transcript", ""))
                if (
                    self.result_reply is not None
                    and message.get("response_id") == self.result_reply
                ):
                    self.done.set()
            elif kind == "conversation.delegation.created":
                await self.on_delegation(message["delegation_id"])
            elif kind == "error":
                print(
                    f"Error: {(message.get('error') or {}).get('message')}", flush=True
                )

    async def stream_recording(self) -> None:
        """With --audio, play the recording in place of the microphone, in real time, then silence: a session
        the client sends nothing on is closed after a while, and a coding task can take minutes."""
        size = CHUNK * 2
        while True:
            chunk = bytes(self.recording[:size]).ljust(size, b"\x00")
            del self.recording[:size]
            await self.ws.send(
                event(
                    "input_audio_buffer.append", audio=base64.b64encode(chunk).decode()
                )
            )
            await asyncio.sleep(CHUNK / RATE)

    async def stream_microphone(self) -> None:
        import sounddevice as sd  # only needed with a microphone

        loop = asyncio.get_running_loop()
        mic: asyncio.Queue[bytes] = asyncio.Queue()

        def on_mic(indata, frames, time_info, status):
            loop.call_soon_threadsafe(mic.put_nowait, bytes(indata))

        def on_speaker(outdata, frames, time_info, status):
            with self.lock:
                chunk = bytes(self.playback[: len(outdata)])
                del self.playback[: len(outdata)]
            outdata[:] = chunk.ljust(len(outdata), b"\x00")

        with (
            sd.RawInputStream(
                samplerate=RATE,
                channels=1,
                dtype="int16",
                blocksize=CHUNK,
                callback=on_mic,
            ),
            sd.RawOutputStream(
                samplerate=RATE, channels=1, dtype="int16", callback=on_speaker
            ),
        ):
            print(
                "Start talking. Press Ctrl+C to stop.",
                flush=True,
            )
            while True:
                chunk = await mic.get()
                with self.lock:
                    speaking = bool(self.playback)
                if self.args.speakers and speaking:
                    chunk = b"\x00" * len(
                        chunk
                    )  # without headphones, don't let the model hear itself
                await self.ws.send(
                    event(
                        "input_audio_buffer.append",
                        audio=base64.b64encode(chunk).decode(),
                    )
                )


async def main(args) -> None:
    repo = Path(args.repo).resolve()
    async with websockets.connect(REALTIME_URL, max_size=None, open_timeout=30) as ws:
        await ws.send(json.dumps(handshake(os.environ["MODEL_API_KEY"], repo)))
        session = VoiceSession(ws, args)
        # Lines typed in the terminal: y or n for an approval.
        loop = asyncio.get_running_loop()

        def on_stdin() -> None:
            line = sys.stdin.readline()
            if not line:  # end of input
                loop.remove_reader(sys.stdin)
                return
            session.typed(line)

        try:
            loop.add_reader(sys.stdin, on_stdin)
        except (OSError, ValueError, NotImplementedError):
            pass  # no terminal to read from
        jobs = [asyncio.create_task(session.receive())]
        if args.exit_after_task:
            jobs.append(asyncio.create_task(session.done.wait()))
        audio = (
            session.stream_recording() if args.audio else session.stream_microphone()
        )
        jobs.append(asyncio.create_task(audio))
        try:
            finished, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
            for job in finished:
                job.result()  # surface errors from whichever side ended
        except websockets.ConnectionClosed as e:
            reason = f": {e.rcvd.reason}" if e.rcvd and e.rcvd.reason else ""
            print(
                f"\nThe voice session closed ({e.rcvd.code if e.rcvd else 'no close code'}{reason})."
            )
        finally:
            try:
                loop.remove_reader(sys.stdin)
            except (OSError, ValueError, NotImplementedError):
                pass
            if session.agent:
                session.agent.stop()
            for job in [*jobs, session.task]:
                if job:
                    job.cancel()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo", required=True, help="the project the coding agent works in"
    )
    parser.add_argument(
        "--audio",
        type=Path,
        help="play this WAV file (24 kHz, mono, 16-bit) as the microphone, with no audio out; "
        "make one with make_test_audio.py from recipe 01",
    )
    parser.add_argument(
        "--yes", action="store_true", help="don't ask before each coding task"
    )
    parser.add_argument(
        "--model", help="Muse Code model for the coding agent (default: Muse Code's)"
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=40,
        help="cap on the coding agent's model steps",
    )
    parser.add_argument("--muse", default="muse", help="the Muse Code command")
    parser.add_argument(
        "--speakers",
        action="store_true",
        help="mute the mic while the reply plays (no headphones)",
    )
    parser.add_argument(
        "--exit-after-task",
        action="store_true",
        help="quit once the first task's result is spoken",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="no spoken progress updates: the model reports progress only when asked",
    )
    args = parser.parse_args()
    if not os.environ.get("MODEL_API_KEY"):
        raise SystemExit(
            "Set MODEL_API_KEY first: export MODEL_API_KEY=<your Model API key>"
        )
    repo = Path(args.repo).expanduser().resolve()
    if not repo.is_dir():
        raise SystemExit(f"No such folder: {args.repo}")
    if args.audio:
        read_recording(
            args.audio
        )  # fail now, not after connecting, if the file isn't usable
    # The agent can change anything inside --repo, so it has to be a project, not your home folder or the disk.
    if repo in (Path.home().resolve(), Path(repo.anchor)):
        raise SystemExit(f"Point --repo at a project folder, not {repo}.")
    try:
        in_git = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--is-inside-work-tree"],
            check=False,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except FileNotFoundError:
        in_git = ""  # no git installed
    if in_git != "true":
        print(
            f"Warning: {repo} isn't a git repository, so you can't review the agent's changes with git diff.",
            flush=True,
        )
    try:
        asyncio.run(main(args))
    except KeyboardInterrupt:
        print("\nStopped.")
