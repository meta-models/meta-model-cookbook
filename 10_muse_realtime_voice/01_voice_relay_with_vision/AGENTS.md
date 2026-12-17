# AGENTS.md: Muse Realtime Voice relay

Context for building, changing or porting this relay (`relay.py`, `vision.py`, `static/`): a WebSocket server between a
browser and Muse Realtime Voice that gives the voice model a camera through Muse Ember. These are the rules that prevent
bugs you can't see from the code. Follow them, and choose your own implementation for everything else. The full
reference is the [Muse Realtime Voice guide](https://dev.meta.ai/docs/muse-realtime-voice); each section below links to
the part that covers it.

## Connection

See [How a session works](https://dev.meta.ai/docs/muse-realtime-voice#how-it-works) and
[Configure the session](https://dev.meta.ai/docs/muse-realtime-voice#session).

- Endpoint `wss://api.meta.ai/v1/voice/realtime`, model `muse-realtime-voice-1.0`.
- The first frame on the socket is the handshake: `{"model", "authorization": {"access_token": <key>}, "session"}`.
  The key goes in bare, with no `Bearer ` prefix. Browsers can't set headers on a WebSocket, which is why it's in the
  JSON. Send the handshake within 30 seconds of connecting.
- Every frame after the handshake is an envelope: `{"event_id", "type", "message": {"type", ...fields}}`. Read the
  event from `message`, and send the same shape. See
  [Read the events](https://dev.meta.ai/docs/muse-realtime-voice#events).

## Who holds the key

See [Decide who holds the key](https://dev.meta.ai/docs/muse-realtime-voice#who-holds-the-key) and
[Build a relay](https://dev.meta.ai/docs/muse-realtime-voice#relay).

- The key never reaches the browser. The browser connects to the relay, and the relay opens the session. A key in a
  page or an app can be read by anyone who loads it.
- Authenticate every connection to the relay with the app's own sign-in before opening a session, and cap sessions
  per user. An open relay lets anyone talk to the model on your key.
- Accept WebSocket connections only from your own site: check the `Origin` header. Browsers let any page open a
  WebSocket to any address, `localhost` included, so without the check another site open in the same browser can use
  the relay. Cap the size of a message from the browser too.

## Audio

- 16-bit mono PCM at 24 kHz both ways (`audio/pcm`, rate 24000), base64 in `input_audio_buffer.append` and
  `response.output_audio.delta`. Run the browser's `AudioContext` at 24 kHz so nothing resamples, and send 40 ms
  chunks as they're recorded.
- Send no audio before `session.created`. Audio recorded while the session opens would reach the API in one burst,
  and a session that receives audio much faster than real time is closed. The page waits for `session.created`, and
  the relay drops appends until it has seen it, since it can't trust the page.
- Ask the browser for echo cancellation, or the model hears itself through the speakers and answers itself.
- Barge-in: on `input_audio_buffer.speech_started`, stop local playback and drop reply audio until the next
  `response.created`. The server stops the reply; audio already buffered on the client is yours to stop. See
  [Handle interruptions](https://dev.meta.ai/docs/muse-realtime-voice#interruptions).

## Replies

See [Control turn-taking](https://dev.meta.ai/docs/muse-realtime-voice#turn-taking).

- With `turn_detection.create_response: true` the server replies to speech on its own
  ([Let the model detect turns](https://dev.meta.ai/docs/muse-realtime-voice#automatic-turns)). The API doesn't
  take typed user messages: the user's side is speech. To test without a microphone, stream a recording
  (`assets/question.wav`, made with `make_test_audio.py`) as `input_audio_buffer.append` chunks in real time, then
  silence, as `check.py` does.
- A `response.create` sent during a reply waits until that reply's `response.done`. After a reply, one with nothing
  new in the conversation is rejected, so always add the item first
  ([Decide when the model replies](https://dev.meta.ai/docs/muse-realtime-voice#manual-responses)).
- Text items over 1,024 tokens are rejected: trim camera notes and tool outputs before you send them. See
  [Stay within the limits](https://dev.meta.ai/docs/muse-realtime-voice#limits) for the rest, including the 60-minute
  session length.

## Developer notes (camera notes)

See [Add context mid-conversation](https://dev.meta.ai/docs/muse-realtime-voice#add-context).

- Add context with a developer `instruction` item: `{"type": "instruction", "role": "developer", "content":
  [{"type": "input_text", "text": "Camera: ..."}]}`. For context the model should use from its next turn without
  replying, don't send `response.create` after it.
- Say what the notes are in `session.instructions`, or the model may read them out or ignore them.
- Send a note only when the scene changes. `vision.describe` compares with the last described frame and returns
  `NO_CHANGE` otherwise; keep that, or the conversation fills with near-identical notes.

## Server-side delegation (the look tool)

Delegation lets the voice model hand a request it can't answer in conversation to a second model, the delegation
model, and keep talking while it works. This relay uses **server-side** delegation (`"type": "RESPONSES"`) in look
mode only: the delegation model is a Muse model the API runs, and the relay runs the one tool it calls. It does not use
client-side delegation (`"type": "CLIENT"`), where the hand-off goes to the app's own agent
([Delegate to your agent](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation)). Camera-notes mode uses no delegation at all.

See [Delegate to a Muse model](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation) and
[Tell the model what to delegate](https://dev.meta.ai/docs/muse-realtime-voice#what-to-delegate).

- Configure it in the handshake: `session.delegation = {"type": "RESPONSES", "responses": {"model", "instructions",
  "tools", "reasoning"}}`. Don't set `session.delegation_instructions`: with server-side delegation, the server tells
  the voice model what to hand over based on `responses.tools`, so say in each tool's description when it's needed.
- `responses.tools` takes function tools and `web_search` only. Other types fail the handshake.
- The delegation model runs on the same key, so the key needs access to `responses.model` (`muse-ember-1.1` here).
- Flow: `delegation.tool_call` (arguments as a JSON string) → you send `delegation.item.create` with
  `{"type": "function_call_output", "call_id", "output": {"type": "text", "value"}}` → the server acknowledges with
  `delegation.item.created`.
- When a step has several calls, send the outputs in the order the calls arrived, even if your tools finish in a
  different order. The server matches outputs to calls by arrival order, so a swap attaches an answer to the wrong
  call, with no error. Buffer finished outputs and send them in call order.
- Each step ends with `delegation.response.done`. With `output_text`, it's the final answer, which the voice model
  speaks. With a `status` of `cancelled`, `superseded` or `failed`, the delegation is over: forget its calls, and
  don't continue it. Otherwise, if the step called tools, the model is waiting for their outputs: once every call has
  its output, send `delegation.response.create` (no ID: the server finds the delegation from the `call_id`s). You
  can send the outputs before or after that event.
- Tool outputs must be text; images aren't accepted. That's why the relay has Muse Ember answer the question about the
  frame and returns its words.
- Keep `delegation.*` events off the browser: tool traffic stays on the server.

## What the browser may send

- Accept only `input_audio_buffer.append`, and rebuild it on the server with the audio only, rather than forwarding
  the browser's frame. Drop everything else, so a browser can't change the instructions, add developer notes or
  answer tool calls.
- Send the browser a bare `session.created`. The real one reports the session's settings, including the
  instructions and tools.
- Check frames: JPEG data URLs only, with a size cap.

## Vision calls

- Describe objects, text and the setting. Tell Muse Ember not to describe people's faces, expressions or identity.
- Muse Ember through the OpenAI SDK: base URL `https://api.meta.ai/v1`, key from `MODEL_API_KEY`, model
  `muse-ember-1.1`, `reasoning_effort="minimal"`, images as `image_url` parts with data URLs. Leave room in
  `max_completion_tokens` (1,000): a tight cap can return nothing. See [Muse Ember](https://dev.meta.ai/docs/muse-ember).

## Errors

See [Handle errors](https://dev.meta.ai/docs/muse-realtime-voice#errors). A refused handshake arrives as an `error`
event before the socket closes; pass it to the page so the user sees why.

## Checking a change

Run `python relay.py`, then `python check.py`. It plays the browser with `assets/test_frame.jpg` and
`assets/question.wav` and checks both modes
against the live API.
