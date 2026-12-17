/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * All rights reserved.
 *
 * This source code is licensed under the license found in the
 * LICENSE file in the root directory of this source tree.
 */

import AVFoundation

/// Microphone in and speech out, both 24 kHz mono 16-bit PCM on the wire.
///
/// Both run on one AVAudioEngine with Apple's voice processing turned on, so the model's own voice is
/// cancelled from the microphone.
final class AudioIO {
    /// 40 ms of 24 kHz PCM16 (1,920 bytes) at a time.
    var onChunk: ((Data) -> Void)?
    var micMuted = false

    private let engine = AVAudioEngine()
    private let player = AVAudioPlayerNode()
    private let playFormat = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 24_000, channels: 1, interleaved: false)!
    private let sendFormat = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 24_000, channels: 1, interleaved: true)!
    private var converter: AVAudioConverter?
    private var pending = Data()
    private var usingMic = false
    static let chunkBytes = 1_920

    /// voiceProcessing: Apple's echo cancellation. It fails to start (-10875) with some multichannel outputs,
    /// such as the Studio Display's 8-channel speakers; the caller then tries again without it.
    func start(useMic: Bool, mutePlayback: Bool, voiceProcessing: Bool = true) throws {
        usingMic = useMic
        if useMic {
            let input = engine.inputNode
            if voiceProcessing {
                try input.setVoiceProcessingEnabled(true)
                // Voice processing turns other apps' audio down while it runs; keep that to a minimum.
                input.voiceProcessingOtherAudioDuckingConfiguration = .init(enableAdvancedDucking: false, duckingLevel: .min)
                // Ask for stereo out, in case the output device has more channels than voice processing handles.
                let outRate = engine.outputNode.outputFormat(forBus: 0).sampleRate
                if let stereo = AVAudioFormat(standardFormatWithSampleRate: outRate > 0 ? outRate : 48_000, channels: 2) {
                    engine.connect(engine.mainMixerNode, to: engine.outputNode, format: stereo)
                }
            }
            let inFormat = input.outputFormat(forBus: 0)
            let mono = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: inFormat.sampleRate, channels: 1, interleaved: false)!
            converter = AVAudioConverter(from: mono, to: sendFormat)
            EventLog.write("audio.input", ["rate": inFormat.sampleRate, "channels": inFormat.channelCount,
                                           "voice_processing": voiceProcessing])
            input.installTap(onBus: 0, bufferSize: 2_048, format: inFormat) { [weak self] buffer, _ in
                self?.capture(buffer, mono: mono)
            }
        }
        engine.attach(player)
        engine.connect(player, to: engine.mainMixerNode, format: playFormat)
        player.volume = mutePlayback ? 0 : 1
        engine.prepare()
        try engine.start()
        player.play()
    }

    func stop() {
        if usingMic { engine.inputNode.removeTap(onBus: 0) }
        player.stop()
        engine.stop()
    }

    /// Queue one `response.output_audio.delta` (base64 PCM16) for playback.
    func play(base64: String) {
        guard let data = Data(base64Encoded: base64), data.count >= 2 else { return }
        let frames = data.count / 2
        guard let buffer = AVAudioPCMBuffer(pcmFormat: playFormat, frameCapacity: AVAudioFrameCount(frames)) else { return }
        buffer.frameLength = AVAudioFrameCount(frames)
        let out = buffer.floatChannelData![0]
        data.withUnsafeBytes { raw in
            let samples = raw.bindMemory(to: Int16.self)
            for i in 0..<frames { out[i] = Float(Int16(littleEndian: samples[i])) / 32_768 }
        }
        player.scheduleBuffer(buffer)
    }

    /// Drop whatever is queued (the user started talking over the reply).
    func flush() {
        player.stop()
        player.play()
    }

    private func capture(_ buffer: AVAudioPCMBuffer, mono: AVAudioFormat) {
        guard !micMuted, let converter, let src = buffer.floatChannelData else { return }
        let n = Int(buffer.frameLength)
        guard n > 0, let monoBuf = AVAudioPCMBuffer(pcmFormat: mono, frameCapacity: AVAudioFrameCount(n)) else { return }
        monoBuf.frameLength = AVAudioFrameCount(n)
        monoBuf.floatChannelData![0].update(from: src[0], count: n)  // first channel: the processed voice
        let capacity = AVAudioFrameCount(Double(n) * 24_000 / mono.sampleRate) + 64
        guard let out = AVAudioPCMBuffer(pcmFormat: sendFormat, frameCapacity: capacity) else { return }
        var fed = false
        var error: NSError?
        converter.convert(to: out, error: &error) { _, status in
            if fed { status.pointee = .noDataNow; return nil }
            fed = true
            status.pointee = .haveData
            return monoBuf
        }
        guard out.frameLength > 0, let p = out.int16ChannelData else { return }
        pending.append(Data(bytes: p[0], count: Int(out.frameLength) * 2))
        while pending.count >= Self.chunkBytes {
            onChunk?(Data(pending.prefix(Self.chunkBytes)))
            pending.removeFirst(Self.chunkBytes)
        }
    }
}

/// Streams a WAV file (24 kHz mono 16-bit) in real time instead of the microphone, then silence.
final class TestAudioSource {
    private var timer: DispatchSourceTimer?

    /// url nil: silence only.
    func start(_ url: URL?, onChunk: @escaping (Data) -> Void) throws {
        let pcm = try url.map { try Self.pcm(from: Data(contentsOf: $0)) } ?? Data()
        var offset = 0
        let t = DispatchSource.makeTimerSource(queue: DispatchQueue(label: "voicecomputeruse.testaudio"))
        t.schedule(deadline: .now() + 0.5, repeating: .milliseconds(40))
        t.setEventHandler {
            if offset < pcm.count {
                let end = min(offset + AudioIO.chunkBytes, pcm.count)
                onChunk(pcm.subdata(in: offset..<end))
                offset = end
            } else {
                onChunk(Data(count: AudioIO.chunkBytes))  // keep the stream going, as a quiet mic would
            }
        }
        t.resume()
        timer = t
    }

    func stop() { timer?.cancel(); timer = nil }

    /// The `data` chunk of a RIFF/WAVE file.
    static func pcm(from wav: Data) throws -> Data {
        var i = 12
        while i + 8 <= wav.count {
            let id = String(data: wav.subdata(in: i..<i + 4), encoding: .ascii)
            let size = Int(wav.subdata(in: i + 4..<i + 8).withUnsafeBytes { $0.loadUnaligned(as: UInt32.self).littleEndian })
            if id == "data" { return wav.subdata(in: i + 8..<min(i + 8 + size, wav.count)) }
            i += 8 + size + (size & 1)
        }
        throw NSError(domain: "VoiceComputerUse", code: 1, userInfo: [NSLocalizedDescriptionKey: "No data chunk in the WAV file"])
    }
}
