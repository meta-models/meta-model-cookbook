/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * All rights reserved.
 *
 * This source code is licensed under the license found in the
 * LICENSE file in the root directory of this source tree.
 */

import AppKit
import ApplicationServices
import Carbon.HIToolbox
import SwiftUI

@main
struct VoiceComputerUseApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @StateObject private var session = VoiceSession.shared

    var body: some Scene {
        MenuBarExtra {
            PopoverView().environmentObject(session).environmentObject(Prefs.shared)
        } label: {
            Image(systemName: menuIcon)
        }
        .menuBarExtraStyle(.window)

        Settings { SettingsView().environmentObject(Prefs.shared) }
    }

    private var menuIcon: String {
        if session.computerBusy { return "cursorarrow.click.2" }
        if session.micMuted && session.active { return "mic.slash.circle" }
        return session.phase.symbol
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    private var hotkey: Hotkey?

    func applicationDidFinishLaunching(_ notification: Notification) {
        // ⌃⌥Space starts or ends the conversation from anywhere.
        hotkey = Hotkey(keyCode: UInt32(kVK_Space), modifiers: UInt32(controlKey | optionKey)) {
            Task { @MainActor in VoiceSession.shared.toggle() }
        }
        Task { @MainActor in
            if !Config.noWindow { MainWindow.shared.show() }
            // Point at the menu bar icon, so it's clear where the app lives.
            try? await Task.sleep(nanoseconds: 700_000_000)
            Panels.toast("Voice Computer Use lives up here", detail: "Click the icon, or press ⌃⌥Space to talk from anywhere.",
                         seconds: 6)
            if Config.autostart { VoiceSession.shared.start() }
        }
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        Task { @MainActor in MainWindow.shared.show() }
        return false
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }
}

/// A system-wide hotkey through Carbon, which needs no Accessibility permission.
final class Hotkey {
    private var ref: EventHotKeyRef?
    private static var action: (() -> Void)?

    init(keyCode: UInt32, modifiers: UInt32, action: @escaping () -> Void) {
        Hotkey.action = action
        var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { _, _, _ in
            Hotkey.action?()
            return noErr
        }, 1, &spec, nil, nil)
        let id = EventHotKeyID(signature: OSType(0x5643_5541), id: 1)  // "VCUA"
        RegisterEventHotKey(keyCode, modifiers, id, GetApplicationEventTarget(), 0, &ref)
    }

    deinit { if let ref { UnregisterEventHotKey(ref) } }
}

// MARK: - shared views

struct StatusHeader: View {
    @EnvironmentObject var session: VoiceSession

    var body: some View {
        HStack {
            Image(systemName: session.computerBusy ? "cursorarrow.click.2" : session.phase.symbol)
                .foregroundStyle(session.active ? Color.green : Color.secondary)
            Text(session.computerBusy ? "Using your Mac" : session.phase.label).font(.headline)
            Spacer()
            if session.computerBusy {
                Button("Stop task") { session.stopComputerTask() }
            }
            if session.active {
                Toggle(isOn: $session.micMuted) { Image(systemName: session.micMuted ? "mic.slash" : "mic") }
                    .toggleStyle(.button)
                    .help(session.micMuted ? "Unmute the microphone" : "Mute the microphone")
            }
            Button(session.active ? "End" : "Start") { session.toggle() }
                .keyboardShortcut(.defaultAction)
        }
    }
}

struct ConversationList: View {
    @EnvironmentObject var session: VoiceSession

    var body: some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 6) {
                    if session.lines.isEmpty {
                        Text("Press Start or ⌃⌥Space and talk. Ask it to do something on your Mac, like “open Notes and "
                             + "start a shopping list”.")
                            .font(.callout).foregroundStyle(.secondary).padding(.top, 20)
                            .frame(maxWidth: .infinity)
                            .multilineTextAlignment(.center)
                    }
                    ForEach(session.lines) { line in
                        LineView(line: line).id(line.id)
                    }
                }
                .padding(.vertical, 6)
            }
            .onChange(of: session.lines) { _, lines in
                if let last = lines.last { proxy.scrollTo(last.id, anchor: .bottom) }
            }
        }
    }
}

struct LineView: View {
    let line: Line

    var body: some View {
        switch line.who {
        case .system:
            Text(line.text).font(.caption).foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .center)
                .multilineTextAlignment(.center)
        case .note:
            Label(line.text, systemImage: "text.bubble")
                .font(.caption).foregroundStyle(.secondary)
                .help("A developer note to the voice model (not spoken)")
        case .computer:
            ComputerCard(line: line)
        case .you, .model:
            let you = line.who == .you
            HStack {
                if you { Spacer(minLength: 40) }
                Text(line.text + (line.live ? " …" : ""))
                    .textSelection(.enabled)
                    .padding(.horizontal, 10).padding(.vertical, 6)
                    .background(you ? Color.accentColor.opacity(0.85) : Color.secondary.opacity(0.15),
                                in: RoundedRectangle(cornerRadius: 12))
                    .foregroundStyle(you ? Color.white : Color.primary)
                if !you { Spacer(minLength: 40) }
            }
        }
    }
}

struct ComputerCard: View {
    let line: Line

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Image(systemName: "desktopcomputer")
                Text("Computer task").font(.caption.weight(.semibold))
                Spacer()
                if line.live { ProgressView().controlSize(.small) }
            }
            Text("“\(line.text)”").font(.callout).lineLimit(3)
            Text(line.detail).font(.caption).foregroundStyle(.secondary)
            if !line.steps.isEmpty {
                VStack(alignment: .leading, spacing: 2) {
                    ForEach(Array(line.steps.suffix(10).enumerated()), id: \.offset) { _, step in
                        Text(step).font(.system(.caption, design: .monospaced)).lineLimit(2)
                    }
                }
                .textSelection(.enabled)
            }
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.purple.opacity(0.08), in: RoundedRectangle(cornerRadius: 10))
        .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.purple.opacity(0.35)))
    }
}

struct PopoverView: View {
    @EnvironmentObject var session: VoiceSession

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            StatusHeader()
            ConversationList().frame(height: 300)
            Divider()
            HStack {
                Text("⌃⌥Space to start or end").font(.caption).foregroundStyle(.secondary)
                Spacer()
                Button("Open window") { MainWindow.shared.show() }
                SettingsLink { Text("Settings…") }
                    .simultaneousGesture(TapGesture().onEnded { NSApp.activate(ignoringOtherApps: true) })
                Button("Quit") { NSApp.terminate(nil) }
            }
            .font(.caption)
        }
        .padding(12)
        .frame(width: 380)
    }
}

struct MainView: View {
    @EnvironmentObject var session: VoiceSession
    @EnvironmentObject var prefs: Prefs

    var body: some View {
        VStack(spacing: 0) {
            StatusHeader().padding(12)
            Divider()
            ConversationList().padding(.horizontal, 12)
            Divider()
            VStack(spacing: 8) {
                HStack(spacing: 14) {
                    Toggle("Computer use", isOn: $prefs.computerUse)
                        .help("Lets the voice model hand tasks to an agent that uses this Mac. Applies from the next conversation.")
                    Toggle("Ask before each task", isOn: $prefs.askBeforeTask).disabled(!prefs.computerUse)
                    Spacer()
                    SettingsLink { Text("Settings…") }
                }
                .font(.caption)
                Text("Also in your menu bar: click the icon, or press ⌃⌥Space from anywhere. Closing this window keeps it running there.")
                    .font(.caption2).foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .leading)
            }
            .padding(12)
        }
        .frame(minWidth: 420, minHeight: 420)
    }
}

// MARK: - settings

/// The settings form's fields. (An ObservableObject rather than @State: in the Command Line Tools SDK
/// @State is a macro whose plugin ships only with Xcode.)
final class SettingsModel: ObservableObject {
    @Published var voiceKey = ""
    @Published var status = ""
    @Published var accessibility = AXIsProcessTrusted()
    @Published var screenRecording = CGPreflightScreenCaptureAccess()

    func refresh() {
        accessibility = AXIsProcessTrusted()
        screenRecording = CGPreflightScreenCaptureAccess()
    }
}

struct SettingsView: View {
    @EnvironmentObject var prefs: Prefs
    @StateObject private var model = SettingsModel()

    var body: some View {
        Form {
            Section {
                SecureField("Model API key", text: $model.voiceKey)
                HStack {
                    Button("Save") {
                        let ok = Keys.save(voice: model.voiceKey)
                        model.voiceKey = ""
                        model.status = ok ? "Saved to your Keychain." : "Paste a key first."
                    }
                    Button("Import from .env file…") { importEnv() }
                }
                if !model.status.isEmpty { Text(model.status).font(.caption) }
            } header: {
                Text("Model API key")
            } footer: {
                Text(keyStatus).font(.caption).foregroundStyle(.secondary)
            }

            Section {
                Toggle("Let the voice model use this Mac", isOn: $prefs.computerUse)
                Toggle("Ask before each task", isOn: $prefs.askBeforeTask).disabled(!prefs.computerUse)
                TextField("Delegation model", text: $prefs.delegationModel, prompt: Text(ComputerTools.defaultModel))
                    .disabled(!prefs.computerUse)
                permissionRow("Accessibility", granted: model.accessibility,
                              why: "Needed to read the screen's controls and to click and type.") {
                    AXIsProcessTrustedWithOptions(["AXTrustedCheckOptionPrompt": true] as CFDictionary)
                    openPrivacy("Privacy_Accessibility")
                }
                permissionRow("Screen Recording", granted: model.screenRecording,
                              why: "Optional: lets the agent look at a screenshot when an app's controls aren't in the "
                                  + "accessibility tree, such as a game. Reopen the app after allowing it.") {
                    _ = CGRequestScreenCaptureAccess()
                    openPrivacy("Privacy_ScreenCapture")
                }
            } header: {
                Text("Computer use")
            } footer: {
                Text("The voice model hands tasks to the delegation model, which works through the screen's controls "
                     + "(the accessibility tree) with tools this app runs. When an app's controls aren't there, it can "
                     + "ask to look: Muse Ember finds them in a screenshot of the window. Leave the model empty for "
                     + "the server's default. Changes apply from the next conversation.")
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
        .formStyle(.grouped)
        .frame(width: 500)
        .onAppear {
            NSApp.activate(ignoringOtherApps: true)
            model.refresh()
        }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            model.refresh()
        }
    }

    private func permissionRow(_ name: String, granted: Bool, why: String, request: @escaping () -> Void) -> some View {
        HStack {
            Image(systemName: granted ? "checkmark.circle.fill" : "exclamationmark.circle")
                .foregroundStyle(granted ? Color.green : Color.orange)
            VStack(alignment: .leading) {
                Text(name)
                Text(why).font(.caption).foregroundStyle(.secondary)
            }
            Spacer()
            if !granted { Button("Allow…", action: request) }
        }
    }

    private func openPrivacy(_ pane: String) {
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?\(pane)") {
            NSWorkspace.shared.open(url)
        }
    }

    private var keyStatus: String {
        // Attributes only, so opening Settings never triggers a Keychain prompt.
        (Keys.saved() ? "A key is saved" : "No key saved yet") + " in your login Keychain. It's never shown here."
    }

    private func importEnv() {
        let panel = NSOpenPanel()
        panel.showsHiddenFiles = true
        panel.canChooseDirectories = false
        panel.message = "Choose a .env file with MODEL_API_KEY"
        guard panel.runModal() == .OK, let url = panel.url else { return }
        model.status = Keys.importEnvFile(url) ? "Imported the key." : "No MODEL_API_KEY in that file."
    }
}
