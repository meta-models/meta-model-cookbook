/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * All rights reserved.
 *
 * This source code is licensed under the license found in the
 * LICENSE file in the root directory of this source tree.
 */

import AVFoundation
import AppKit
import ApplicationServices
import Foundation

enum Phase: String {
    case idle, connecting, listening, speaking, error

    var symbol: String {
        switch self {
        case .idle: return "waveform.circle"
        case .connecting: return "ellipsis.circle"
        case .listening: return "mic.circle.fill"
        case .speaking: return "speaker.wave.2.circle.fill"
        case .error: return "exclamationmark.triangle"
        }
    }

    var label: String {
        switch self {
        case .idle: return "Not connected"
        case .connecting: return "Connecting…"
        case .listening: return "Listening"
        case .speaking: return "Speaking"
        case .error: return "Something went wrong"
        }
    }
}

struct Line: Identifiable, Equatable {
    enum Who { case you, model, system, note, computer }
    let id = UUID()
    let who: Who
    var text: String
    var live: Bool
    var steps: [String] = []  // computer: what the agent did
    var detail = ""           // computer: status, then the answer
}

/// The conversation: connects, streams audio both ways, keeps the transcript, and runs computer use through
/// server-side (RESPONSES) delegation: the voice model hands a task to the delegation model, which calls this
/// app's accessibility tools (ComputerTools); the app runs each call and answers with text.
@MainActor
final class VoiceSession: ObservableObject {
    static let shared = VoiceSession()

    @Published private(set) var phase: Phase = .idle
    @Published private(set) var lines: [Line] = []
    @Published var micMuted = false { didSet { audio?.micMuted = micMuted } }
    @Published private(set) var computerBusy = false
    @Published private(set) var computerStatus = ""

    private var client: RealtimeClient?
    private var audio: AudioIO?
    private var testSource: TestAudioSource?
    private var userLive: UUID?
    private var modelLive: UUID?
    private var dropAudio = false  // after the user talks over a reply, until the next reply starts

    // Voice computer use.
    private var transcript: [(role: String, text: String)] = []
    private var computer: ComputerRun?
    private var pending: [String: PendingDelegation] = [:]  // delegation_id -> tool calls still to answer
    private var sessionModel = ""  // the delegation model this conversation's handshake asked for

    private struct PendingDelegation {
        var open: Set<String> = []  // call_ids without an output yet
        var paused = false          // the backend stopped for its tool outputs (delegation.response.done)
    }

    /// One computer task: a delegation whose backend calls the computer tools.
    private final class ComputerRun {
        let delegationID: String
        let cancel = CancelFlag()
        let started = Date()
        var lineID: UUID?
        var tools: ComputerTools?
        var refusal: String?               // set: every later call gets this instead of running
        var approval: Task<Bool, Never>?
        var chain: Task<Void, Never>?      // the backend's calls run one after another
        var steps = 0
        var lastNote = Date.distantPast
        init(_ id: String) { delegationID = id }
    }

    static let progressGap: TimeInterval = 4
    static let approvalTimeout: TimeInterval = 120
    static let maxSteps = 25
    private static let stopWords = try! NSRegularExpression(
        pattern: #"^\W*(stop|cancel|halt|abort)\b|\bstop (the|that|it)\b"#, options: [.caseInsensitive])

    var active: Bool { phase == .connecting || phase == .listening || phase == .speaking }

    func toggle() { active ? stop() : start() }

    func start() {
        guard !active else { return }
        lines.removeAll()
        transcript.removeAll()
        guard let key = Keys.voiceKey() else {
            system("Add your Model API key in Settings first.")
            phase = .error
            return
        }
        phase = .connecting
        let c = RealtimeClient(url: Config.url, proxy: Config.proxy)
        c.onEvent = { [weak self] event in
            if event["type"] as? String == "response.output_audio.delta" {
                if let delta = event["delta"] as? String { self?.playFromSocket(delta) }
                return
            }
            Task { @MainActor in self?.handle(event) }
        }
        c.onClose = { [weak self] why in Task { @MainActor in self?.closed(why) } }
        client = c
        EventLog.write("session.start", ["url": Config.url.absoluteString, "proxy": Config.proxy?.absoluteString ?? "direct",
                                         "computer_use": Prefs.shared.computerUse])
        c.connect(handshake: handshake(key: key))
    }

    func stop() {
        let wasLive = audio != nil
        if let run = computer {  // the conversation ended: stop any computer task
            run.cancel.set()
            finishRun(run, answer: "", status: "stopped")
        }
        pending.removeAll()
        testSource?.stop(); testSource = nil
        audio?.stop(); audio = nil
        client?.close(); client = nil
        userLive = nil; modelLive = nil
        if phase != .error { phase = .idle }
        if wasLive { NSSound(named: "Bottle")?.play() }
        EventLog.write("session.stop")
    }

    // MARK: - handshake and audio

    private func handshake(key: String) -> [String: Any] {
        let format: [String: Any] = ["type": "audio/pcm", "rate": 24_000]
        var session: [String: Any] = [
            "instructions": Config.instructions,
            "audio": [
                "input": [
                    "format": format,
                    "turn_detection": ["create_response": true,
                                       "vad_settings": ["type": "native_vad", "endpointing_delay_ms": 600]],
                ],
                "output": Config.voice.map { ["format": format, "voice": $0] } ?? ["format": format],
            ] as [String: Any],
        ]
        sessionModel = ""
        if Prefs.shared.computerUse {
            // Server-side delegation: the delegation model is the computer-use agent, and this app runs its tools.
            var responses: [String: Any] = ["instructions": ComputerTools.instructions, "tools": ComputerTools.tools,
                                            "reasoning": ["effort": "low"]]
            if let m = Prefs.shared.delegationModelToSend { responses["model"] = m }
            sessionModel = Prefs.shared.delegationModelToSend ?? "the default model"
            session["delegation"] = ["type": "RESPONSES", "responses": responses]
            session["delegation_instructions"] = ComputerTools.delegationInstructions
        }
        // The bare key: "Bearer <key>" fails on the voice endpoint.
        return ["model": Config.model, "authorization": ["access_token": key], "session": session]
    }

    private nonisolated func playFromSocket(_ delta: String) {
        Task { @MainActor in
            guard !self.dropAudio else { return }
            self.audio?.play(base64: delta)
        }
    }

    private func startAudio() async {
        let send: (Data) -> Void = { [weak self] chunk in
            let b64 = chunk.base64EncodedString()
            Task { @MainActor in self?.client?.send("input_audio_buffer.append", ["audio": b64]) }
        }
        do {
            if Config.testAudio != nil {  // tests: a recording in place of the microphone, then silence
                let io = AudioIO()
                io.onChunk = send
                try io.start(useMic: false, mutePlayback: Config.mutePlayback)
                let src = TestAudioSource()
                try src.start(Config.testAudio, onChunk: send)
                testSource = src
                audio = io
                return
            }
            guard await AVCaptureDevice.requestAccess(for: .audio) else {
                system("Voice Computer Use can't use the microphone. Allow it in System Settings → Privacy & Security → Microphone.")
                phase = .error
                stop()
                return
            }
            guard client != nil else { return }  // ended while asking
            // A cue that the mic is live. Hold the mic for a moment so the model doesn't hear the cue.
            NSSound(named: "Tink")?.play()
            let io = AudioIO()
            io.onChunk = send
            io.micMuted = true
            do {
                try io.start(useMic: true, mutePlayback: Config.mutePlayback, voiceProcessing: true)
                audio = io
            } catch {
                // Voice processing doesn't start with some outputs: go on without echo cancellation.
                EventLog.write("audio.voice_processing_failed", ["error": "\(error)"])
                io.stop()
                let plain = AudioIO()
                plain.onChunk = send
                plain.micMuted = true
                try plain.start(useMic: true, mutePlayback: Config.mutePlayback, voiceProcessing: false)
                audio = plain
                system("Echo cancellation isn't available with this audio output, so the model may hear itself. "
                       + "Use headphones, or switch the output to the built-in speakers.")
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) { [weak self] in
                guard let self else { return }
                self.audio?.micMuted = self.micMuted
            }
            Panels.toast("Listening", detail: "Start talking. ⌃⌥Space ends the conversation.", seconds: 2.5)
        } catch {
            system("Audio didn't start: \(error.localizedDescription)")
            phase = .error
            stop()
        }
    }

    // MARK: - events

    private func handle(_ event: [String: Any]) {
        guard let type = event["type"] as? String, client != nil else { return }
        EventLog.write(type, Self.loggable(event))
        switch type {
        case "session.created":
            phase = .listening
            system(Prefs.shared.computerUse ? "Connected. Start talking, or ask it to do something on your Mac."
                                            : "Connected. Start talking.")
            Task { await startAudio() }
        case "error":
            let err = event["error"] as? [String: Any]
            system("Error: \(err?["message"] as? String ?? "unknown")")
            if phase == .connecting { phase = .error; stop() }
        case "input_audio_buffer.speech_started":
            // The user is talking over the reply: stop it and drop what's still arriving.
            dropAudio = true
            audio?.flush()
            phase = .listening
        case "response.created":
            dropAudio = false
            phase = .speaking
        case "response.done":
            if active { phase = .listening }
            if Config.exitAfterReplies > 0, lines.filter({ $0.who == .model && !$0.live }).count >= Config.exitAfterReplies {
                DispatchQueue.main.asyncAfter(deadline: .now() + 1) { NSApp.terminate(nil) }
            }
        case "conversation.item.input_audio_transcription.delta":
            userLive = append(.you, event["delta"] as? String ?? "", to: userLive)
        case "conversation.item.input_audio_transcription.completed":
            let text = finish(&userLive, who: .you, text: event["transcript"] as? String)
            heard("User", text)
        case "response.output_audio_transcript.delta":
            modelLive = append(.model, event["delta"] as? String ?? "", to: modelLive)
        case "response.output_audio_transcript.done":
            let text = finish(&modelLive, who: .model, text: event["transcript"] as? String)
            heard("Assistant", text)
        case "conversation.delegation.created":
            system("↳ The voice model handed this to \(sessionModel.isEmpty ? "the backend" : sessionModel)")
        case "delegation.tool_call":
            toolCall(event)
        case "delegation.response.done":
            delegationDone(event)
        default:
            break
        }
    }

    private func closed(_ why: String) {
        guard client != nil else { return }
        EventLog.write("session.closed", ["why": why])
        system("Disconnected: \(why)")
        phase = phase == .connecting ? .error : .idle
        stop()
    }

    // MARK: - computer use

    private func heard(_ role: String, _ text: String) {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return }
        transcript.append((role, t))
        if transcript.count > 10 { transcript.removeFirst(transcript.count - 10) }
        if role == "User", let run = computer, Self.isStop(t) {  // "stop" while the computer works ends the task
            run.cancel.set()
            computerStatus = "Stopping…"
            system("Heard “\(t)”: stopping the computer task.")
        }
    }

    func stopComputerTask() {
        guard let run = computer else { return }
        run.cancel.set()
        computerStatus = "Stopping…"
        system("Stopping the computer task.")
    }

    private static func isStop(_ text: String) -> Bool {
        stopWords.firstMatch(in: text, range: NSRange(text.startIndex..., in: text)) != nil
    }

    /// The backend asked for a tool: run it after any earlier calls, answer, and resume the backend when it's
    /// waiting and every output is in.
    private func toolCall(_ event: [String: Any]) {
        guard let did = event["delegation_id"] as? String, let callID = event["call_id"] as? String else { return }
        let name = event["name"] as? String ?? ""
        let arguments = event["arguments"] as? String ?? "{}"
        pending[did, default: PendingDelegation()].open.insert(callID)
        if let current = computer, current.delegationID != did {
            answer(did, callID, "error: another computer task is still running. Don't call more tools; tell the user "
                   + "to say stop first.")
            return
        }
        let run = computer ?? beginRun(did)
        let previous = run.chain
        run.chain = Task { @MainActor [weak self] in
            await previous?.value
            guard let self else { return }
            let output = await self.execute(run, name, arguments)
            self.answer(did, callID, output)
        }
    }

    private func beginRun(_ did: String) -> ComputerRun {
        let run = ComputerRun(did)
        computer = run
        computerBusy = true
        let request = currentRequest()
        let card = Line(who: .computer, text: request, live: true, detail: "Starting…")
        lines.append(card)
        run.lineID = card.id
        EventLog.write("computer.start", ["model": sessionModel, "request": request, "simulated": Config.simulatedComputer])
        if !Config.simulatedComputer && !AXIsProcessTrusted() {
            AXIsProcessTrustedWithOptions(["AXTrustedCheckOptionPrompt": true] as CFDictionary)
            run.refusal = "error: Voice Computer Use doesn't have the Accessibility permission, so it can't use the computer. "
                + "Don't call more tools; tell the user to turn it on in System Settings (now open), then ask again."
            updateCard(run) { $0.detail = "Needs the Accessibility permission" }
        } else if Prefs.shared.askBeforeTask && !Config.simulatedComputer {
            updateCard(run) { $0.detail = "Waiting for your OK" }
            computerStatus = "Waiting for your OK"
            run.approval = Task { @MainActor in await Panels.askApproval(request: request, timeout: Self.approvalTimeout) }
        }
        return run
    }

    /// What the user just asked for. The final transcript (.completed) can arrive after the hand-off, so prefer the
    /// live partial transcript of the turn in progress when there is one; otherwise the last finished user turn.
    private func currentRequest() -> String {
        if let id = userLive, let live = lines.first(where: { $0.id == id })?.text
            .trimmingCharacters(in: .whitespacesAndNewlines), !live.isEmpty {
            return live
        }
        return transcript.last(where: { $0.role == "User" })?.text ?? "a task on your Mac"
    }

    private func execute(_ run: ComputerRun, _ name: String, _ arguments: String) async -> String {
        if let approval = run.approval {
            run.approval = nil
            if !(await approval.value) {
                run.refusal = "The user didn't approve the computer task, so nothing was done. Don't call more tools; "
                    + "say so in one sentence."
                updateCard(run) { $0.detail = "Not run: you didn't approve it" }
            }
        }
        if let refusal = run.refusal { return refusal }
        if run.cancel.isSet {
            run.refusal = "The user stopped the computer task. Don't call more tools; say in one sentence that you stopped."
            return run.refusal!
        }
        if run.steps >= Self.maxSteps {
            return "Step limit reached (\(Self.maxSteps)). Don't call more tools; say what you got done."
        }
        if run.tools == nil {  // the first call that runs
            let size = NSScreen.screens.first?.frame.size ?? CGSize(width: 1440, height: 900)
            let vision = Keys.voiceKey().map { Vision(key: $0, model: Config.visionModel, proxy: Config.proxy) }
            run.tools = ComputerTools(screen: Config.simulatedComputer ? SimulatedScreen() : AXScreen(screenSize: size),
                                      vision: vision)
            updateCard(run) { $0.detail = "Working · \(self.sessionModel)" }
            computerStatus = "Starting…"
            Panels.showWorking { [weak self] in self?.stopComputerTask() }
        }
        run.steps += 1
        let tools = run.tools!
        let outcome = await Task.detached { tools.run(name, arguments: arguments) }.value
        EventLog.write("computer.tool", ["name": name, "arguments": String(arguments.prefix(300)),
                                         "action": outcome.action, "elements": outcome.observed])
        if !run.cancel.isSet { computerStatus = outcome.action }
        updateCard(run) {
            $0.steps.append("• " + outcome.action)
            $0.detail = "Working · sees \(outcome.observed) elements"
        }
        if name != "read_screen" { sendProgress(run, outcome.action) }
        return outcome.output
    }

    /// A tool's output back to the backend (text only: the voice API rejects images here).
    private func answer(_ did: String, _ callID: String, _ output: String) {
        client?.send("delegation.item.create", ["item": [
            "type": "function_call_output", "call_id": callID, "output": ["type": "text", "value": output],
        ] as [String: Any]])
        pending[did]?.open.remove(callID)
        resumeIfReady(did)
    }

    private func resumeIfReady(_ did: String) {
        guard let p = pending[did], p.paused, p.open.isEmpty else { return }
        pending[did] = nil
        // Outputs went out in call order (calls run one at a time), which is how the server pairs them with calls.
        client?.send("delegation.response.create")
    }

    /// The backend paused for its tool outputs, or finished: with output_text, the voice model speaks it.
    private func delegationDone(_ event: [String: Any]) {
        guard let did = event["delegation_id"] as? String else { return }
        let status = event["status"] as? String ?? ""
        if let text = event["output_text"] as? String, !text.isEmpty {
            pending[did] = nil
            if let run = computer, run.delegationID == did {
                finishRun(run, answer: text, status: run.cancel.isSet ? "stopped" : "done")
            }
        } else if ["", "completed", "in_progress"].contains(status) {
            pending[did, default: PendingDelegation()].paused = true
            resumeIfReady(did)
        } else {  // failed, cancelled, superseded…
            pending[did] = nil
            if let run = computer, run.delegationID == did {
                let error = (event["error"] as? [String: Any])?["message"] as? String ?? ""
                finishRun(run, answer: error, status: status)
            }
        }
    }

    private func finishRun(_ run: ComputerRun, answer: String, status: String) {
        let seconds = Int(Date().timeIntervalSince(run.started).rounded())
        EventLog.write("computer.done", ["status": status, "steps": run.steps, "seconds": seconds])
        updateCard(run) {
            $0.live = false
            $0.detail = "\(status == "done" ? "Done" : status.capitalized) · \(run.steps) steps, \(seconds) s"
            if !answer.isEmpty { $0.steps.append("→ \(answer)") }
        }
        if computer === run {
            computer = nil
            computerBusy = false
            computerStatus = ""
            Panels.hideWorking()
        }
    }

    /// Quiet progress for the voice model, so it can answer "how's it going?".
    private func sendProgress(_ run: ComputerRun, _ text: String) {
        guard Date().timeIntervalSince(run.lastNote) >= Self.progressGap, client != nil else { return }
        run.lastNote = Date()
        let note = "Computer: \(text)"
        client?.send("conversation.item.create", ["item": [
            "type": "instruction", "role": "developer", "content": [["type": "input_text", "text": note]],
        ] as [String: Any]])
        lines.append(Line(who: .note, text: note, live: false))
    }

    private func updateCard(_ run: ComputerRun, _ change: (inout Line) -> Void) {
        guard let id = run.lineID, let i = lines.firstIndex(where: { $0.id == id }) else { return }
        change(&lines[i])
    }

    // MARK: - transcript lines

    private func system(_ text: String) {
        lines.append(Line(who: .system, text: text, live: false))
    }

    private func append(_ who: Line.Who, _ delta: String, to id: UUID?) -> UUID {
        if let id, let i = lines.firstIndex(where: { $0.id == id }) {
            lines[i].text += delta
            return id
        }
        let line = Line(who: who, text: delta, live: true)
        lines.append(line)
        return line.id
    }

    @discardableResult
    private func finish(_ id: inout UUID?, who: Line.Who, text: String?) -> String {
        let lineID = id ?? append(who, "", to: nil)
        id = nil
        guard let i = lines.firstIndex(where: { $0.id == lineID }) else { return text ?? "" }
        if let text, !text.isEmpty { lines[i].text = text }
        lines[i].live = false
        let final = lines[i].text
        if final.trimmingCharacters(in: .whitespaces).isEmpty { lines.remove(at: i) }
        return final
    }

    private static func loggable(_ event: [String: Any]) -> [String: Any] {
        var e = scrub(event) as? [String: Any] ?? [:]
        // session.created echoes the session; keep the log small and key-free.
        if e["session"] != nil { e["session"] = "…" }
        return e.filter { JSONSerialization.isValidJSONObject([$0.key: $0.value]) }
    }

    /// Replace audio anywhere in an event (items echo the user's recorded speech) with "…".
    private static func scrub(_ value: Any) -> Any {
        if let d = value as? [String: Any] {
            return d.reduce(into: [String: Any]()) { out, kv in out[kv.key] = kv.key == "audio" ? "…" : scrub(kv.value) }
        }
        if let a = value as? [Any] { return a.map(scrub) }
        return value
    }
}
