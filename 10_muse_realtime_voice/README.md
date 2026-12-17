# Muse Realtime Voice

Recipes for building with [Muse Realtime Voice](https://dev.meta.ai/docs/muse-realtime-voice), the speech-to-speech
model on the Meta Model API. Your app streams the user's voice over a WebSocket and plays the replies as they're
spoken, and the model handles turn-taking and interruptions itself. When a request needs more than conversation, the
voice model can hand it to someone else and keep talking while the work happens: a Muse model that calls your tools
(server-side delegation, recipes 01 and 03), or your own agent (client-side delegation, recipe 02). Recipe 04 does both
through LiveKit Agents and Pipecat, for apps built on a voice agent framework.

Like Muse Voice Transcribe, Muse Realtime Voice is a WebSocket endpoint
(`wss://api.meta.ai/v1/voice/realtime`) rather than an HTTP one, so these recipes use a WebSocket client. The vision
calls in recipe 01 use the OpenAI SDK as usual, and recipe 02 runs [Muse Code](https://dev.meta.ai/docs/muse-code)
headless.

## Recipes

| # | Recipe | What it does |
|---|--------|--------------|
| [01](01_voice_relay_with_vision/) | Voice assistant with vision | Talk to Muse Realtime Voice from a web page through a Python WebSocket relay that keeps your key on the server, and let it see through your camera with Muse Ember: as a stream of developer notes, or a `look_at_camera` tool through server-side delegation. |
| [02](02_voice_coding_agent/) | Talk to your coding agent | Put Muse Realtime Voice in front of Muse Code with client-side delegation: ask for changes out loud, hear progress while it works, say "stop", and hear what it changed. |
| [03](03_macos_voice_computer_use/) | Speed-optimized voice computer use on macOS | A native Mac app that hands spoken tasks to Muse Ember through server-side delegation. The agent works the Mac through the accessibility tree instead of screenshots, so each step sends a short text list rather than an image, and falls back to a screenshot that Muse Ember reads when an app exposes too little. |
| [04](04_livekit_and_pipecat/) | Muse Realtime Voice with LiveKit and Pipecat | Serve browser and mobile apps through LiveKit Agents or Pipecat, in both server-side and client-side delegation. |

## Configuration

A Model API key is the only thing these recipes need. It opens the voice session, and the delegation model and the
vision calls run on it too:

```bash
export MODEL_API_KEY="<your Model API key>"
```

Recipe 04 also needs LiveKit credentials for its LiveKit `dev` mode; its README explains how to get them.

## Testing without a microphone

Muse Realtime Voice takes speech, not typed messages. So recipes 01 to 03 each ship a short recorded request (a WAV
file in the recipe's `assets/` folder), and the recipe's check plays the recording in place of the microphone: in real
time, then silence, so the model's turn detection ends the turn. Recipe 04 has no recording: you try it by talking to
it, through your microphone in LiveKit's `console` mode or in a browser with Pipecat. To test another request, make a
recording with recipe 01's
[`make_test_audio.py`](01_voice_relay_with_vision/make_test_audio.py). It has Muse Realtime Voice say your line word
for word and saves it as a 24 kHz, mono, 16-bit WAV file, the format the API takes:

```bash
python 01_voice_relay_with_vision/make_test_audio.py "What's on my desk?" my_question.wav
```
