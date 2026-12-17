# AGENTS.md: voice front end for a coding agent

Context for building, changing or porting this app (`voice_coding_agent.py`): a terminal client that puts Muse Realtime
Voice in front of Muse Code through client-side delegation. These are the rules that prevent bugs you can't see from
the code. Follow them, and choose your own implementation for everything else. The full reference is the
[Muse Realtime Voice guide](https://dev.meta.ai/docs/muse-realtime-voice); each section below links to the part that
covers it.

## Connection

See [How a session works](https://dev.meta.ai/docs/muse-realtime-voice#how-it-works) and
[Configure the session](https://dev.meta.ai/docs/muse-realtime-voice#session).

- Endpoint `wss://api.meta.ai/v1/voice/realtime`, model `muse-realtime-voice-1.0`.
- The first frame is the handshake: `{"model", "authorization": {"access_token": <key>}, "session"}`. The key goes in
  bare, with no `Bearer ` prefix. Send it within 30 seconds of connecting.
- Every frame after the handshake is an envelope: `{"event_id", "type", "message": {"type", ...fields}}`. Read the
  event from `message`, and send the same shape.
- The app holds the key, so it's for one person on their own machine
  ([Decide who holds the key](https://dev.meta.ai/docs/muse-realtime-voice#who-holds-the-key)).

## Audio

- 16-bit mono PCM at 24 kHz both ways, base64 in `input_audio_buffer.append` and `response.output_audio.delta`. Send
  40 ms chunks as they're recorded.
- Keep audio flowing for the whole session. With a recorded request (`--audio`) and no microphone, send the recording
  in real time, then silence, so the session doesn't close as idle while a long task runs. The API doesn't take
  typed user messages.
- A terminal app has no echo cancellation: use headphones, or mute the microphone while reply audio plays.
- Barge-in: on `input_audio_buffer.speech_started`, clear local playback and drop reply audio until the next
  `response.created` ([Handle interruptions](https://dev.meta.ai/docs/muse-realtime-voice#interruptions)).

## Client-side delegation

Delegation lets the voice model hand a request it can't do in conversation to someone else and keep talking. This app
uses **client-side** delegation (`"type": "CLIENT"`): the hand-off comes to the app, and the app's own agent, Muse Code,
does the work. It does not use server-side delegation (`"type": "RESPONSES"`), where the delegation model is a Muse
model the API runs ([Delegate to a Muse model](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation)).
See [Delegate to your agent](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation).

- Set `session.delegation = {"type": "CLIENT"}` and `session.delegation_instructions`. Start with a
  `## Delegated Backend Capabilities` section listing what the agent can do, then add when to hand over, that
  "Agent:" notes report progress, and not to delegate requests to stop. With client-side delegation, the model
  doesn't delegate at all without `delegation_instructions`
  ([Tell the model what to delegate](https://dev.meta.ai/docs/muse-realtime-voice#what-to-delegate)).
- `conversation.delegation.created` carries only a `delegation_id`. Take the request from the conversation: keep a
  transcript of user and assistant turns (`conversation.item.input_audio_transcription.completed`,
  `response.output_audio_transcript.done`) and pass the last few turns to the agent.
- Join `conversation.item.input_audio_transcription.delta` events for the current user turn, starting afresh on
  `input_audio_buffer.speech_started`: the final `.completed` transcript can arrive after the hand-off, and then the
  last completed turn is the previous one.
- Answer with `conversation.item.create`: `{"type": "commentary", "role": "delegation_output", "delegation_id",
  "content": [{"type": "input_text", "text": <result>}]}`, then `response.create`. Both may be sent while the model is
  still talking; the reply with the result follows
  ([Hand over and answer](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation-flow)).
- Every hand-off needs an answer, even when nothing runs: a declined approval, a missing agent, or a busy agent ("still
  working on the last request") all go back as `delegation_output`.
- Make the result easy to speak: plain sentences, no markdown or file links. Text items over 1,024 tokens are
  rejected, and then the user hears nothing, so cut the result (and the progress notes) to fit at the
  point of sending.
- Treat `delegation_id` as opaque.

## Approval by voice

- Before running the agent, add a developer instruction asking the model to confirm the task with the user in one
  short question, then send `response.create` so it asks now. A `response.create` sent while a reply is running
  waits for it to finish; after a reply, one with nothing new in the conversation is rejected, so always add the
  item first.
- Count only an answer the user gives after the question has been asked: a turn that starts after the question's
  `response.done`, or the turn that cut the question off. Accept only a short answer (a few words) with yes or no
  words, checking "no" first. Otherwise a late transcript of the request itself ("Okay, can you fix the tests?") or
  the question heard back through the speakers ("Should I go ahead?") reads as yes.
- Offer the terminal as a fallback (`y`/`n`), show the request prominently while waiting, and treat no answer within
  a minute as no.
- Tell the model in `delegation_instructions` not to delegate the user's yes or no. It still may: if a hand-off
  arrives and the last user turn is the approval answer, acknowledge it ("The coding agent is starting now.") rather
  than treating it as a new task.
- A declined task still needs a `delegation_output`.

## Progress and stopping

- Report progress as developer `instruction` items ("Agent: read shopping.py; edited shopping.py (+3 -3)") without
  `response.create`, batching the steps since the last note, at most every few seconds. Include what the agent says
  between steps, and start each task with no notes left over from the last one. Say what the notes are in `delegation_instructions`, or the model reads them out
  ([Add context mid-conversation](https://dev.meta.ai/docs/muse-realtime-voice#add-context)).
- For spoken updates, send a developer instruction asking for one sentence on the latest step, with
  `response.create`. Space them out (20 seconds here), and skip them while a reply is running or the user is speaking
  (between `input_audio_buffer.speech_started` and the transcript): a stale update is worse than none.
- Ask the agent for a report worth speaking: what it found, what it changed and why, and the test result. Add the
  app's own record of changed files (from `edit_facts`) to the `delegation_output`, so the voice model has facts even
  when the agent is terse. Send file names only: line counts summed across edits don't match `git diff`.
- Catch "stop", "cancel" and "stop that" in the user's transcript while the agent runs, and end the run in the app:
  the agent's process group, so commands it started end too.
  The voice model may otherwise hand "stop" over as a new task. If a hand-off arrives with nothing running and the
  last user turn was a stop, answer that nothing is running.

## Running Muse Code headless

See [Muse Code](https://dev.meta.ai/docs/muse-code), [launch flags](https://dev.meta.ai/docs/muse-code/configuration#flags),
[permissions](https://dev.meta.ai/docs/muse-code/permissions) and
[API keys](https://dev.meta.ai/docs/muse-code/auth#api-keys).

- Run `muse exec --json --workspace <project> --prompt-file <file> --disable-approval --max-model-steps <n>`, with
  `cwd` set to the project ([headless use](https://dev.meta.ai/docs/muse-code/extending#headless)). A headless run has
  no one to answer approval prompts, so pick the policy up front: `--disable-approval` skips prompts while Muse
  Code's OS sandbox stays on, so the agent writes only inside the project and a temp folder. Never use `--yolo`.
- Refuse a home folder or the root of the disk as the project: the agent can change anything inside it.
- Put the prompt in a file (`--prompt-file`) so quoting can't break it. Ask the agent to say what it's about to do
  before each step, and for a short spoken report at the end.
- Muse Code authenticates with `META_API_KEY`, a stored key or `muse login`. An API key takes priority over a sign-in,
  so only set `META_API_KEY` when Muse Code isn't signed in.
- Parse stdout as JSON lines and read `payload_type`. These are the events `muse exec --json` emits today. They
  aren't a documented contract, so pin your Muse Code version, or use the
  [Muse Code SDK](https://dev.meta.ai/docs/muse-code#sdk) for a stable protocol:
  - `tool.result`: one step. `payload.correlation_facts.tool_name` and `.outcome` say what ran and whether it worked;
    `payload.edit_facts` has `path`, `added` and `removed` for edits.
  - `run.output.delta`: the agent's text as it streams. Text before a tool call is the agent thinking aloud, so keep
    only what comes after the last `tool.result` as the answer.
  - `run.terminal.*`: the end, with `payload.terminal` (`completed` on success) and the full text.
- A zero exit code means the turn finished, not that the work is right. Check the result yourself where you can.
- Start Muse Code in its own process group (`start_new_session=True`), and stop a run by sending the group SIGTERM,
  then SIGKILL a few seconds later. A command the agent started can hold stdout open after Muse Code exits, so don't
  wait on the pipe after a stop. Files may already have changed, so say so.

## Checking a change

Run `python check.py`. It copies `sample_project/` to a temporary folder, plays a recorded request to fix its failing
tests (`assets/request.wav`; make others with `make_test_audio.py` from recipe 01),
and runs the tests itself after the agent finishes.
