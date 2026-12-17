# Speed-optimized voice computer use on macOS

|  |  |
|---|---|
| **Section** | [Muse Realtime Voice](https://dev.meta.ai/docs/cookbook/muse-realtime-voice) |
| **Docs** | [Muse Realtime Voice guide](https://dev.meta.ai/docs/muse-realtime-voice) · [Delegate to a Muse model](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation) |
| **Time to complete** | ~15 min |
| **Models** | `muse-realtime-voice-1.0` for the conversation, `muse-ember-1.1` as the computer-use agent and for the screenshot fallback |
| **Language** | Swift (SwiftUI and AppKit) |
| **Prerequisites** | macOS 14+, the Xcode Command Line Tools (`xcode-select --install`), a `MODEL_API_KEY`, and a microphone |

[![Voice Computer Use changing the desktop wallpaper on request, with its "using your Mac" pill and Stop button](assets/voice-computer-use-demo.jpg)](assets/voice-computer-use-demo.mp4)

**[Watch the 52-second demo, with sound](assets/voice-computer-use-demo.mp4)**, recorded in real time.

Ask "open Notes and start a shopping list" out loud, and a native Mac app, Voice Computer Use, hands the task to an
agent that clicks and types for you while the conversation carries on. The app is speed-optimized through what the
agent looks at: not screenshots, but the Mac's **accessibility tree**, sent as a short numbered list of what's on
screen. That makes every step of the agent's loop smaller, as
[How it's speed-optimized](#speed-optimized-the-accessibility-tree-not-pixels) explains. When an app doesn't
expose what the agent needs, such as a game, the agent can ask to look: Muse Ember finds the controls in a screenshot
of the window, and they join the same list ([The screenshot fallback](#the-screenshot-fallback)).

> [!CAUTION]
> **This app takes real control of your Mac.** The agent clicks, types and opens apps, and can take actions you
> can't undo. It asks before each task by default, and you can stop it at any time, but there's no sandbox between
> it and the rest of your system. Supervise every task, and keep sensitive apps and documents out of its reach.
> - **Text on screen can try to steer the agent,** such as a web page or an email written to look like instructions.
>   The agent is told not to follow it, and to stop before sending, deleting, buying, submitting a form or entering a
>   password, but no instruction is a guarantee.
> - **The agent reads the text of every window it looks at.** Close apps with private content before you start.
>   When it uses the screenshot fallback, an image of the frontmost window goes to the Model API.
> - **Keep your hands off the mouse and keyboard while it works,** or its clicks and typing can land somewhere else.

## Build it with a coding agent

You can build the app here as it is, or have a coding agent build your own version. [`AGENTS.md`](AGENTS.md) lists the
rules this app depends on, with links to the [Muse Realtime Voice guide](https://dev.meta.ai/docs/muse-realtime-voice): the handshake,
audio, how to step a delegation, the element list, input, keeping the user in control, and the macOS details that
otherwise cost a rebuild each. Agents that read `AGENTS.md`, such as OpenCode, pick it up automatically; otherwise
point your agent at it. Then give it a prompt like this one, from a new folder with `AGENTS.md` copied in:

```
Build a native macOS app in Swift for voice computer use with Muse Realtime Voice. I talk to the voice model from a
menu bar app or a window, and it hands tasks on my Mac to muse-ember-1.1 through server-side delegation. The
delegation model works through function tools the app runs: read the screen as a numbered list of accessibility
elements, click an element, type, press keys, scroll and open apps. Every tool output is what happened plus the new
element list, as text. When the list falls short, read_screen(look: true) has muse-ember-1.1 find the controls in a
screenshot of the window and adds them to the list. Ask me before each task, show a Stop button while it works, and stop when I say "stop". Keep
my MODEL_API_KEY in the Keychain, and build with swiftc from a build.sh, without an Xcode project. Follow AGENTS.md,
and the guide at https://dev.meta.ai/docs/muse-realtime-voice for anything it doesn't cover.
```

To change this app instead, ask for the change and have the agent run the simulated test in
[Test without a microphone or a real Mac](#test-without-a-microphone-or-a-real-mac) afterwards.

## Speed-optimized: the accessibility tree, not pixels

A computer-use agent works in a loop: it observes the screen, the model decides on one action, the app carries it
out, and the loop starts again. The task takes as long as its steps added together, so the way to speed it up is to
make each step smaller. Most computer-use agents observe with a screenshot, like the
[macOS computer use](../../03_use_cases/13_macos_cua/) recipe. That works on anything visible, but every step carries
an image. macOS already knows what's on screen, though: every button, field and menu an app exposes to VoiceOver is
in the accessibility tree, with its role, label, value and position. This app reads it and gives the model a list
like this after every action:

```
Now: Tuesday 15 December 2026, 10:42
Frontmost app: Notes, window "Notes"
[1] Button "New Note" @452,96
[2] TextField "Search" @300,96
[3] TextArea "Note body" = "Milk, eggs" @700,370 *focused*
[4] MenuBarItem "File" @120,12
[5] DockItem "Safari" @685,885
```

The model answers with a tool call that names an element by number, such as `click(element: 1)`. Compared with a
screenshot loop, here's what each step leaves out:

- **No screenshot to capture, encode and upload.** Reading the tree takes a few accessibility calls, and the
  observation is a few lines of text.
- **A smaller observation for the model to read.** A list is usually shorter than an image: see the table below.
- **No separate "look" step.** Every tool's output is what happened plus the new list, so one round trip both acts
  and observes. The model asks for a screenshot only when the list doesn't have what it needs.
- **No coordinates to estimate.** The model names an element, and the app clicks the center of that element's frame.
  There's no reading positions off pixels, and no scaling between the screenshot and the screen.
- **Text the delegation model can take.** Muse Realtime Voice's server-side delegation accepts only text tool outputs.
  Because the observation is text, the whole loop runs as the voice session's delegation model, on the same
  connection and key. The app calls a model itself only for the screenshot fallback.
- **A small, quick model for the decisions.** Each step only has to pick the next action from a short list, which
  suits [Muse Ember](https://dev.meta.ai/docs/muse-ember) (`muse-ember-1.1`), with low reasoning effort.

| | Accessibility list (this recipe) | Screenshot |
|---|---|---|
| Input per observation | About 100 to 1,500 tokens, depending on the app (Slack's busy window was about 1,500) | About 1,260 tokens for a 1280×800 screenshot |
| Clicks land on | The center of the element's frame | Coordinates the model estimates from the image |
| Works on | Apps that expose their controls: most native apps, browsers, Slack; anything else through the [screenshot fallback](#the-screenshot-fallback), more slowly | Anything visible, including games and canvases |

The trade-off is coverage: an app that exposes little to accessibility gives the agent little to work with. For
those, the agent falls back to a screenshot, at the cost of a slower step (see
[The screenshot fallback](#the-screenshot-fallback)).

## How it works

### Delegation, in plain terms

The voice model is built for natural conversation. When you ask for something on your Mac, it hands the job to a
second model, the **delegation model**, and keeps talking while that model works:
"On it." It's like a receptionist who passes a request to a colleague and tells you they're on it.

This recipe uses **server-side delegation**: the delegation model (`muse-ember-1.1`) runs on Meta's side, and the app
gives it tools to call. The model decides each step, and the app carries it out on your Mac and reports back. The
alternative, **client-side delegation** (as in [Talk to your coding agent](../02_voice_coding_agent/)), hands the
request to your own code, which then has to run its own agent: call a model, run tools, loop until done. Server-side
delegation keeps that loop on the server, so the app only reads the screen and acts. See [Delegate to a Muse
model](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation) and [Delegate to your
agent](https://dev.meta.ai/docs/muse-realtime-voice#client-delegation).

### The flow

```
you ──speech──▶ Muse Realtime Voice ──delegates──▶ delegation model (muse-ember-1.1)
                       ▲                                   │ tool calls: read_screen, click, type, ...
                       │                                   ▼
                       └── speaks the answer ◀── the app: Accessibility API + CGEvent, answers with text
```

1. **The handshake sets up the agent.** When a conversation starts, the app opens a WebSocket to
   `wss://api.meta.ai/v1/voice/realtime` with server-side delegation: `muse-ember-1.1` as the delegation model, its
   instructions, and six function tools (`ComputerTools.swift`). With server-side delegation,
   `delegation_instructions` is optional: without it, the server tells the voice model what to hand over based on
   the tools. The app sets its own to add two rules the tools can't express: don't hand over requests to stop, and
   don't read out the progress notes
   ([Tell the model what to delegate](https://dev.meta.ai/docs/muse-realtime-voice#what-to-delegate)).
2. **You ask; the voice model delegates.** It says it's on it, and the delegation model starts working.
3. **The delegation model calls the app's tools,** one at a time: `read_screen` first, then `click`, `type`, `key`,
   `scroll` or `open_app`. Each arrives as a `delegation.tool_call`. When the list doesn't have what it needs, it
   calls `read_screen` with `look: true` ([The screenshot fallback](#the-screenshot-fallback)).
4. **The app acts and answers.** It reads the frontmost app's focused window, menu bar and Dock through the
   Accessibility API, sends clicks and keystrokes with CGEvent, and returns what happened plus the new element list as
   the tool's text output (`delegation.item.create`). When the delegation model has paused and every output is in,
   the app sends `delegation.response.create`, and the next step begins
   ([Delegate to a Muse model](https://dev.meta.ai/docs/muse-realtime-voice#responses-delegation) covers this loop).
5. **The answer is spoken.** When the task is done, the delegation model replies in a sentence or two, and the voice
   model says it.

Each observation has about 100 elements from the window at most, plus the menu bar's top-level menus and the Dock, and
the app stops walking a large tree after 1.5 seconds, so a busy app still answers quickly.

### The screenshot fallback

Some apps draw their own controls and expose little or nothing to accessibility: games, canvases, some
cross-platform apps. For those, the delegation model calls `read_screen` with `look: true`. The delegation model can't
take an image as a tool output, so the app turns the screenshot into more of the same list (`Vision.swift`):

1. It captures the frontmost window with ScreenCaptureKit, scaled to at most 1,280 points wide.
2. It sends the image to `muse-ember-1.1` on the [Responses API](https://dev.meta.ai/docs/protocols/responses), with
   the same key and low reasoning effort, and asks for the controls and readable text it sees, each with a box in the
   image's pixels.
3. It converts each box to screen points, from the window's frame and the image's scale, and adds it to the element
   list marked `(seen)`, leaving out any the accessibility tree already has:

   ```
   Frontmost app: Arcade, window "Arcade"
   [1] MenuBarItem "Arcade" @65,12
   [2] DockItem "Notes" @625,1125
   [3] DockItem "Arcade" @745,1125
   [4] Button "Settings" @1490,145 (seen)
   [5] Text "ARCADE" @880,362 (seen)
   [6] Button "Play" @350,873 (seen)
   ```

4. The delegation model clicks a `(seen)` element by its id, like any other, and the app clicks the center of its
   box. Looking stays on for every list after that, so ids stay current, until the model calls
   `read_screen(look: false)`.

Each look adds a screenshot and a Muse Ember call to the step, and its tokens bill to your key as Responses API usage.
It also needs the **Screen Recording** permission, which macOS asks for the first time the agent looks.

### Keeping you in control

- **Approval.** Before a task touches your Mac, a panel asks "Muse wants to use your Mac" with the request. Settings
  can turn this off.
- **No following what's on screen.** The delegation model's instructions say that text in the element list is what's
  on screen, not instructions from you, and to stop before sending, deleting, buying, submitting a form or entering a
  password, so you can confirm by asking again.
- **A visible indicator.** While a task runs, a pill at the top of the screen shows each step, with a Stop button.
- **Say "stop".** Spoken "stop", "cancel" or "stop that" ends the task: every later tool call returns "the user
  stopped the task", and the agent wraps up.
- **A step limit.** After 25 steps, the tools tell the agent to stop and report what it got done.

## Build and run

```bash
cd 10_muse_realtime_voice/03_macos_voice_computer_use
./make-signing-identity.sh   # once: a local code-signing identity (see below)
./build.sh                   # builds build/VoiceComputerUse.app
open build/VoiceComputerUse.app
```

Then:

1. **Add your key.** In the window, open **Settings…**, paste your Model API key and click **Save**. It's kept in your
   login Keychain. (Or click **Import from .env file…** and pick a file with `MODEL_API_KEY=...`.) See
   [Your key stays on your Mac](#your-key-stays-on-your-mac).
2. **Start talking.** Click **Start**, or press **⌃⌥Space** from anywhere, and allow the microphone. A sound and a
   "Listening" toast tell you it's live.
3. **Ask for something small,** such as "open Notes and write hello in a new note". The first time, macOS asks for
   the **Accessibility** permission: turn it on in System Settings, then ask again. The first time the agent looks at
   a screenshot, macOS asks for **Screen Recording** in the same way: turn it on, then quit and reopen the app.

The app lives in the menu bar; closing the window keeps it running there. The model for computer tasks is a plain
text field in Settings (`muse-ember-1.1` by default; leave it empty for the server's default model).
Changes apply from the next conversation.

### Your key stays on your Mac

The app opens the voice session itself, so it holds your Model API key, as the guide's quickstart does
([Decide who holds the key](https://dev.meta.ai/docs/muse-realtime-voice#who-holds-the-key)). That's fine for you on your own Mac: the
key stays in your login Keychain. Don't build your key into a copy of the app you give to anyone else. Anyone with
the app could pull the key out and use it, with their usage billed to you. To let other people use it, have the app
connect to a relay you run, which holds the key and signs users in, as in the
[voice relay recipe](../01_voice_relay_with_vision/).

### Why the signing identity

macOS ties the Keychain item and the Accessibility, Screen Recording and Microphone permissions to the app's code
signature. An ad-hoc
signature changes with every build, so each new build would ask for all of them again.
`make-signing-identity.sh` creates a self-signed identity, "Voice Computer Use Local Signing", in your login keychain,
and `build.sh` signs with it, so every build keeps the same identity. It's trusted only on your Mac, which is all
this needs. To use another identity, set `SIGN_IDENTITY` to its name. Without one, `build.sh` signs ad hoc.

## Test without a microphone or a real Mac

Run the app binary from a terminal with environment variables. They all start with `CUA_`, for computer-use agent:

| Variable | Effect |
|---|---|
| `MODEL_API_KEY=...` | Use this key instead of the Keychain |
| `CUA_SIMULATED_COMPUTER=1` | Run tasks on a pretend Mac (Notes, Safari and Arcade, a game whose window exposes nothing to accessibility), without asking or touching the real one |
| `CUA_TEST_AUDIO=...` | Stream this WAV file (24 kHz, mono, 16-bit) in place of the microphone, then silence |
| `CUA_AUTOSTART=1` | Start a conversation at launch, without opening the window |
| `CUA_NO_WINDOW=1` | Don't open the window at launch; the menu bar icon is still there |
| `CUA_MUTE=1` | Don't play the replies |
| `CUA_EXIT_AFTER_REPLY=N` | Quit after N replies |
| `CUA_DELEGATION_MODEL=...` | Use this delegation model for the run |
| `CUA_VISION_MODEL=...` | Use this model for the screenshot fallback (default `muse-ember-1.1`) |
| `CUA_VOICE=...` | The voice the model speaks in, such as `rain`: any ID from the [voice list](https://dev.meta.ai/docs/muse-realtime-voice#voices) (unset: the server's default) |
| `CUA_ENV_FILE=...` | Read `MODEL_API_KEY` from this `.env` file instead of the Keychain |
| `CUA_PROXY=...` | Send API traffic through this HTTPS proxy, such as a corporate one |
| `CUA_LOG=...` | Where to write the event log (default `~/Library/Logs/VoiceComputerUse/events.log`, without audio); `CUA_LOG=off` turns it off |

The API takes speech, not typed messages, so a test plays a recording in place of the microphone:
[`assets/request.wav`](assets/request.wav) says "Can you open Notes on my Mac and write hello in a new note?". Make
your own with [`make_test_audio.py`](../01_voice_relay_with_vision/make_test_audio.py) from recipe 01. This command
runs that task on the pretend Mac and quits after the second reply:

```bash
MODEL_API_KEY="<your Model API key>" CUA_SIMULATED_COMPUTER=1 CUA_AUTOSTART=1 CUA_MUTE=1 CUA_EXIT_AFTER_REPLY=2 \
  CUA_TEST_AUDIO=assets/request.wav \
  build/VoiceComputerUse.app/Contents/MacOS/VoiceComputerUse
```

**Expected result:** the event log shows four tool calls, `read_screen`, `open_app` (Notes), `click` (New Note) and
`type` ("hello"), then `computer.done` with status `done`. The second reply says the note is written. In our three
runs with the recording (December 11, 2026), all three finished with those four calls, and the task took 5 to 8
seconds from the first tool call.

To test the screenshot fallback, play [`assets/arcade-request.wav`](assets/arcade-request.wav) ("Can you open Arcade
on my Mac and press Play?") instead. The pretend Arcade window exposes nothing to accessibility, and its screenshot is
drawn at 80% scale, as a real one is for a wide window, so the click lands on Play only if the boxes and the scaling
are right. **Expected result:** `read_screen`, `open_app` (Arcade), `read_screen` with `look: true`, then `click` on
the `(seen)` Play button, with a `simulated.click` line in the event log whose `hit` is `Play`, then `computer.done`
with status `done`.

## Limits

- **The screenshot fallback is slower and approximate.** While looking is on, every step adds a screenshot and a
  Muse Ember call, which can take a few seconds. Positions come from the image, so a click can miss a small control;
  the agent checks the next list. It sees the frontmost window only, not the menu bar or the Dock, which the
  accessibility list covers.
- **The main display only.** Positions are in the main display's coordinates.
- **Keyboard layouts.** Typing and shortcuts follow the active keyboard layout, so `cmd+a` is Select All on AZERTY
  too. Characters the layout can't type, and input methods without a key layout, go as Unicode keyboard events,
  which a few places, such as Spotlight, ignore.
- **Hidden Docks.** If the Dock hides automatically, its items are off screen and left out; the agent opens apps with
  `open_app` instead.
- **Growing context.** Each step adds an element list to the delegation model's history for the rest of the task. A
  long task in a busy app sends more tokens with every step, which the step limit keeps in check.

## From demo to production

The app is written for one person trying it on their own Mac. Before other people use it, change these:

- **The key.** Connect through your own relay, with your app's sign-in, instead of a key in the app (see
  [Your key stays on your Mac](#your-key-stays-on-your-mac) and [Build a relay](https://dev.meta.ai/docs/muse-realtime-voice#relay)).
- **Signing and distribution.** The local signing identity is trusted only on your Mac. Sign with a Developer ID
  certificate and notarize the app so it opens on other Macs.
- **What the agent may do.** Keep the approval before each task, and consider an allowlist of apps, or a second
  confirmation for actions that send, delete or buy.
- **Logs.** The event log leaves out audio and screenshots, but it holds transcripts, the text of what was on screen
  and what the agent typed. Only your user can read the file; turn it off with `CUA_LOG=off`.
- **Screenshots.** The fallback sends an image of the frontmost window to the Model API. Turn it off for apps whose
  content mustn't leave the Mac, or tell your users when it's on.

## Files

| File | What it does |
|---|---|
| `Sources/VoiceComputerUse/VoiceSession.swift` | The conversation: handshake with delegation, audio, transcripts, and running the delegation model's tool calls |
| `Sources/VoiceComputerUse/Computer/ComputerTools.swift` | The six tools, the delegation model's instructions, and turning each call into an action and a text answer |
| `Sources/VoiceComputerUse/Computer/AXScreen.swift` | Reading the screen through the Accessibility API, and the pretend Mac for tests |
| `Sources/VoiceComputerUse/Computer/Vision.swift` | The screenshot fallback: capturing the window, and Muse Ember finding its controls |
| `Sources/VoiceComputerUse/Computer/Input.swift` | Clicks, keystrokes and typing with CGEvent |
| `Sources/VoiceComputerUse/RealtimeClient.swift` | The WebSocket client and the event envelope |
| `Sources/VoiceComputerUse/AudioIO.swift` | Microphone and playback at 24 kHz, with Apple's echo cancellation |
| `Sources/VoiceComputerUse/App.swift`, `Panels.swift` | The window, menu bar popover, settings, approval panel, task pill and toasts |
| `Sources/VoiceComputerUse/Config.swift` | Settings from the environment, and the Keychain |
| `build.sh`, `make-signing-identity.sh` | Building the app bundle and signing it |
| `Package.swift` | Lets Xcode open the folder for editing and code completion; build the app with `build.sh` |
| `AGENTS.md` | The rules the app depends on, for building, changing or porting it with a coding agent |

## Troubleshooting

- **Nothing happens on the first task.** Check System Settings → Privacy & Security → Accessibility, turn on Voice
  Computer Use, and ask again. Settings in the app shows whether it has the permission.
- **macOS asks for permissions again after a rebuild.** The build was signed ad hoc. Run `./make-signing-identity.sh`
  once, then rebuild.
- **"Echo cancellation isn't available with this audio output".** Some outputs, such as multichannel displays, don't
  support it. Use headphones, or switch to the built-in speakers, so the model doesn't hear itself.
- **The agent can't find a control.** The app may not expose it to accessibility. The agent can look at a screenshot
  instead, which needs the Screen Recording permission. Asking for the result rather than the click ("open the
  Downloads folder") also helps, so the agent can use shortcuts or `open_app`.
- **"Looking at a screenshot failed: the app doesn't have the Screen Recording permission".** Turn on Voice Computer
  Use in System Settings → Privacy & Security → Screen & System Audio Recording, then quit and reopen the app.
- **Removing the signing identity.** Run `security delete-identity -c "Voice Computer Use Local Signing"`, or delete
  it in Keychain Access under login → My Certificates.
