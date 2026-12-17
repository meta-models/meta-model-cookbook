/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * All rights reserved.
 *
 * This source code is licensed under the license found in the
 * LICENSE file in the root directory of this source tree.
 */

import AppKit
import ApplicationServices

/// One on-screen UI element, as the model sees it: `[id] Role "label" = "value" @x,y`.
struct Element {
    let role: String  // without the AX prefix
    let label: String
    let value: String
    let frame: CGRect  // screen points, top-left origin of the main display
    let focused: Bool
    var seen = false   // found in a screenshot by the vision fallback, not in the accessibility tree

    var center: CGPoint { CGPoint(x: frame.midX, y: frame.midY) }
}

struct Observation {
    let app: String
    let window: String
    let elements: [Element]
    let seconds: Double

    private static let clock: DateFormatter = {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_GB")
        f.dateFormat = "EEEE d MMMM yyyy, HH:mm"
        return f
    }()

    /// The element list the model reads. "Now:" stands in for the menu-bar clock a screenshot would show.
    func text(looking: Bool = false) -> String {
        var lines = ["Now: \(Self.clock.string(from: Date()))",
                     "Frontmost app: \(app)" + (window.isEmpty ? "" : ", window \"\(window)\"")]
        for (i, el) in elements.enumerated() {
            var line = "[\(i + 1)] \(el.role)"
            if !el.label.isEmpty { line += " \"\(el.label)\"" }
            if !el.value.isEmpty && el.value != el.label { line += " = \"\(el.value)\"" }
            line += " @\(Int(el.center.x.rounded())),\(Int(el.center.y.rounded()))"
            if el.focused { line += " *focused*" }
            if el.seen { line += " (seen)" }
            lines.append(line)
        }
        if elements.isEmpty {
            lines.append("(no accessible elements here: try read_screen with look=true, open_app or a keyboard shortcut, or tell the user)")
        } else if !looking && !elements.contains(where: { !["MenuBarItem", "DockItem"].contains($0.role) }) {
            lines.append("(nothing accessible in this window: read_screen with look=true finds its controls in a screenshot)")
        }
        return lines.joined(separator: "\n")
    }
}

/// What the agent reads and acts on: the real Mac (AXScreen) or a pretend one (SimulatedScreen, for tests).
protocol ComputerScreen: AnyObject {
    func observe() -> Observation
    func click(_ el: Element, double: Bool)
    func type(_ text: String)
    func key(_ keys: String) throws
    func scroll(up: Bool, over el: Element?)
    func openApp(_ name: String) -> String
    /// The frontmost window as an image, for the vision fallback.
    func screenshot() -> Result<Screenshot, LookFailure>
}

/// A pretend Mac for tests (CUA_SIMULATED_COMPUTER=1): Notes, Safari and Arcade in the Dock. Notes opens a window
/// with a New Note button and a text area. Arcade is a game that exposes nothing to accessibility: its controls are
/// only in its screenshot, so the vision fallback has to find them. Nothing touches the real screen.
final class SimulatedScreen: ComputerScreen {
    private var notesOpen = false, editing = false, body = ""
    private var arcadeOpen = false, playing = false

    /// Arcade's window, in screen points, and its buttons in the window's own points (the screenshot is scaled down,
    /// as a real one is for a wide window, so finding a button means converting from image pixels).
    static let arcadeWindow = CGRect(x: 80, y: 60, width: 1600, height: 1000)
    static let arcadeButtons: [(String, CGRect)] = [
        ("Play", CGRect(x: 175, y: 750, width: 200, height: 88)),
        ("Settings", CGRect(x: 1300, y: 50, width: 225, height: 75)),
        ("Quit", CGRect(x: 700, y: 850, width: 200, height: 75)),
    ]

    func observe() -> Observation {
        var els: [Element] = []
        func el(_ role: String, _ label: String, _ value: String = "", _ r: CGRect, focused: Bool = false) {
            els.append(Element(role: role, label: label, value: value, frame: r, focused: focused))
        }
        if arcadeOpen {
            el("MenuBarItem", "Arcade", "", CGRect(x: 40, y: 0, width: 50, height: 24))
            el("DockItem", "Notes", "", CGRect(x: 600, y: 1100, width: 50, height: 50))
            el("DockItem", "Arcade", "", CGRect(x: 720, y: 1100, width: 50, height: 50))
            return Observation(app: "Arcade", window: "Arcade", elements: els, seconds: 0)
        }
        if notesOpen {
            el("Button", "New Note", "", CGRect(x: 300, y: 80, width: 30, height: 24))
            el("TextArea", "Note body", body, CGRect(x: 400, y: 120, width: 600, height: 500), focused: editing)
        }
        el("MenuBarItem", notesOpen ? "Notes" : "Finder", "", CGRect(x: 40, y: 0, width: 50, height: 24))
        el("DockItem", "Notes", "", CGRect(x: 600, y: 860, width: 50, height: 50))
        el("DockItem", "Safari", "", CGRect(x: 660, y: 860, width: 50, height: 50))
        el("DockItem", "Arcade", "", CGRect(x: 720, y: 860, width: 50, height: 50))
        return Observation(app: notesOpen ? "Notes" : "Finder", window: notesOpen ? "Notes" : "", elements: els, seconds: 0)
    }

    func click(_ el: Element, double: Bool) {
        if arcadeOpen && el.role == "DockItem" {
            if el.label == "Notes" { arcadeOpen = false; notesOpen = true }
            return
        }
        if arcadeOpen {  // only the point matters, as on a real game
            let w = Self.arcadeWindow
            let hit = Self.arcadeButtons.first { $0.1.offsetBy(dx: w.minX, dy: w.minY).contains(el.center) }?.0
            if hit == "Play" { playing = true }
            EventLog.write("simulated.click", ["app": "Arcade", "x": Int(el.center.x), "y": Int(el.center.y),
                                               "hit": hit ?? "nothing"])
            return
        }
        if el.role == "DockItem" && el.label == "Arcade" { arcadeOpen = true; return }
        if el.role == "DockItem" && el.label == "Notes" { notesOpen = true }
        if el.label == "New Note" { editing = true; body = "" }
        if el.label == "Note body" { editing = true }
    }

    func type(_ text: String) { if editing { body += text } }
    func key(_ keys: String) throws {
        _ = try Input.parse(keys)
        if keys.lowercased() == "cmd+n" && notesOpen { editing = true; body = "" }
    }
    func scroll(up: Bool, over el: Element?) {}
    func openApp(_ name: String) -> String {
        switch name.lowercased() {
        case "notes": notesOpen = true; arcadeOpen = false; return "opened Notes"
        case "arcade": arcadeOpen = true; return "opened Arcade"
        default: return "error: no app called '\(name)' on this computer (it has Notes, Safari, Arcade)"
        }
    }

    /// Arcade's window, drawn here: its buttons, or the game once Play is pressed. Other apps expose everything to
    /// accessibility, so they have nothing extra to show.
    func screenshot() -> Result<Screenshot, LookFailure> {
        guard arcadeOpen else { return .failure("nothing in this window that the list doesn't already have") }
        let w = Self.arcadeWindow, scale = WindowCapture.maxWidth / w.width
        let size = CGSize(width: w.width * scale, height: w.height * scale)
        guard let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(size.width), pixelsHigh: Int(size.height),
                                         bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                                         colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0),
              let context = NSGraphicsContext(bitmapImageRep: rep) else { return .failure("couldn't draw the window") }
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = context
        let flip = NSAffineTransform()  // draw with a top-left origin, as screenshots are
        flip.translateX(by: 0, yBy: size.height)
        flip.scaleX(by: 1, yBy: -1)
        flip.concat()
        NSColor(calibratedRed: 0.12, green: 0.12, blue: 0.16, alpha: 1).setFill()
        NSRect(origin: .zero, size: size).fill()
        func text(_ s: String, at p: CGPoint, size: CGFloat) {
            let attrs: [NSAttributedString.Key: Any] = [.font: NSFont.boldSystemFont(ofSize: size), .foregroundColor: NSColor.white]
            NSGraphicsContext.saveGraphicsState()  // undo the flip for text, which would draw upside down
            let t = NSAffineTransform()
            t.translateX(by: p.x, yBy: p.y + size)
            t.scaleX(by: 1, yBy: -1)
            t.concat()
            (s as NSString).draw(at: .zero, withAttributes: attrs)
            NSGraphicsContext.restoreGraphicsState()
        }
        if playing {
            text("Level 1    Score 0", at: CGPoint(x: 460, y: 360), size: 44)
        } else {
            text("ARCADE", at: CGPoint(x: 520, y: 220), size: 64)
            for (label, r) in Self.arcadeButtons {
                let box = CGRect(x: r.minX * scale, y: r.minY * scale, width: r.width * scale, height: r.height * scale)
                NSColor(calibratedRed: 0.27, green: 0.47, blue: 0.86, alpha: 1).setFill()
                NSBezierPath(roundedRect: box, xRadius: 12, yRadius: 12).fill()
                text(label, at: CGPoint(x: box.minX + 22, y: box.minY + box.height / 2 - 16), size: 26)
            }
        }
        NSGraphicsContext.restoreGraphicsState()
        guard let jpeg = rep.representation(using: .jpeg, properties: [.compressionFactor: 0.8]) else {
            return .failure("couldn't encode the window")
        }
        return .success(Screenshot(jpeg: jpeg, pixelSize: size, frame: w))
    }
}

/// Reads the frontmost app's focused window, its menu bar and the Dock from the Accessibility API,
/// and acts on elements with mouse and keyboard events.
final class AXScreen: ComputerScreen {
    static let maxWindowElements = 100  // from the window; the menu bar (up to 12) and Dock (up to 40) come on top
    static let budget = 1.5  // seconds: stop walking a huge tree after this long

    static let interactive: Set<String> = [
        "AXButton", "AXTextField", "AXTextArea", "AXSearchField", "AXSecureTextField", "AXCheckBox",
        "AXRadioButton", "AXPopUpButton", "AXMenuButton", "AXComboBox", "AXLink", "AXTab", "AXSlider",
        "AXDisclosureTriangle", "AXCell", "AXDockItem", "AXMenuBarItem", "AXIncrementor",
    ]
    static let textual: Set<String> = ["AXStaticText", "AXHeading"]
    static let editable: Set<String> = ["AXTextField", "AXTextArea", "AXSearchField", "AXComboBox"]

    private let screen: CGRect
    private var manualAX: Set<pid_t> = []
    private var windowFrame: CGRect?  // the focused window at the last observation, to pick it for a screenshot

    init(screenSize: CGSize) {
        screen = CGRect(origin: .zero, size: screenSize)
    }

    func observe() -> Observation {
        let t0 = Date()
        guard let front = NSWorkspace.shared.frontmostApplication else {
            return Observation(app: "", window: "", elements: [], seconds: 0)
        }
        let pid = front.processIdentifier
        let app = AXUIElementCreateApplication(pid)
        AXUIElementSetMessagingTimeout(app, 0.5)
        if !manualAX.contains(pid) {  // Chrome and Electron apps expose web content only when asked
            AXUIElementSetAttributeValue(app, "AXManualAccessibility" as CFString, kCFBooleanTrue)
            manualAX.insert(pid)
        }
        let focused: AXUIElement? = attr(app, "AXFocusedUIElement")
        let window: AXUIElement? = attr(app, "AXFocusedWindow") ?? attr(app, "AXMainWindow")
        var elements: [Element] = []

        func offscreen(_ f: CGRect) -> Bool {
            f.maxX < 0 || f.maxY < 0 || f.minX > screen.width || f.minY > screen.height
        }

        func add(_ el: AXUIElement, _ role: String) {
            guard let f = frame(el), f.width * f.height > 0, !offscreen(f) else { return }
            var label: String = attr(el, "AXTitle") ?? ""
            if label.isEmpty { label = attr(el, "AXDescription") ?? "" }
            if label.isEmpty { label = attr(el, "AXPlaceholderValue") ?? "" }
            var value: String = role == "AXSecureTextField" ? "" : (attr(el, "AXValue") ?? "")
            if Self.textual.contains(role) {
                if label.isEmpty && value.isEmpty { return }
                if label.isEmpty { label = value; value = "" }
            }
            if !Self.editable.contains(role) && label.isEmpty && value.isEmpty { return }
            let isFocused = focused.map { CFEqual($0, el) } ?? false
            elements.append(Element(role: String(role.dropFirst(2)), label: clip(label, 80), value: clip(value, 160),
                                    frame: f, focused: isFocused))
        }

        func walk(_ el: AXUIElement, _ depth: Int) {
            if elements.count >= Self.maxWindowElements || depth > 60 || Date().timeIntervalSince(t0) > Self.budget { return }
            let role: String = attr(el, "AXRole") ?? ""
            if role == "AXMenuBar" || role == "AXMenu" { return }
            if let f = frame(el), offscreen(f) { return }  // and so are its children
            if Self.interactive.contains(role) || Self.textual.contains(role) {
                add(el, role)
                if Self.textual.contains(role) || ["AXButton", "AXLink", "AXTextField", "AXSearchField"].contains(role) {
                    return  // their children rarely add anything
                }
            }
            let children: [AXUIElement] = attr(el, "AXChildren") ?? []
            for child in children { walk(child, depth + 1) }
        }

        if let window { walk(window, 0) }
        if let menubar: AXUIElement = attr(app, "AXMenuBar") {  // top-level menus only
            let items: [AXUIElement] = attr(menubar, "AXChildren") ?? []
            for item in items.prefix(12) { add(item, "AXMenuBarItem") }
        }
        if let dock = NSRunningApplication.runningApplications(withBundleIdentifier: "com.apple.dock").first {
            let dockApp = AXUIElementCreateApplication(dock.processIdentifier)
            AXUIElementSetMessagingTimeout(dockApp, 0.5)
            let lists: [AXUIElement] = attr(dockApp, "AXChildren") ?? []
            for list in lists {
                let items: [AXUIElement] = attr(list, "AXChildren") ?? []
                for item in items.prefix(40) { add(item, "AXDockItem") }
            }
        }
        windowFrame = window.flatMap { frame($0) }
        let title: String = window.flatMap { attr($0, "AXTitle") } ?? ""
        return Observation(app: front.localizedName ?? "", window: clip(title, 80),
                           elements: elements,
                           seconds: Date().timeIntervalSince(t0))
    }

    func screenshot() -> Result<Screenshot, LookFailure> { WindowCapture.frontmostWindow(near: windowFrame) }

    // MARK: actions

    func click(_ el: Element, double: Bool) { Input.click(at: el.center, count: double ? 2 : 1) }
    func type(_ text: String) { Input.type(text) }
    func key(_ keys: String) throws { try Input.press(keys) }

    func scroll(up: Bool, over el: Element?) {
        Input.scroll(up: up, at: el?.center ?? CGPoint(x: screen.midX, y: screen.midY))
    }

    func openApp(_ name: String) -> String {
        let clean = name.unicodeScalars.filter { CharacterSet.alphanumerics.contains($0) || " .&+-_".unicodeScalars.contains($0) }
        let app = String(String.UnicodeScalarView(clean)).trimmingCharacters(in: .whitespaces)
        if app.isEmpty { return "error: no app name" }
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/open")
        p.arguments = ["-a", app]
        let err = Pipe()
        p.standardError = err
        do { try p.run() } catch { return "error: couldn't open \(app): \(error.localizedDescription)" }
        p.waitUntilExit()
        usleep(800_000)  // let it come forward
        if p.terminationStatus == 0 { return "opened \(app)" }
        let msg = String(data: err.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
        return "error: couldn't open '\(app)': \(msg.trimmingCharacters(in: .whitespacesAndNewlines).prefix(120))"
    }

    // MARK: Accessibility helpers

    private func attr<T>(_ el: AXUIElement, _ name: String) -> T? {
        var value: CFTypeRef?
        guard AXUIElementCopyAttributeValue(el, name as CFString, &value) == .success, let value else { return nil }
        if T.self == AXUIElement.self {
            guard CFGetTypeID(value) == AXUIElementGetTypeID() else { return nil }
            return (value as! AXUIElement) as? T
        }
        if T.self == [AXUIElement].self {
            return (value as? [AnyObject])?.compactMap { obj -> AXUIElement? in
                CFGetTypeID(obj) == AXUIElementGetTypeID() ? (obj as! AXUIElement) : nil
            } as? T
        }
        return value as? T
    }

    private func frame(_ el: AXUIElement) -> CGRect? {
        var p: CFTypeRef?, s: CFTypeRef?
        guard AXUIElementCopyAttributeValue(el, "AXPosition" as CFString, &p) == .success,
              AXUIElementCopyAttributeValue(el, "AXSize" as CFString, &s) == .success,
              let p, let s, CFGetTypeID(p) == AXValueGetTypeID(), CFGetTypeID(s) == AXValueGetTypeID()
        else { return nil }
        var point = CGPoint.zero, size = CGSize.zero
        guard AXValueGetValue(p as! AXValue, .cgPoint, &point), AXValueGetValue(s as! AXValue, .cgSize, &size)
        else { return nil }
        return CGRect(origin: point, size: size)
    }

    private func clip(_ text: String, _ n: Int) -> String {
        let flat = text.split(whereSeparator: { $0.isWhitespace }).joined(separator: " ")
        return flat.count <= n ? flat : String(flat.prefix(n - 1)) + "…"
    }
}
