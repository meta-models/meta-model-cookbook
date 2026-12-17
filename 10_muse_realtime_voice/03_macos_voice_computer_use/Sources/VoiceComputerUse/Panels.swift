/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * All rights reserved.
 *
 * This source code is licensed under the license found in the
 * LICENSE file in the root directory of this source tree.
 */

import AppKit
import SwiftUI

/// Saved settings.
final class Prefs: ObservableObject {
    static let shared = Prefs()
    private let d = UserDefaults.standard

    @Published var computerUse: Bool { didSet { d.set(computerUse, forKey: "computerUse") } }
    @Published var askBeforeTask: Bool { didSet { d.set(askBeforeTask, forKey: "askBeforeTask") } }
    /// The delegation backend's model, typed in Settings. Empty: the server's default model.
    @Published var delegationModel: String { didSet { d.set(delegationModel, forKey: "delegationModel") } }

    /// The model to send, if any: a test override, else the setting, trimmed.
    var delegationModelToSend: String? {
        let m = (Config.delegationModelOverride ?? delegationModel).trimmingCharacters(in: .whitespacesAndNewlines)
        return m.isEmpty ? nil : m
    }

    private init() {
        d.register(defaults: ["computerUse": true, "askBeforeTask": true, "delegationModel": ComputerTools.defaultModel])
        computerUse = d.bool(forKey: "computerUse")
        askBeforeTask = d.bool(forKey: "askBeforeTask")
        delegationModel = d.string(forKey: "delegationModel") ?? ComputerTools.defaultModel
    }
}

/// Small floating panels: a toast under the menu bar icon, the approval prompt for computer tasks,
/// and the "using your Mac" pill while a task runs.
@MainActor
enum Panels {
    private static var toastPanel: NSPanel?
    private static var toastHide: DispatchWorkItem?
    private static var approvalPanel: NSPanel?
    private static var pill: NSPanel?

    /// The menu bar icon's frame, to point at it.
    static func statusItemFrame() -> NSRect? {
        NSApp.windows.first { String(describing: type(of: $0)).contains("NSStatusBarWindow") && $0.isVisible }?.frame
    }

    /// A short message just under the menu bar icon, with an arrow pointing up at it.
    static func toast(_ text: String, detail: String? = nil, seconds: Double = 3) {
        toastHide?.cancel()
        toastPanel?.orderOut(nil)
        let p = make(ToastView(text: text, detail: detail), interactive: false)
        let size = p.frame.size
        let screen = NSScreen.main?.frame ?? .zero
        if let item = statusItemFrame() {
            let x = min(max(item.midX - size.width / 2, screen.minX + 8), screen.maxX - size.width - 8)
            p.setFrameOrigin(NSPoint(x: x, y: item.minY - size.height))
        } else if let visible = NSScreen.main?.visibleFrame {
            p.setFrameOrigin(NSPoint(x: visible.maxX - size.width - 12, y: visible.maxY - size.height - 4))
        }
        p.orderFrontRegardless()
        toastPanel = p
        let work = DispatchWorkItem { p.orderOut(nil) }
        toastHide = work
        DispatchQueue.main.asyncAfter(deadline: .now() + seconds, execute: work)
    }

    /// Ask before a computer task touches this Mac. No answer within `timeout` counts as no.
    static func askApproval(request: String, timeout: Double) async -> Bool {
        await withCheckedContinuation { continuation in
            var answered = false
            let answer: (Bool) -> Void = { ok in
                guard !answered else { return }
                answered = true
                approvalPanel?.orderOut(nil)
                approvalPanel = nil
                continuation.resume(returning: ok)
            }
            let p = make(ApprovalView(request: request, onAnswer: answer), interactive: true)
            placeTopCentre(p, below: 90)
            p.orderFrontRegardless()
            approvalPanel = p
            NSSound(named: "Ping")?.play()
            DispatchQueue.main.asyncAfter(deadline: .now() + timeout) { answer(false) }
        }
    }

    static func showWorking(onStop: @escaping () -> Void) {
        pill?.orderOut(nil)
        let p = make(WorkingPill(session: VoiceSession.shared, onStop: onStop), interactive: true)
        placeTopCentre(p, below: 36)
        p.orderFrontRegardless()
        pill = p
    }

    static func hideWorking() {
        pill?.orderOut(nil)
        pill = nil
    }

    private static func placeTopCentre(_ p: NSPanel, below: CGFloat) {
        guard let visible = NSScreen.main?.visibleFrame else { return }
        p.setFrameOrigin(NSPoint(x: visible.midX - p.frame.width / 2, y: visible.maxY - p.frame.height - below + 30))
    }

    private static func make<V: View>(_ view: V, interactive: Bool) -> NSPanel {
        let hosting = NSHostingView(rootView: view)
        let size = hosting.fittingSize
        let p = NSPanel(contentRect: NSRect(origin: .zero, size: size),
                        styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        p.contentView = hosting
        p.isOpaque = false
        p.backgroundColor = .clear
        p.hasShadow = true
        p.level = .statusBar
        p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
        p.ignoresMouseEvents = !interactive
        p.isReleasedWhenClosed = false
        p.hidesOnDeactivate = false
        return p
    }
}

private struct ToastView: View {
    let text: String
    let detail: String?

    var body: some View {
        VStack(spacing: 0) {
            Image(systemName: "arrowtriangle.up.fill")
                .font(.system(size: 16))
                .foregroundStyle(Color(nsColor: .windowBackgroundColor))
                .offset(y: 4)
            VStack(alignment: .leading, spacing: 3) {
                Text(text).font(.headline)
                if let detail { Text(detail).font(.callout).foregroundStyle(.secondary) }
            }
            .padding(.horizontal, 14).padding(.vertical, 10)
            .background(Color(nsColor: .windowBackgroundColor), in: RoundedRectangle(cornerRadius: 10))
            .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.secondary.opacity(0.3)))
        }
        .padding(8)
        .fixedSize()
    }
}

private struct ApprovalView: View {
    let request: String
    let onAnswer: (Bool) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Label("Voice Computer Use wants to use your Mac", systemImage: "desktopcomputer").font(.headline)
            Text("“\(request)”").font(.body).lineLimit(4).frame(maxWidth: 380, alignment: .leading)
            Text("It will click and type in your apps. Say “stop” or press Stop at any time.")
                .font(.caption).foregroundStyle(.secondary)
            HStack {
                Spacer()
                Button("Cancel") { onAnswer(false) }
                Button("Run on this Mac") { onAnswer(true) }.keyboardShortcut(.defaultAction)
            }
        }
        .padding(16)
        .frame(width: 420)
        .background(Color(nsColor: .windowBackgroundColor), in: RoundedRectangle(cornerRadius: 12))
        .overlay(RoundedRectangle(cornerRadius: 12).stroke(Color.accentColor.opacity(0.6), lineWidth: 1.5))
        .padding(8)
    }
}

private struct WorkingPill: View {
    @ObservedObject var session: VoiceSession
    let onStop: () -> Void

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: "cursorarrow.click.2").foregroundStyle(Color.accentColor)
            VStack(alignment: .leading, spacing: 1) {
                Text("Voice Computer Use is using your Mac").font(.callout.weight(.semibold))
                Text(session.computerStatus.isEmpty ? "Say “stop” to cancel" : session.computerStatus)
                    .font(.caption).foregroundStyle(.secondary).lineLimit(1)
            }
            .frame(width: 290, alignment: .leading)
            Button("Stop", action: onStop)
        }
        .padding(.horizontal, 14).padding(.vertical, 8)
        .background(Color(nsColor: .windowBackgroundColor), in: Capsule())
        .overlay(Capsule().stroke(Color.accentColor.opacity(0.6), lineWidth: 1.5))
        .padding(8)
    }
}

/// The app's regular window. While it's open the app has a Dock icon; closed, it lives in the menu bar.
@MainActor
final class MainWindow: NSObject, NSWindowDelegate {
    static let shared = MainWindow()
    private var window: NSWindow?

    func show() {
        if window == nil {
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 520, height: 660),
                             styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
            w.title = "Voice Computer Use"
            w.contentView = NSHostingView(rootView: MainView()
                .environmentObject(VoiceSession.shared).environmentObject(Prefs.shared))
            w.isReleasedWhenClosed = false
            w.minSize = NSSize(width: 420, height: 420)
            w.delegate = self
            w.center()
            w.setFrameAutosaveName("VoiceComputerUseMain")
            window = w
        }
        NSApp.setActivationPolicy(.regular)
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func windowWillClose(_ notification: Notification) {
        NSApp.setActivationPolicy(.accessory)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) {
            Panels.toast("Voice Computer Use is still running up here",
                         detail: "Click the icon or press ⌃⌥Space to talk. Quit from its menu.", seconds: 5)
        }
    }
}
