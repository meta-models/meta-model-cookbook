# Talk to your coding agent: client-side delegation

|  |  |
|---|---|
| **Section** | [Muse Realtime Voice](https://dev.meta.ai/docs/cookbook/muse-realtime-voice) |
| **Docs** | [Muse Realtime Voice guide](https://dev.meta.ai/docs/muse-realtime-voice) · [Delegate to your agent](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation) · [Muse Code](https://dev.meta.ai/docs/muse-code) |
| **Time to complete** | ~15 min |
| **Models** | `muse-realtime-voice-1.0` for the conversation, and Muse Code's model for the coding work |
| **Language** | Python |
| **Prerequisites** | Python 3.11+, Git, [Muse Code](https://dev.meta.ai/docs/muse-code#install), a `MODEL_API_KEY`, and a microphone with headphones |

[![Talk to your coding agent: a spoken request, the hand-off to Muse Code, a question about progress, and the spoken result](assets/coding-agent-demo.jpg)](assets/coding-agent-demo.mp4)

**[Watch the 55-second demo, with sound](assets/coding-agent-demo.mp4)**, recorded in real time.

Ask your coding agent for things out loud. "The tests are failing, can you find out why and fix them?" The voice model
hands the request to [Muse Code](https://dev.meta.ai/docs/muse-code), running headless in your project, and keeps the
conversation going while it works. You can ask how it's going, or tell it to stop, and when it's done you hear what it
changed.

## Build it with a coding agent

You can run the code here as it is, or have a coding agent build your own version. [`AGENTS.md`](AGENTS.md) lists the
rules this app depends on, with links to the [Muse Realtime Voice guide](https://dev.meta.ai/docs/muse-realtime-voice):
the handshake, how client-side delegation hands over and answers, progress notes, stopping, and running Muse Code
headless. Agents that read `AGENTS.md`, such as OpenCode, pick it up automatically; otherwise point your agent at it.
Then give it a prompt like this one, from a new folder with `AGENTS.md` copied in:

```
Build a Python terminal app that puts Muse Realtime Voice in front of Muse Code. I talk through my microphone and
hear the replies. When I ask for something in my code, the voice model hands it over through client-side delegation,
and the app runs muse exec --json in the project folder I name. The voice model asks me to confirm each task out
loud first. The app sends the agent's steps to the voice model as quiet developer notes, has it give me a short
spoken update now and then, stops the run when I say "stop", and hands the agent's report back for the voice model to
speak. Follow AGENTS.md, and the guide at https://dev.meta.ai/docs/muse-realtime-voice for
anything it doesn't cover.
```

To change this app instead, ask for the change and have the agent run `python check.py` afterwards.

## What delegation means here

The voice model is built for fast, natural conversation, not for editing code. When a request needs more than
conversation, it hands the job to someone else and keeps talking while that happens: "Let me look into those tests." It's like a
receptionist who passes a request to a colleague and tells you they're on it.

This recipe demonstrates **client-side delegation**: the hand-off comes to your app, and your own agent does the work.
Here that agent is Muse Code, running on your machine. The voice model doesn't see your files or run anything; it only
learns what the agent reports. That's the difference from **server-side delegation**, used by the
[voice relay recipe](../01_voice_relay_with_vision/), where the delegation model is a Muse model that Meta runs and your app only runs the tools it calls.

Client-side delegation is the right choice here for three reasons:

- **You already have an agent.** Muse Code reads and edits files, runs tests and works in your repo. Rebuilding that
  as tools for a server-side model would mean rebuilding a coding agent.
- **The work happens on your machine.** Muse Code reads and edits your files and runs commands locally, inside its
  sandbox. The voice model only hears what the app reports back.
- **The tasks are long.** A coding task can take minutes. The conversation carries on meanwhile, and the agent's
  progress reaches the voice model as notes it can use if you ask.

See [Delegate to your agent](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation) for the protocol.

## How it works

```
you ──speech──▶ Muse Realtime Voice ── conversation.delegation.created ──▶ voice_coding_agent.py
       ◀── speaks the result ──           ◀── "Agent:" notes, then delegation_output ──    │
                                                                                          ▼
                                                              muse exec --json, in your project
```

1. **The handshake turns on client-side delegation.** The app sets `session.delegation` to `{"type": "CLIENT"}` and
   writes `session.delegation_instructions`: a `## Delegated Backend Capabilities` section saying what the coding
   agent can do, then to hand over anything about the code. With client-side delegation, the voice model delegates
   only what that text says the agent handles
   ([Tell the model what to delegate](https://dev.meta.ai/docs/muse-realtime-voice#what-to-delegate)).
2. **You ask; the voice model hands over.** It says it's on it and sends `conversation.delegation.created`. The event
   carries only a `delegation_id`, so the app takes the request from the conversation: the last few turns of
   transcript. The hand-off can arrive before your turn's final transcript, so the app builds the current turn from
   the transcription deltas as you speak.
3. **The voice model asks you first.** The app adds a developer instruction asking the model to check with you, and
   sends `response.create`, so you hear something like "Should I go ahead and fix those failing tests?" Say yes or
   no, or type `y` or `n` in the terminal, where a banner shows the request while it waits. Only a short answer
   you give after the question counts, so the "okay" in "Okay, can you fix the tests?" never approves anything.
   (`--yes` skips this.)
4. **Muse Code works.** The app runs `muse exec --json --disable-approval --max-model-steps 40 --workspace <project>`
   with the request. Muse Code's OS sandbox stays on, so it can only write inside the project and a temp folder. Its
   JSON events stream back: a `tool.result` for every step, then the final answer.
5. **Progress reaches the voice model two ways.** Each step prints in the terminal, and at most every 5 seconds the
   app adds a quiet developer note with what happened since the last one, such as
   `Agent: read shopping.py; edited shopping.py (+3 -3)`, including anything the agent says between steps. The model
   uses the notes when you ask how it's going. When the agent edits a file or says what it's doing, the app also asks
   the model for a one-sentence spoken update, at most every 20 seconds and never while you're talking or it's
   already speaking (`--quiet` turns these off). See
   [Add context mid-conversation](https://dev.meta.ai/docs/muse-realtime-voice#add-context).
6. **The result goes back.** Muse Code is asked for a short spoken report: what it found, what it changed and why,
   and the test result. The app adds the names of the files it saw the agent edit, cuts the text to stay under the
   1,024-token limit on a single item, and sends it as a `delegation_output`
   item with the `delegation_id`, then `response.create`, and the voice model tells you
   ([Hand over and answer](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation-flow)). Both can be sent
   while the model is still talking: the reply with the result follows.

### Keeping you in control

- **Approval.** The voice model asks before each task, and you answer out loud or type `y` or `n`. Only a short yes
  or no said after the question counts, and no answer within a minute counts as no. If the model hands over your
  "yes" or "no" as well, the app recognizes it as the answer, not a new task.
- **The sandbox and a step cap.** Muse Code runs with its sandbox on and at most 40 model steps (`--max-steps`).
- **Point it at a project.** The agent can change anything inside `--repo`, so point it at a project, not a parent
  folder. The app refuses your home folder and the root of the disk, and warns when the folder isn't a git repo.
- **Say "stop".** Spoken "stop", "cancel" or "stop that" while the agent works ends the run, including any commands
  the agent started, such as a test run, and the voice model says it stopped. The app catches it itself, so a "stop"
  never becomes a new task.
- **One task at a time.** A second request while the agent is busy gets "still working on the last request".
- **Review the changes.** Work in a git repo, and check `git diff` before you keep anything.

## Run it

Install [Muse Code](https://dev.meta.ai/docs/muse-code#install), then:

```bash
cd 10_muse_realtime_voice/02_voice_coding_agent
pip install -r requirements.txt
export MODEL_API_KEY="<your Model API key>"
# Only if Muse Code isn't signed in already: an API key takes priority over a sign-in
export META_API_KEY="$MODEL_API_KEY"

# A copy of the sample project to work on: a shopping basket with three bugs and failing tests
mkdir -p ~/voice-demo && cp -R sample_project/. ~/voice-demo/
(cd ~/voice-demo && git init -q && git add . && git -c user.name=demo -c user.email=demo@example.com commit -qm start)

python voice_coding_agent.py --repo ~/voice-demo
```

Put on headphones, and say something like "The tests in my project are failing. Can you find out why and fix them?"
Answer the model's question with "yes", then try "How's it going?" while it works. Without headphones, add `--speakers`: the app mutes your microphone while
the assistant speaks, so it doesn't hear itself, but you can't talk over it.

Point `--repo` at your own project when you're ready. `--model` picks the model Muse Code uses (otherwise Muse Code's
default), `--audio <file>.wav` plays a recorded request instead of using the microphone, and `--quiet` turns off the
spoken progress updates. The API takes speech, not typed messages: make a recording of any request with
[`make_test_audio.py`](../01_voice_relay_with_vision/make_test_audio.py) from recipe 01.

### Check it without a microphone

```bash
python check.py
```

It copies the sample project to a temporary folder, plays the request above from a recording
([`assets/request.wav`](assets/request.wav)) in place of the microphone, lets the agent work without asking
(`--yes`), and then runs the tests itself rather than trusting the agent's report. From one of our runs, with the
spoken update in the middle:

```
You: The tests in my project are failing. Can you find out why and fix them?

↳ Handed to the coding agent, in /tmp/voice-coding-agent-.../shopping
Assistant: Okay, let me try to find and fix those failing tests.
  agent: used search
  agent: read shopping.py
  agent: read test_shopping.py
  agent: edited shopping.py (+3 -3)
  agent: edited shopping.py (+4 -4)
Assistant: I've edited shopping.py with three changes so far.
  agent: read shopping.py
  agent completed in 23s: I found three bugs that made the tests fail. ... Files changed: shopping.py.

Assistant: I found three bugs that were breaking the tests. The subtotal wasn't multiplying by quantity, the discount
was being added instead of subtracted, and unknown discount codes were throwing an error instead of being ignored. ...

Changed by the agent:
 shopping.py | 6 +++---
After the agent: OK
PASS
```

## From demo to production

The app is written for one developer on their own machine. Before you build on it:

- **The key.** It opens the voice session with your key, as the guide's quickstart does
  ([Decide who holds the key](https://dev.meta.ai/docs/muse-realtime-voice#who-holds-the-key)). If other people will
  talk to your agent, run the voice session through a relay on your server instead, as in the
  [voice relay recipe](../01_voice_relay_with_vision/).
- **What the agent may do.** Keep Muse Code's sandbox on, and look at its
  [permissions](https://dev.meta.ai/docs/muse-code/permissions) for what to allow without asking. A headless run has
  no one to approve a held action, so decide the policy before it starts.
- **Hearing the request right.** The request comes from a speech transcript. For anything destructive, have the app
  read the task back, or show it, before running it.
- **Long runs.** Sessions last up to 60 minutes and close after 10 idle minutes
  ([Stay within the limits](https://dev.meta.ai/docs/muse-realtime-voice#limits)). Keep tasks shorter than that, or
  report results some other way.

## Files

| File | What it does |
|---|---|
| `voice_coding_agent.py` | The app: voice session with client-side delegation, audio, running Muse Code, progress notes, stop and results |
| `check.py` | Runs the whole loop on a copy of the sample project and checks the tests |
| `assets/request.wav` | The recorded request `check.py` plays, made with recipe 01's `make_test_audio.py` |
| `sample_project/` | A shopping basket with three bugs and failing tests, to try it on |
| `AGENTS.md` | The rules the app depends on, for building, changing or porting it with a coding agent |

## Troubleshooting

- **"Muse Code isn't installed".** Install it, or pass its path with `--muse`.
- **The agent fails straight away.** Check that Muse Code is signed in: run `muse exec "say hello"` in the project.
- **"Point --repo at a project folder".** The app won't run the agent on your home folder or the root of the disk.
- **The voice model answers itself.** It's hearing its own voice. Use headphones, or `--speakers`.
- **It doesn't hand anything over.** Ask about the code or the project explicitly; the delegation instructions tell
  the voice model to hand over requests about the code, and it answers small talk itself.
