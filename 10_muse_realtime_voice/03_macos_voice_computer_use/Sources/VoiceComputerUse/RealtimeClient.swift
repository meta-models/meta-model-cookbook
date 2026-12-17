/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * All rights reserved.
 *
 * This source code is licensed under the license found in the
 * LICENSE file in the root directory of this source tree.
 */

import Foundation

/// One Muse Realtime Voice session over a WebSocket.
///
/// The first frame is the handshake itself. Every later frame, both ways, is an envelope:
/// {"event_id", "type", "message": {"type", ...fields}}.
final class RealtimeClient: NSObject, URLSessionWebSocketDelegate, @unchecked Sendable {
    var onEvent: (([String: Any]) -> Void)?
    var onClose: ((String) -> Void)?

    private let url: URL
    private var session: URLSession!
    private var task: URLSessionWebSocketTask?
    private var closed = false
    private let lock = NSLock()

    init(url: URL, proxy: URL?) {
        self.url = url
        super.init()
        let config = URLSessionConfiguration.ephemeral
        if let proxy, let host = proxy.host {
            let port = proxy.port ?? 80
            config.connectionProxyDictionary = [
                "HTTPSEnable": 1, "HTTPSProxy": host, "HTTPSPort": port,
                "HTTPEnable": 1, "HTTPProxy": host, "HTTPPort": port,
            ]
        }
        session = URLSession(configuration: config, delegate: self, delegateQueue: nil)
    }

    func connect(handshake: [String: Any]) {
        let t = session.webSocketTask(with: url)
        t.maximumMessageSize = 16 << 20
        task = t
        t.resume()
        sendJSON(handshake)
        receive()
    }

    func send(_ type: String, _ fields: [String: Any] = [:]) {
        var message = fields
        message["type"] = type
        let id = "evt_" + UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased()
        sendJSON(["event_id": id, "type": type, "message": message])
    }

    func close() {
        guard markClosed() else { return }
        task?.cancel(with: .normalClosure, reason: nil)
        task = nil
        session.invalidateAndCancel()
    }

    // MARK: - private

    private func sendJSON(_ obj: [String: Any]) {
        guard let data = try? JSONSerialization.data(withJSONObject: obj),
              let text = String(data: data, encoding: .utf8) else { return }
        task?.send(.string(text)) { [weak self] error in
            if let error { self?.finish("send failed: \(error.localizedDescription)") }
        }
    }

    private func receive() {
        task?.receive { [weak self] result in
            guard let self else { return }
            switch result {
            case .failure(let error):
                self.finish(error.localizedDescription)
            case .success(let message):
                var data: Data?
                switch message {
                case .string(let s): data = Data(s.utf8)
                case .data(let d): data = d
                @unknown default: break
                }
                if let data, let frame = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
                    var event = (frame["message"] as? [String: Any]) ?? [:]
                    if event["type"] == nil { event["type"] = frame["type"] }
                    self.onEvent?(event)
                }
                self.receive()
            }
        }
    }

    private func markClosed() -> Bool {
        lock.lock(); defer { lock.unlock() }
        if closed { return false }
        closed = true
        return true
    }

    private func finish(_ why: String) {
        guard markClosed() else { return }
        onClose?(why)
    }

    func urlSession(_ session: URLSession, webSocketTask: URLSessionWebSocketTask,
                    didCloseWith closeCode: URLSessionWebSocketTask.CloseCode, reason: Data?) {
        let text = reason.flatMap { String(data: $0, encoding: .utf8) } ?? ""
        finish("closed (\(closeCode.rawValue)) \(text)")
    }
}
