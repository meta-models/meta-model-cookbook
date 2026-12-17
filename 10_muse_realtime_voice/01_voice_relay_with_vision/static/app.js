/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * All rights reserved.
 *
 * This source code is licensed under the license found in the
 * LICENSE file in the root directory of this source tree.
 */

// The browser half: microphone in, speech out, camera frames up, and a view of the conversation.
// It talks only to the relay (/ws), never to Muse Realtime Voice directly, and holds no key.

const RATE = 24000; // 16-bit mono PCM both ways; the AudioContext runs at this rate, so nothing resamples
const $ = (id) => document.getElementById(id);
const chat = $("chat");

const state = {
  ws: null, ctx: null, mic: null, mode: null, live: false,
  playhead: 0, sources: [], dropAudio: false,
  userBubble: null, modelBubbles: {}, toolBubbles: {}, voiceTokens: 0,
};
const camera = { on: false, stream: null, canvas: document.createElement("canvas"), described: 0, notes: 0 };

// ---- Conversation view

function bubble(kind, who, text) {
  const div = document.createElement("div");
  div.className = "b " + kind;
  if (who) {
    const label = document.createElement("div");
    label.className = "who";
    label.textContent = who;
    div.append(label);
  }
  const body = document.createElement("div");
  body.className = "txt";
  body.textContent = text;
  div.append(body);
  chat.append(div);
  chat.scrollTop = chat.scrollHeight;
  return div;
}
const system = (text) => bubble("sys", "", text);

function stream(b, delta, final) {
  const txt = b.querySelector(".txt");
  txt.textContent = final ?? txt.textContent + (delta || "");
  chat.scrollTop = chat.scrollHeight;
}

// ---- Events to the relay: the same envelope Muse Realtime Voice uses

function send(type, fields = {}) {
  if (state.ws && state.ws.readyState === WebSocket.OPEN) {
    state.ws.send(JSON.stringify({ type, message: { type, ...fields } }));
  }
}

function sendRaw(obj) {
  if (state.ws && state.ws.readyState === WebSocket.OPEN) state.ws.send(JSON.stringify(obj));
}

// ---- Audio

function toBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

// Reply audio arrives in chunks; schedule each right after the last so playback is gapless.
function play(b64) {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const pcm = new Int16Array(bytes.buffer, 0, bytes.length >> 1);
  const buffer = state.ctx.createBuffer(1, pcm.length, RATE);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < pcm.length; i++) data[i] = pcm[i] / 0x8000;
  const src = state.ctx.createBufferSource();
  src.buffer = buffer;
  src.connect(state.ctx.destination);
  state.playhead = Math.max(state.playhead, state.ctx.currentTime + 0.05);
  src.start(state.playhead);
  state.playhead += buffer.duration;
  state.sources.push(src);
  src.onended = () => (state.sources = state.sources.filter((s) => s !== src));
}

function stopPlayback() {
  for (const s of state.sources) { try { s.stop(); } catch {} }
  state.sources = [];
  state.playhead = 0;
}

// ---- Messages from the relay

function onMessage(raw) {
  const frame = JSON.parse(raw);
  if (frame.type && frame.type.startsWith("app.")) { onApp(frame); return; }
  const ev = frame.message || {};
  switch (ev.type || frame.type) {
    case "session.created":
      state.live = true; // microphone audio goes up from now on
      $("status").textContent = state.mode === "look" ? "Connected · look tool" : "Connected · camera notes";
      system("Connected. Start talking.");
      setControls(true);
      break;
    case "input_audio_buffer.speech_started":
      // The user is talking over the reply: the server stops it; stop what's already buffered here too.
      state.dropAudio = true;
      stopPlayback();
      break;
    case "response.created":
      state.dropAudio = false;
      break;
    case "response.done": {
      const usage = ev.response && ev.response.usage;
      if (usage && usage.total_tokens) {
        state.voiceTokens = usage.total_tokens;
        $("status").textContent = $("status").textContent.split(" · tokens")[0] + ` · tokens ${state.voiceTokens}`;
      }
      break;
    }
    case "response.output_audio.delta":
      if (!state.dropAudio) play(ev.delta);
      break;
    case "conversation.item.input_audio_transcription.delta":
      state.userBubble = state.userBubble || bubble("you", "You", "");
      stream(state.userBubble, ev.delta, null);
      break;
    case "conversation.item.input_audio_transcription.completed":
      if (!state.userBubble && ev.transcript) state.userBubble = bubble("you", "You", "");
      if (state.userBubble) {
        const txt = state.userBubble.querySelector(".txt");
        stream(state.userBubble, null, ev.transcript || txt.textContent);
        if (!txt.textContent.trim()) state.userBubble.remove();
      }
      state.userBubble = null;
      break;
    case "response.output_audio_transcript.delta": {
      const key = ev.item_id || ev.response_id;
      state.modelBubbles[key] = state.modelBubbles[key] || bubble("model", "Assistant", "");
      stream(state.modelBubbles[key], ev.delta, null);
      break;
    }
    case "response.output_audio_transcript.done": {
      const key = ev.item_id || ev.response_id;
      const b = state.modelBubbles[key] || bubble("model", "Assistant", "");
      stream(b, null, ev.transcript || b.querySelector(".txt").textContent);
      delete state.modelBubbles[key];
      break;
    }
    case "conversation.delegation.created":
      system(`↳ The voice model handed this to the delegation model`);
      break;
    case "error":
      bubble("err", "Error", (ev.error && ev.error.message) || JSON.stringify(ev));
      break;
  }
}

// Behind-the-scenes news from the relay.
function onApp(msg) {
  switch (msg.type) {
    case "app.vision": onVision(msg); break;
    case "app.note": bubble("note", "Developer note (from the camera)", msg.text); break;
    case "app.capture": sendFreshFrame(msg.call_id); break;
    case "app.tool_call": {
      let args = msg.arguments;
      try { args = JSON.stringify(JSON.parse(args)); } catch {}
      const b = bubble("tool", "Tool call from the delegation model", "");
      b.querySelector(".txt").innerHTML = `<span class="mono"></span>`;
      b.querySelector(".mono").textContent = `${msg.name}(${args})`;
      state.toolBubbles[msg.call_id] = b;
      break;
    }
    case "app.tool_output": {
      const b = state.toolBubbles[msg.call_id] || bubble("tool", "Tool output", "");
      const out = document.createElement("div");
      out.textContent = "→ " + msg.output;
      b.append(out);
      chat.scrollTop = chat.scrollHeight;
      break;
    }
  }
}

// ---- Camera

function captureFrame() {
  // A 512-pixel-wide JPEG: small to send, quick to describe.
  const video = $("preview");
  if (!video.videoWidth) return null;
  camera.canvas.width = 512;
  camera.canvas.height = Math.round((512 * video.videoHeight) / video.videoWidth);
  camera.canvas.getContext("2d").drawImage(video, 0, 0, camera.canvas.width, camera.canvas.height);
  return camera.canvas.toDataURL("image/jpeg", 0.7);
}

// Camera notes: a tight loop. The next frame goes up as soon as the last one is described.
function sendNextFrame() {
  if (!camera.on || state.mode !== "notes") return;
  const image = captureFrame();
  if (!image) { setTimeout(sendNextFrame, 200); return; } // the video isn't ready yet
  sendRaw({ type: "app.frame", image });
}

// Look tool: the relay asks for one fresh frame. No image tells it the camera is off.
function sendFreshFrame(callId) {
  const image = camera.on ? captureFrame() : null;
  sendRaw({ type: "app.frame", image, call_id: callId });
  const b = state.toolBubbles[callId];
  if (b && image) {
    const img = new Image();
    img.src = image;
    b.append(img);
  }
  if (!image) system("The look tool asked for a frame, but the camera is off.");
}

function onVision(msg) {
  const entry = document.createElement("div");
  if (msg.error) {
    entry.textContent = "Vision error: " + msg.error;
    stopCamera();
  } else {
    camera.described++;
    if (msg.description) camera.notes++;
    entry.innerHTML = `<div class="time"></div><div class="text"></div>`;
    entry.querySelector(".time").textContent = `${msg.seconds}s · ${msg.unchanged ? "no change, not sent" : "sent as a note"}`;
    entry.querySelector(".text").textContent = msg.unchanged ? "Nothing important changed." : msg.description;
  }
  $("camera-log").prepend(entry);
  $("camera-hint").textContent = `${camera.described} frames described, ${camera.notes} sent to the voice model.`;
  sendNextFrame();
}

async function startCamera() {
  camera.stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } });
  $("preview").srcObject = camera.stream;
  $("preview").hidden = false;
  $("camera-off").hidden = true;
  camera.on = true;
  $("camera").textContent = "Turn camera off";
  $("camera-hint").textContent = state.mode === "look"
    ? "Ask about what you're showing: the look tool takes a frame when the model asks."
    : "Muse Ember is describing the camera.";
  sendNextFrame();
}

function stopCamera() {
  camera.on = false;
  if (camera.stream) camera.stream.getTracks().forEach((t) => t.stop());
  camera.stream = null;
  $("preview").hidden = true;
  $("camera-off").hidden = false;
  $("camera").textContent = "Turn camera on";
}

// ---- Connection

function setControls(connected) {
  $("camera").disabled = !connected;
  $("stop").disabled = !connected;
  $("start-notes").disabled = $("start-look").disabled = connected;
  if (!connected) stopCamera();
}

async function start(mode) {
  state.mode = mode;
  state.live = false;
  chat.replaceChildren();
  $("camera-log").replaceChildren();
  Object.assign(camera, { described: 0, notes: 0 });
  $("start-notes").disabled = $("start-look").disabled = true;
  system("Connecting…");
  try {
    state.ctx = new AudioContext({ sampleRate: RATE });
    await state.ctx.audioWorklet.addModule("/mic-worklet.js");
    // The browser's echo cancellation keeps the assistant from hearing itself through the speakers.
    state.mic = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
  } catch (e) {
    system("Couldn't start the microphone: " + (e.message || e));
    $("start-notes").disabled = $("start-look").disabled = false;
    return;
  }
  const worklet = new AudioWorkletNode(state.ctx, "mic-processor");
  state.ctx.createMediaStreamSource(state.mic).connect(worklet);

  // wss:// when the page is served over HTTPS; browsers block ws:// there.
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${scheme}://${location.host}/ws`);
  state.ws = ws;
  ws.onopen = () => ws.send(JSON.stringify({ type: "app.start", mode }));
  ws.onmessage = (m) => onMessage(m.data);
  ws.onclose = (e) => {
    state.live = false;
    setControls(false);
    $("status").textContent = "Not connected";
    system(`Disconnected (${e.code}${e.reason ? ": " + e.reason : ""}).`);
    stopMedia();
  };
  // Each 40 ms chunk of microphone audio goes up as it's recorded, once the session has started. Audio from
  // before session.created would queue up and reach the API in one burst, faster than real time.
  worklet.port.onmessage = (m) => {
    if (state.live) send("input_audio_buffer.append", { audio: toBase64(m.data) });
  };
}

function stopMedia() {
  if (state.mic) state.mic.getTracks().forEach((t) => t.stop());
  state.mic = null;
  stopPlayback();
  if (state.ctx) state.ctx.close();
  state.ctx = null;
}

function stop() {
  if (state.ws) state.ws.close();
  stopMedia();
}

$("start-notes").onclick = () => start("notes");
$("start-look").onclick = () => start("look");
$("stop").onclick = stop;
$("camera").onclick = async () => {
  if (camera.on) { stopCamera(); return; }
  try { await startCamera(); } catch (e) { system("Couldn't start the camera: " + (e.message || e)); }
};
