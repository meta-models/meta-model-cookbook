# Voice assistant with vision: a WebSocket relay

|  |  |
|---|---|
| **Section** | [Muse Realtime Voice](https://dev.meta.ai/docs/cookbook/muse-realtime-voice) |
| **Docs** | [Muse Realtime Voice guide](https://dev.meta.ai/docs/muse-realtime-voice) · [Build a relay](https://dev.meta.ai/docs/muse-realtime-voice#relay) · [Delegate to a Muse model](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation) |
| **Time to complete** | ~15 min |
| **Models** | `muse-realtime-voice-1.0` for the conversation, `muse-ember-1.1` for vision and tool calls |
| **Language** | Python (server), JavaScript (browser) |
| **Prerequisites** | Python 3.11+, a `MODEL_API_KEY`, and a browser with a microphone and camera |

Talk to Muse Realtime Voice from a web page and let it see through your camera. The page streams your microphone,
plays the replies and shows the conversation. A small Python relay sits in the middle: it holds your key, opens the
voice session and gives the model its eyes, with Muse Ember describing the camera.

## Build it with a coding agent

You can run the code here as it is, or have a coding agent build your own version. [`AGENTS.md`](AGENTS.md) lists the
protocol rules this relay depends on, with links to the [Muse Realtime Voice
guide](https://dev.meta.ai/docs/muse-realtime-voice): the handshake, the audio format, when to send `response.create`,
and how to step a delegation. Agents that read `AGENTS.md`, such as OpenCode, pick it up automatically; otherwise
point your agent at it. Then give it a prompt like this one, from a new folder with `AGENTS.md` copied in:

```
Build a voice assistant with vision on Muse Realtime Voice: a Python WebSocket relay that serves a web page and
keeps my MODEL_API_KEY on the server, so the browser never sees it. The page streams my microphone, plays the
replies, lets me talk over them, and shows the conversation. Give the voice model my webcam in two modes I pick at
Start: camera notes, where muse-ember-1.1 describes the camera and each change goes into the conversation as a
developer note, and a look_at_camera tool through server-side delegation with muse-ember-1.1 as the delegation
model. Follow AGENTS.md, and the guide at https://dev.meta.ai/docs/muse-realtime-voice for anything it doesn't cover.
```

To change this relay instead, ask for the change and have the agent run `python check.py` afterwards, for example:
"Port relay.py to a Node.js server using the ws package, keep the page and both modes, and follow AGENTS.md."

## Two ways to see

The recipe shows two ways to add vision to a voice conversation, and you pick one at Start:

| | Camera notes | Look tool |
|---|---|---|
| Delegation | None: the relay adds notes to the conversation | **Server-side delegation**, with Muse Ember as the delegation model |
| How it works | Muse Ember describes the camera continuously, and each change goes into the conversation as a developer note | The voice model hands questions about the camera to a delegation model, which calls a `look_at_camera` tool; the relay answers by having Muse Ember describe one fresh frame |
| What the voice model knows | The latest description, a moment old | Nothing until the tool runs, then an answer about that moment |
| Time to the answer | Quicker: the description is already in the conversation | Slower: a few more seconds for the tool, after a short "I'll check" |
| Vision requests | A steady stream while the camera is on, though only changes are sent | One per question |
| Use it for | Assistants that should notice things unprompted | Occasional "what am I holding?" questions |

### What delegation means here

The voice model is built for fast, natural conversation. When a request needs a tool or more thought, it can hand the
job to a second model, the **delegation model**, and keep talking while that model works: "Let me take a look." It's
like a receptionist who passes a question to a colleague and tells you they're checking.

There are two kinds. In **server-side delegation**, which the look tool uses, the delegation model is a Muse model
that Meta runs for you: you choose it (`muse-ember-1.1` here) and give it tools, and your relay only runs the tools it
asks for. In **client-side delegation**, which this recipe doesn't use, the hand-off comes to your own code, and your
own agent does the work. See [Delegate to a Muse model](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation) and
[Delegate to your agent](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation).

## Why a relay

The handshake that opens a session carries your Model API key, so whatever opens the WebSocket holds your key ([Decide
who holds the key](https://dev.meta.ai/docs/muse-realtime-voice#who-holds-the-key)). On your own computer, that can be
your own script. But as soon as you serve a page anywhere other than `localhost`, other people can open it. If the
page opened the session itself, the key would have to be embedded in it, and anyone who loaded the page could read the
key and use it, with their usage billed to you. So their browsers connect to your server, and only your server
connects to Muse Realtime Voice:

```
browser  ── mic audio, camera frames ────────────▶  relay.py  ── handshake + events ──▶  Muse Realtime Voice
         ◀──── reply audio, transcripts ────────────            ◀─────────────────────────
                                                        │
                                                        └── frames ──▶ Muse Ember (vision.py)
```

The relay also decides what reaches the session: it writes the instructions and the tools itself, and accepts only
microphone audio from the browser, rebuilding each event, so a visitor can't rewrite what the model is told. The browser doesn't see the settings either: the relay tells it only that the session has started.

The same goes for the relay itself: as written, it lets in anyone who can reach it, and they talk to the model on your
key. It listens on this machine only, and accepts WebSocket connections only from its own page, by checking the
`Origin` header. Listening on `localhost` alone isn't enough, because a browser lets any site open a WebSocket to
`localhost`: without the check, another site open in your browser could use the relay. Add your own sign-in before you
serve it anywhere else: see [From demo to production](#from-demo-to-production) and
[Build a relay](https://dev.meta.ai/docs/muse-realtime-voice#relay).

## Run it

```bash
cd 10_muse_realtime_voice/01_voice_relay_with_vision
pip install -r requirements.txt
export MODEL_API_KEY="<your Model API key>"
python relay.py
```

Open http://localhost:8080, then:

1. Click **Start with camera notes** or **Start with the look tool**, and allow the microphone.
2. Click **Turn camera on**, and allow the camera.
3. Hold something up and ask about it: "What am I holding?"

The conversation shows what happens behind the scenes: developer notes from the camera, and the delegation model's
tool calls with the frame the tool took. Use headphones, or a browser with echo cancellation (the page asks for it),
so the assistant doesn't hear itself.

To check the relay without a microphone or camera, run this in a second terminal while the relay is running:

```bash
python check.py
```

It plays the browser with [`assets/test_frame.jpg`](assets/test_frame.jpg), a webcam frame of a hand holding up a
rubber duck (generated with Muse Image), and the microphone with [`assets/question.wav`](assets/question.wav), a
recorded "What am I holding up to the camera?". It runs both modes and checks the spoken answer. From
one of our runs (the wording and timings vary from run to run):

```
== notes
  0.7s  session created
  2.4s  camera note: A hand holds up a small yellow rubber duck with an orange beak in the foreground. ...
  2.4s  playing question.wav
  5.4s  heard: What am I holding up to the camera?
 10.0s  assistant: You're holding up a little yellow rubber duck with an orange beak. It's pretty cute!
PASS

== look
  1.1s  session created
  1.1s  playing question.wav
  3.4s  heard: What am I holding up to the camera?
  5.3s  tool call: look_at_camera({"question":"What am I holding up to the camera?"})
  5.9s  assistant: Let me take a look at what you're holding.
  6.8s  tool output: You're holding up a small yellow rubber duck with an orange beak.
 11.8s  assistant: You're holding up a little yellow rubber duck with an orange beak.
PASS
```

## How it works

### 1. Open the session

When the page connects, the relay opens its own WebSocket to `wss://api.meta.ai/v1/voice/realtime` and sends the
handshake as the first frame. The key goes in `authorization.access_token` on its own, with no `Bearer ` prefix:

```python
{
    "model": "muse-realtime-voice-1.0",
    "authorization": {"access_token": os.environ["MODEL_API_KEY"]},
    "session": {
        "instructions": "You are a friendly voice assistant. ...",
        "audio": {
            "input": {
                "format": {"type": "audio/pcm", "rate": 24000},
                "turn_detection": {
                    "create_response": True,
                    "vad_settings": {"type": "native_vad", "endpointing_delay_ms": 600},
                },
            },
            "output": {"format": {"type": "audio/pcm", "rate": 24000}},
        },
    },
}
```

See [Configure the session](https://dev.meta.ai/docs/muse-realtime-voice#session) for every setting. Every frame after that is an envelope with the event
under `message`:
`{"event_id": "...", "type": "input_audio_buffer.append", "message": {"type": "input_audio_buffer.append", "audio": "..."}}`.

### 2. Stream audio both ways

Audio is 16-bit mono PCM at 24 kHz in both directions. The page runs its `AudioContext` at 24 kHz, so an
AudioWorklet ([`static/mic-worklet.js`](static/mic-worklet.js)) only converts samples to 16-bit and sends 40 ms
chunks, and reply audio plays back without resampling. With turn detection on, the server decides when you've
finished speaking and replies on its own.

When you talk over a reply, the server sends `input_audio_buffer.speech_started` and stops the reply. The page also
stops the audio it has already buffered, and drops reply audio until the next `response.created`
([Handle interruptions](https://dev.meta.ai/docs/muse-realtime-voice#interruptions)).

### 3. Test with a recording

Muse Realtime Voice takes speech, not typed messages, so `check.py` tests with a recording,
[`assets/question.wav`](assets/question.wav). It streams the file the way the page streams the microphone: 40 ms
`input_audio_buffer.append` chunks in real time, then silence, so the model's turn detection ends the turn.

[`make_test_audio.py`](make_test_audio.py) made the recording, and makes others. It asks Muse Realtime Voice to say
your line word for word, checks the transcript, and saves the reply as a 24 kHz, mono, 16-bit WAV file, the format the
API takes as input. The other recipes in this section make their test recordings with it too:

```bash
python make_test_audio.py "What's on the shelf behind me?" assets/shelf.wav
```

### 4. Camera notes

The page sends a 512-pixel JPEG to the relay, and the relay asks Muse Ember to describe it
([`vision.py`](vision.py)). When the description comes back, the page sends the next frame, so vision runs as fast as
Muse Ember answers. Muse Ember describes objects, readable text and the setting, and is told not to describe people's
faces, expressions or identity.

From the second frame on, Muse Ember sees the previous frame and its description too, and replies `NO_CHANGE` unless
something that matters has changed. Only changes go to the voice model, as a developer instruction:

```python
{
    "type": "instruction",
    "role": "developer",
    "content": [{"type": "input_text", "text": "Camera: A hand holds up a duck ..."}],
}
```

The model uses developer notes from its next turn, without replying to them. The session instructions tell it what
the notes are and not to mention them. See [Add context mid-conversation](https://dev.meta.ai/docs/muse-realtime-voice#add-context).

### 5. The look tool: server-side delegation

In look mode, the handshake also sets up server-side delegation. The voice model hands requests it can't answer to the
delegation model, here Muse Ember running on Meta's side, which can call tools your relay runs:

```python
"delegation": {
    "type": "RESPONSES",
    "responses": {"model": "muse-ember-1.1", "instructions": "You see through the user's camera ...",
                  "reasoning": {"effort": "low"}, "tools": [LOOK_TOOL]},
},
```

With server-side delegation, the server tells the voice model what to hand over, based on your `tools` list, so you
don't set `delegation_instructions`. Say in each tool's description when it's needed: `look_at_camera`'s covers any
question about what the user sees, holds or has around them. Then, for a question about the camera:

1. The voice model says it's on it and delegates (`conversation.delegation.created`).
2. The delegation model calls the tool: `delegation.tool_call` with `look_at_camera` and a question.
3. The relay asks the page for a fresh frame, has Muse Ember answer the question about it, and sends the answer back
   as `delegation.item.create`. Tool outputs are text, wrapped as `{"type": "text", "value": "..."}`. When a step
   has several calls, the relay sends the outputs in the order the calls arrived, even if a later one finishes
   first: the server matches outputs to calls by that order.
4. The delegation model pauses for its tool outputs with a `delegation.response.done` that has no `output_text`.
   Once it has paused and every output is in, the relay sends `delegation.response.create`. A delegation that ends
   as `cancelled`, `superseded` or `failed` is over, and the relay forgets its calls.
5. The delegation model answers, and the voice model speaks the answer.

Tool outputs can't contain images, which is why the relay sends Muse Ember's words about the frame rather than the
frame itself. [Delegate to a Muse model](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation) covers the whole flow. Tool traffic stays on the server: the relay keeps `delegation.*` events from the browser.

## From demo to production

The relay is written for one person trying it on their own computer. Before other people use it, change these:

- **Sign-in.** `authenticate()` in `relay.py` lets everyone in as one user. Check your own session cookie or token
  there, and refuse anyone else.
- **Origin.** Accept WebSocket connections only from your own site, so other sites can't open a session in a
  signed-in user's browser. Change `origins` in `main()` to your site's address, such as `https://example.com`.
- **Limits.** The relay allows two sessions per user. Each session holds a voice connection and, in camera-notes
  mode, sends vision requests continuously while the camera is on, so cap sessions per user and in total to fit your
  rate limits.
- **Instructions and tools stay on the server.** Don't let the browser choose them.
- **Logging.** Log events without the audio in them.
- **HTTPS.** Serve the page over HTTPS in production; the page then connects with `wss://`, and browsers allow the
  camera and microphone only on secure pages (or localhost).

## Files

| File | What it does |
|---|---|
| `relay.py` | The relay: serves the page, opens a voice session per visitor, filters events, writes camera notes and answers the look tool |
| `vision.py` | Muse Ember calls through the OpenAI SDK: describe a frame, or answer a question about one |
| `static/index.html`, `static/app.js` | The page: microphone, playback, camera and the conversation view |
| `static/mic-worklet.js` | Converts microphone audio to 16-bit PCM chunks |
| `check.py` | Checks a running relay end to end with a test frame and a recorded question |
| `make_test_audio.py` | Makes a test recording: Muse Realtime Voice says your line, saved as a WAV file |
| `assets/question.wav` | The recorded question `check.py` plays, made with `make_test_audio.py` |
| `AGENTS.md` | Protocol rules for changing or porting the relay with a coding agent |

## Troubleshooting

- **An error straight after Start, then "Disconnected".** The handshake was refused, and the error says why. Check
  `MODEL_API_KEY`, and that your key can use `muse-realtime-voice-1.0` and, for the look tool, `muse-ember-1.1`.
- **The assistant answers itself.** It's hearing its own voice through the speakers. Use headphones, or a browser
  with echo cancellation.
- **The camera turns itself off with a vision error.** Muse Ember couldn't describe the frame: check that your key
  can use `muse-ember-1.1`. Camera notes need it too, through `vision.py`.
- **The look tool says the camera is off.** Turn the camera on before asking: the tool takes a frame only when the
  model asks.
- **The camera or microphone doesn't start.** Browsers allow them only on `https://` pages or `localhost`.
