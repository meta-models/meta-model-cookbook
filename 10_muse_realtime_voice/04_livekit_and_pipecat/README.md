# Muse Realtime Voice with LiveKit and Pipecat

|  |  |
|---|---|
| **Section** | [Muse Realtime Voice](https://dev.meta.ai/docs/cookbook/muse-realtime-voice) |
| **Docs** | [Muse Realtime Voice guide](https://dev.meta.ai/docs/muse-realtime-voice) · [Delegate to a Muse model](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation) · [Delegate to your agent](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation) |
| **Time to complete** | ~20 min |
| **Model** | `muse-realtime-voice-1.0`, with a Muse model for delegated requests |
| **Language** | Python |
| **Harness** | [LiveKit Agents](https://docs.livekit.io/agents/) or [Pipecat](https://docs.pipecat.ai/) |
| **Prerequisites** | Python 3.10+ for LiveKit or 3.11+ for Pipecat, a `MODEL_API_KEY` with access to the models you use, and a microphone |

Build a weather assistant with [LiveKit Agents](#livekit-agents) or [Pipecat](#pipecat). Muse Realtime Voice greets you and speaks the answers. Ask about Paris, London or Tokyo. The examples use sample weather data so you can try them without a weather API key.

Start with server-side delegation, where a Muse model calls your weather tool through the Responses API. Then switch to client-side delegation to handle requests in your own agent. LiveKit calls a function you write. Pipecat sends the conversation to a worker you run.

## Why use a voice agent framework

Keep your Model API key on your server. The key goes in the first message of the WebSocket session, so a browser or mobile app connects to your agent instead of opening that session directly.

```text
Browser or app ──WebRTC──> Your agent server ──WebSocket──> Muse Realtime Voice
                            LiveKit or Pipecat               wss://api.meta.ai/v1/voice/realtime
                            Holds your key and runs tools
```

The framework streams audio in both directions and handles interruptions. Muse Realtime Voice detects turns and speaks replies, so you don't need separate transcription and speech synthesis services. To build the relay yourself, see the [other recipes in this section](../).

## What you'll build

Each example stands alone. Run the commands from `10_muse_realtime_voice/04_livekit_and_pipecat` in your cookbook checkout. Use a separate virtual environment for each framework.

| Files | Framework | How you talk to it |
|---|---|---|
| [`livekit_agent.py`](livekit_agent.py), [`requirements-livekit.txt`](requirements-livekit.txt) | LiveKit Agents: `RealtimeModel` in an `AgentSession`, and one `@function_tool` | Your computer's microphone (`console`), or a LiveKit room from a browser or app (`dev`) |
| [`pipecat_bot.py`](pipecat_bot.py), [`requirements-pipecat.txt`](requirements-pipecat.txt) | Pipecat: `MetaRealtimeLLMService` in a pipeline with `LLMContextAggregatorPair` | A browser page served by Pipecat's development runner, over WebRTC |

This conversation is from a live run of the LiveKit example in a LiveKit room, with server-side delegation:

```text
Agent: Hey there, nice to hear from you. Want me to check the weather for you?
User:  What's the weather in Paris right now?
Agent: Looking into the weather in Paris.
       (the Muse model calls get_weather(city="Paris"); your code returns "Paris: 18 degrees Celsius and sunny")
Agent: It's eighteen degrees and sunny in Paris right now.
```

## Prerequisites

- **Model access**: use a Model API key with access to Muse Realtime Voice and Muse Ember 1.1 (`muse-ember-1.1`). Both examples use Muse Ember 1.1 as the reasoning model for server-side delegation. The Pipecat example also uses it for client-side delegation.
- **LiveKit**: use Python 3.10 or later. For `console` mode, use a microphone and speakers. For `dev` mode, use a [LiveKit Cloud](https://cloud.livekit.io/) project or a local `livekit-server --dev`.
- **Pipecat**: use Python 3.11 or later and a browser with a microphone.

## LiveKit Agents

### Install the LiveKit integration

Clone [LiveKit Agents](https://github.com/livekit/agents) into `livekit-agents-src` inside this recipe's directory (the `.gitignore` keeps it out of git). The checkout must include `livekit-plugins/livekit-plugins-meta/livekit/plugins/meta/realtime/realtime_model.py`. The requirements file installs the agent framework and the Meta plugin from the same checkout. The plugin needs the framework to keep tool calls open until your function returns a result.

```bash
GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 https://github.com/livekit/agents.git livekit-agents-src
python3 -m venv .venv-livekit
source .venv-livekit/bin/activate
python -m pip install -r requirements-livekit.txt
export MODEL_API_KEY="<your Model API key>"
```

### Run the LiveKit agent

Talk to the agent through your computer's microphone and speakers. This needs no LiveKit server:

```bash
python livekit_agent.py console
```

On Linux, `console` mode needs the PortAudio library. Install it first, for example with `sudo apt install libportaudio2`.

To serve browser and mobile users, run the agent in `dev` mode against a LiveKit project:

```bash
export LIVEKIT_URL="wss://<your-project>.livekit.cloud"
export LIVEKIT_API_KEY="<key>"
export LIVEKIT_API_SECRET="<secret>"
python livekit_agent.py dev
```

Then open the [LiveKit Agents Playground](https://agents-playground.livekit.io/), connect to your project and start talking. The agent joins the room and greets you.

To have your own function answer instead of the Muse model, set `CLIENT_DELEGATION=1`:

```bash
CLIENT_DELEGATION=1 python livekit_agent.py console
```

### How the LiveKit agent works

`RealtimeModel` takes the place of the speech-to-text, language model and text-to-speech plugins in an `AgentSession`. The voice model detects turns itself:

```python
from livekit.plugins.meta.realtime import RealtimeModel

session = AgentSession(llm=RealtimeModel(voice="rain", responses_model="muse-ember-1.1"))
await session.start(agent=create_agent(), room=ctx.room)
```

`VoiceAgent.on_enter` calls `self.session.generate_reply(instructions=GREETING)` to greet you. LiveKit sends that instruction as a developer message. The plugin reads `MODEL_API_KEY` first, then `META_API_KEY`, unless you pass `api_key` directly.

The plugin's default, `delegation="auto"`, selects the mode from the agent's tools:

- **Server-side**: `ServerSideAgent` exposes `get_weather` as a `@function_tool`. A Muse model chooses the city and calls the tool. LiveKit runs the function, and the voice model speaks the answer.
- **Client-side**: `ClientSideAgent` exposes a single function named `delegate`. LiveKit passes the user's latest transcript as `request`. The function looks for a city in that text and returns the sample weather directly.

## Pipecat

### Install the Pipecat integration

Clone [Pipecat](https://github.com/pipecat-ai/pipecat) into `pipecat-src` inside this recipe's directory (the `.gitignore` keeps it out of git). The checkout must include `src/pipecat/services/meta/realtime/llm.py`. The requirements file installs Pipecat with the Meta, OpenAI, WebRTC and runner extras. The OpenAI-compatible client connects to Meta Model API with the same key as the voice session.

```bash
git clone --depth 1 https://github.com/pipecat-ai/pipecat.git pipecat-src
python3.11 -m venv .venv-pipecat
source .venv-pipecat/bin/activate
python -m pip install -r requirements-pipecat.txt
export MODEL_API_KEY="<your Model API key>"
```

Pipecat's own examples use `META_API_KEY`. If you've already set it, run `export MODEL_API_KEY="$META_API_KEY"` instead. This recipe passes the key explicitly as `api_key`.

### Run the Pipecat bot

```bash
python pipecat_bot.py -t webrtc
```

Open `http://localhost:7860/client` in a browser, click **Connect**, allow the microphone and wait for the greeting. Ask “What's the weather in Paris?” The sample tool returns 18 degrees Celsius and sunny. The terminal logs both sides of the conversation.

Stop the bot with Ctrl+C. To run the weather tool in a Pipecat worker, restart the bot and reconnect:

```bash
CLIENT_DELEGATION=1 python pipecat_bot.py -t webrtc
```

Ask about Paris, then ask “And London?” The worker receives the transcript since the previous delegation and keeps its own conversation context. The London sample is 12 degrees Celsius and raining.

### How the Pipecat bot works

`create_llm_and_context()` puts the weather function in the context of the model that calls it. By default, the voice service sends the function definition to the hosted backend:

```python
delegation = MetaRealtimeLLMService.ResponsesDelegation(
    model=MODEL, instructions=BACKEND_INSTRUCTIONS
)
context = LLMContext(messages=messages, tools=[get_weather])
```

With `CLIENT_DELEGATION=1`, a `BackendLLMWorker` runs the tool instead. The worker uses `OpenAILLMService` with `base_url="https://api.meta.ai/v1"` to call Muse Ember through the Chat Completions API. Its own `LLMContext` holds `get_weather`. The voice context holds the greeting and no tools:

```python
delegation = MetaRealtimeLLMService.ClientDelegation(backend=backend)
context = LLMContext(messages=messages)
```

Pass `delegation` directly to `MetaRealtimeLLMService`. For client-side delegation, describe the worker's tools in `Settings.delegation_instructions` so the voice model knows when to ask the worker for help. `WorkerRunner` runs the pipeline and its child worker.

When the client connects, the bot queues `LLMRunFrame()`. The first context frame opens the session. Pipecat drops audio that arrives before that frame. The bot speaks first because the context ends with a developer message. To let the user speak first, start with an empty message list.

## Server-side or client-side delegation

Use [server-side delegation](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation) when you want a Muse model to choose which functions to call. Use [client-side delegation](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation) when you want to control how your agent handles a request.

`CLIENT_DELEGATION` is a switch in these scripts. Each framework selects the backend differently:

| Mode | LiveKit Agents | Pipecat |
|---|---|---|
| Server-side | `delegation="responses"`, or `"auto"` with `get_weather` | `delegation=MetaRealtimeLLMService.ResponsesDelegation(...)` |
| Client-side | A single `delegate` function with `"auto"`, or `delegation="client"` with that function | `delegation=MetaRealtimeLLMService.ClientDelegation(backend=backend)` |
| No delegation | `delegation=None` | `delegation=None` |
| Argument omitted | `"auto"`: a sole `delegate` function selects client-side delegation. Other functions or web search select server-side delegation. With neither, delegation is off. | Functions in the voice context enable server-side delegation, regardless of their names. Without functions, delegation is off. |

We bill your team for [connected session time](https://dev.meta.ai/docs/muse-realtime-voice#pricing), including silence. Server-side delegation adds Responses API usage. In client mode, the LiveKit example uses a local lookup. The Pipecat worker makes separate Chat Completions calls on your key.

## What the integrations handle for you

- **Audio**: both frameworks stream audio at 24 kHz to Muse Realtime Voice. They send silence when input pauses, so end the session when the call ends.
- **History**: a change to the session's instructions or tools can open a new session with recent turns as history. A restored request can't trigger delegation. Ask the question again to run the tool.
- **Interruptions**: the server stops and trims the spoken reply when you start talking. In Pipecat, a client worker can continue to work on a delegated request.

## Switching between LiveKit and Pipecat

Keep your weather lookup and change how you expose it to the framework. In LiveKit, decorate the agent method with `@function_tool` and return the result. In Pipecat, add `get_weather` to the appropriate `LLMContext` and send the result with `await params.result_callback(...)`.

## Settings

In LiveKit, pass these options to `RealtimeModel`. In Pipecat, pass `turn_detection` and `delegation` to the `MetaRealtimeLLMService` constructor. Use `MetaRealtimeLLMService.Settings` for the voice and `MetaRealtimeLLMService.ResponsesDelegation` for the hosted backend.

| What to set | LiveKit Agents | Pipecat |
|---|---|---|
| [Voice](https://dev.meta.ai/docs/muse-realtime-voice#voices) | `voice="rain"` | `Settings(voice="rain")` |
| Turn detection | `turn_detection="native_vad"` by default | `turn_detection="native_vad"` by default. For `"manual_endpointing"`, add a voice activity detector to the user aggregator. |
| Silence before a turn ends | `endpointing_delay_ms`: 200, 400, 600, 800 or 1000 | `Settings(endpointing_delay_ms=...)`, with the same values |
| Reasoning model | `responses_model="muse-ember-1.1"` | `ResponsesDelegation(model="muse-ember-1.1")` |
| Reasoning effort | `reasoning_effort="low"` | `ResponsesDelegation(reasoning_effort="low")` |
| Web search | `web_search=True` or `meta.realtime.WebSearch()` in the agent's tools | `ResponsesDelegation(web_search=True)` |
| When to delegate | `delegation_instructions` | `Settings(delegation_instructions=...)` |

## Gotchas

- **Keep `delegate` alone in LiveKit**: if you add another function in automatic mode, LiveKit selects server-side delegation. In Pipecat, naming a function `delegate` doesn't switch modes.
- **Keep text short**: each conversation item is limited to 1,024 tokens of text, and delegation instructions to 4,096 tokens. Keep `delegate` results, developer instructions and tool descriptions short. Token-dense text, such as JSON or code, reaches the limit sooner.
- **Use speech for user turns**: a typed user message that requests a reply produces an error. Use developer messages to give instructions to the voice model.
- **Report a session issue**: LiveKit logs a new `lk_` session ID at debug level for each direct connection. In Pipecat, you can set `url` with a unique `session_id` query parameter. Never include user data in a session ID.

## Troubleshooting

| Symptom | What to check |
|---|---|
| `ImportError` for `RealtimeModel` or `MetaRealtimeLLMService` | Check that the source checkout includes the realtime module and that you activated the right environment. For LiveKit, install the core and plugin from the same checkout. |
| The voice session or reasoning model is unavailable | Check your team's access to both models and the key you set in `MODEL_API_KEY`. |
| No greeting in Pipecat | Check that you queued `LLMRunFrame()` after the client connected and that the context ends with the greeting instruction. |
| Pipecat calls a hosted model instead of your worker | Pass `ClientDelegation(backend=backend)` to the voice service. Keep the weather tool in the worker's context. |
| The agent speaks in a different voice from the one you set | The voice ID isn't in the [voice list](https://dev.meta.ai/docs/muse-realtime-voice#voices), so the server uses the default voice, `jade`. `session.created` reports the voice in use. |
| The session closes with code 1013 after a `rate_limit_error` | Your key hit its rate limit. Wait, then reconnect. |
| The voice model answers without using a tool | Describe the tool in its docstring. For Pipecat client delegation, include it in `Settings.delegation_instructions`. |

## Next steps

- See the other recipes in [this section](../) for apps that work with the protocol directly, in both delegation modes.
- Replace the sample weather data with a real service or connect your own agent.
