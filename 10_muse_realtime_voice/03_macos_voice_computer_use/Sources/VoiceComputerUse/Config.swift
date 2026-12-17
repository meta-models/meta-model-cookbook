/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * All rights reserved.
 *
 * This source code is licensed under the license found in the
 * LICENSE file in the root directory of this source tree.
 */

import Foundation
import Security

/// Settings that come from the environment (for development and tests) or defaults.
enum Config {
    static let env = ProcessInfo.processInfo.environment

    static let url = URL(string: "wss://api.meta.ai/v1/voice/realtime")!
    static let model = "muse-realtime-voice-1.0"
    /// The voice the model speaks in (CUA_VOICE, such as rain: any ID from the guide's voice list). Unset: the server's default.
    static let voice = env["CUA_VOICE"].flatMap { $0.isEmpty ? nil : $0 }

    /// Unset: connect directly. Set it to send API traffic through an HTTPS proxy, such as a corporate one.
    static var proxy: URL? { env["CUA_PROXY"].flatMap { $0.isEmpty ? nil : URL(string: $0) } }

    /// The model that finds controls in a screenshot when the accessibility list falls short (CUA_VISION_MODEL).
    static var visionModel: String { env["CUA_VISION_MODEL"].flatMap { $0.isEmpty ? nil : $0 } ?? Vision.defaultModel }

    static let instructions = """
        You are a friendly voice assistant that lives in the user's Mac menu bar. Keep answers short and conversational: \
        one or two sentences unless the user asks for more.
        """

    // Test hooks: stream a 24 kHz mono 16-bit WAV instead of the microphone, start at launch,
    // keep the speakers silent, and quit after the first reply.
    static var testAudio: URL? { env["CUA_TEST_AUDIO"].map { URL(fileURLWithPath: $0) } }
    static var autostart: Bool { env["CUA_AUTOSTART"] == "1" }
    static var mutePlayback: Bool { env["CUA_MUTE"] == "1" }
    /// Quit after this many finished replies (CUA_EXIT_AFTER_REPLY=1 or 2...).
    static var exitAfterReplies: Int { Int(env["CUA_EXIT_AFTER_REPLY"] ?? "") ?? 0 }
    /// Run computer tasks on SimulatedScreen, without asking and without the Accessibility permission.
    /// CUA_DELEGATION_MODEL overrides the delegation model for a test run.
    static var simulatedComputer: Bool { env["CUA_SIMULATED_COMPUTER"] == "1" }
    static var delegationModelOverride: String? { env["CUA_DELEGATION_MODEL"] }
    /// Don't open the window at launch (tests; the menu bar icon is still there).
    static var noWindow: Bool { env["CUA_NO_WINDOW"] == "1" || autostart }

    /// Where the event log goes: CUA_LOG names a file, CUA_LOG=off turns the log off (nil).
    static var logURL: URL? {
        if let p = env["CUA_LOG"], !p.isEmpty {
            return p.lowercased() == "off" ? nil : URL(fileURLWithPath: p)
        }
        let dir = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/VoiceComputerUse")
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir.appendingPathComponent("events.log")
    }
}

/// Your Model API key lives in the login Keychain as one item (service "VoiceComputerUse", account "keys")
/// holding {"voice": ...}, read at most once per launch: each read of a protected item can prompt.
/// For development, MODEL_API_KEY in the environment or in a .env file named by CUA_ENV_FILE overrides it.
enum Keys {
    static let service = "VoiceComputerUse"
    static let account = "keys"
    private static var cache: [String: String]?
    private static let lock = NSLock()

    /// One key: it opens voice sessions, and the delegation model (computer use) runs on it too.
    static func voiceKey() -> String? {
        Config.env["MODEL_API_KEY"].flatMap { $0.isEmpty ? nil : $0 } ?? fromEnvFile("MODEL_API_KEY") ?? stored()["voice"]
    }

    /// Whether the item exists, from its attributes only: this never prompts.
    static func saved() -> Bool {
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecAttrAccount as String: account, kSecReturnAttributes as String: true]
        return SecItemCopyMatching(q as CFDictionary, nil) == errSecSuccess
    }

    /// Save the key, replacing anything stored.
    @discardableResult
    static func save(voice: String) -> Bool {
        let v = voice.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !v.isEmpty else { return false }
        let keys = ["voice": v]
        guard let data = try? JSONSerialization.data(withJSONObject: keys) else { return false }
        let base: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                   kSecAttrAccount as String: account]
        SecItemDelete(base as CFDictionary)
        var add = base
        add[kSecValueData as String] = data
        add[kSecAttrLabel as String] = "Voice Computer Use Model API key"
        let ok = SecItemAdd(add as CFDictionary, nil) == errSecSuccess
        if ok { lock.lock(); cache = keys; lock.unlock() }
        return ok
    }

    /// Read MODEL_API_KEY from a .env file into the Keychain.
    static func importEnvFile(_ url: URL) -> Bool {
        guard let voice = parseEnv(url)["MODEL_API_KEY"] else { return false }
        return save(voice: voice)
    }

    private static func stored() -> [String: String] {
        lock.lock(); defer { lock.unlock() }
        if let cache { return cache }
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecAttrAccount as String: account, kSecReturnData as String: true,
                                kSecMatchLimit as String: kSecMatchLimitOne]
        var out: CFTypeRef?
        var keys: [String: String] = [:]
        if SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data,
           let obj = try? JSONSerialization.jsonObject(with: d) as? [String: String] {
            keys = obj
        }
        cache = keys  // also when absent or denied: don't ask again this launch
        return keys
    }

    private static func fromEnvFile(_ name: String) -> String? {
        guard let path = Config.env["CUA_ENV_FILE"] else { return nil }
        return parseEnv(URL(fileURLWithPath: path))[name]
    }

    private static func parseEnv(_ url: URL) -> [String: String] {
        guard let text = try? String(contentsOf: url, encoding: .utf8) else { return [:] }
        var out: [String: String] = [:]
        for line in text.split(separator: "\n") where !line.hasPrefix("#") {
            guard let eq = line.firstIndex(of: "=") else { continue }
            let k = String(line[..<eq]).trimmingCharacters(in: .whitespaces)
            let v = String(line[line.index(after: eq)...]).trimmingCharacters(in: CharacterSet(charactersIn: " \"'\r"))
            out[k] = v
        }
        return out
    }
}

/// One JSON line per event, without the audio, for debugging and tests. It holds transcripts and screen text,
/// so only you can read the file (0600), and CUA_LOG=off turns it off.
enum EventLog {
    private static let queue = DispatchQueue(label: "voicecomputeruse.log")
    private static var handle: FileHandle? = {
        guard let url = Config.logURL else { return nil }
        let owner: [FileAttributeKey: Any] = [.posixPermissions: 0o600]
        FileManager.default.createFile(atPath: url.path, contents: nil, attributes: owner)
        try? FileManager.default.setAttributes(owner, ofItemAtPath: url.path)  // an older file may be 0644
        return try? FileHandle(forWritingTo: url)
    }()

    static func write(_ kind: String, _ fields: [String: Any] = [:]) {
        var obj = fields
        obj["_t"] = Date().timeIntervalSince1970
        obj["_kind"] = kind
        queue.async {
            guard let data = try? JSONSerialization.data(withJSONObject: obj, options: [.sortedKeys]) else { return }
            handle?.write(data + Data("\n".utf8))
        }
    }
}
