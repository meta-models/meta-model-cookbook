/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 * All rights reserved.
 *
 * This source code is licensed under the license found in the
 * LICENSE file in the root directory of this source tree.
 */

import AppKit
import Carbon
import CoreGraphics

/// Mouse and keyboard input through CGEvent.
/// Posting events needs the Accessibility permission.
enum Input {
    private static let source = CGEventSource(stateID: .hidSystemState)

    // MARK: mouse

    static func click(at point: CGPoint, count: Int = 1) {
        move(to: point)
        usleep(12_000)
        for n in 1...max(1, count) {
            for type in [CGEventType.leftMouseDown, .leftMouseUp] {
                let e = CGEvent(mouseEventSource: source, mouseType: type, mouseCursorPosition: point, mouseButton: .left)
                e?.setIntegerValueField(.mouseEventClickState, value: Int64(n))
                e?.post(tap: .cghidEventTap)
                usleep(12_000)
            }
        }
    }

    static func scroll(up: Bool, at point: CGPoint, lines: Int32 = 10) {
        move(to: point)
        usleep(12_000)
        let e = CGEvent(scrollWheelEvent2Source: source, units: .line, wheelCount: 1,
                        wheel1: up ? lines : -lines, wheel2: 0, wheel3: 0)
        e?.post(tap: .cghidEventTap)
    }

    static func move(to point: CGPoint) {
        CGEvent(mouseEventSource: source, mouseType: .mouseMoved, mouseCursorPosition: point, mouseButton: .left)?
            .post(tap: .cghidEventTap)
    }

    // MARK: keyboard

    /// Press a key or shortcut such as "Return", "cmd+n", "cmd+shift+4". Letters and symbols resolve through
    /// the current keyboard layout, so "cmd+a" is Select All on AZERTY too.
    static func press(_ combo: String) throws {
        let (code, flags) = try parse(combo, layout: Layout.current())
        post(code: code, flags: flags)
    }

    /// Type text. A character the current layout can type goes as that key press (Spotlight and some system UI
    /// ignore Unicode-only events); anything else goes as a Unicode event, which works with any layout.
    static func type(_ text: String) {
        let layout = Layout.current()
        for ch in text {
            if ch == "\n" { post(code: 0x24, flags: []); continue }
            if ch == "\t" { post(code: 0x30, flags: []); continue }
            if let (code, flags) = layout[ch] {
                post(code: code, flags: flags)
                continue
            }
            let utf16 = Array(String(ch).utf16)
            for down in [true, false] {
                let e = CGEvent(keyboardEventSource: source, virtualKey: 0, keyDown: down)
                e?.keyboardSetUnicodeString(stringLength: utf16.count, unicodeString: utf16)
                e?.post(tap: .cghidEventTap)
            }
            usleep(3_000)
        }
    }

    private static func post(code: CGKeyCode, flags: CGEventFlags) {
        let down = CGEvent(keyboardEventSource: source, virtualKey: code, keyDown: true)
        down?.flags = flags
        down?.post(tap: .cghidEventTap)
        usleep(12_000)
        let up = CGEvent(keyboardEventSource: source, virtualKey: code, keyDown: false)
        up?.flags = flags
        up?.post(tap: .cghidEventTap)
        usleep(8_000)
    }

    struct KeyError: LocalizedError {
        let message: String
        var errorDescription: String? { message }
    }

    /// Parse a combo into a key code and modifiers. Named keys (Return, delete, arrows, F-keys) have fixed codes;
    /// a single character is looked up in the layout first, then in the US layout.
    static func parse(_ combo: String, layout: [Character: (CGKeyCode, CGEventFlags)] = [:]) throws -> (CGKeyCode, CGEventFlags) {
        var flags: CGEventFlags = []
        var base: String?
        for raw in combo.lowercased().split(separator: "+", omittingEmptySubsequences: false) {
            let part = raw.trimmingCharacters(in: .whitespaces)
            switch aliases[part] ?? part {
            case "cmd": flags.insert(.maskCommand)
            case "shift": flags.insert(.maskShift)
            case "ctrl": flags.insert(.maskControl)
            case "option": flags.insert(.maskAlternate)
            case "fn": flags.insert(.maskSecondaryFn)
            case "": throw KeyError(message: "malformed key combo '\(combo)'")
            default:
                if base != nil { throw KeyError(message: "only one non-modifier key allowed in '\(combo)'") }
                base = aliases[part] ?? part
            }
        }
        guard var key = base else { throw KeyError(message: "no key in '\(combo)'") }
        if key == "plus" { key = "+" }  // "+" separates keys in a combo, so it's spelled out
        if key.count > 1, let code = named[key] { return (code, flags) }
        if key.count == 1, let ch = key.first {
            if let (code, extra) = layout[ch] { return (code, flags.union(extra)) }
            if let code = usCodes[key] { return (code, flags) }
            if ch == "+" { return (0x18, flags.union(.maskShift)) }
        }
        throw KeyError(message: "unknown key '\(key)'")
    }

    /// The characters the current keyboard layout types, mapped to a key code and the modifier that types them
    /// (none or Shift), read with UCKeyTranslate. Empty when the layout has no Unicode data, such as some input
    /// methods; callers then fall back to the US layout or Unicode events.
    enum Layout {
        static func current() -> [Character: (CGKeyCode, CGEventFlags)] {
            // Text Input Sources must be read on the main thread. Tool calls run off it, so hop over.
            if Thread.isMainThread { return read() }
            return DispatchQueue.main.sync { read() }
        }

        private static func read() -> [Character: (CGKeyCode, CGEventFlags)] {
            guard let source = TISCopyCurrentKeyboardLayoutInputSource()?.takeRetainedValue(),
                  let ptr = TISGetInputSourceProperty(source, kTISPropertyUnicodeKeyLayoutData) else { return [:] }
            let data = Unmanaged<CFData>.fromOpaque(ptr).takeUnretainedValue() as Data
            var map: [Character: (CGKeyCode, CGEventFlags)] = [:]
            data.withUnsafeBytes { raw in
                guard let layout = raw.baseAddress?.assumingMemoryBound(to: UCKeyboardLayout.self) else { return }
                let shift = UInt32(shiftKey >> 8) & 0xFF
                for (state, flags) in [(UInt32(0), CGEventFlags()), (shift, CGEventFlags.maskShift)] {
                    for code in 0..<0x41 {  // the main block; the keypad comes after and only repeats digits
                        var dead: UInt32 = 0
                        var chars = [UniChar](repeating: 0, count: 4)
                        var length = 0
                        let status = UCKeyTranslate(layout, UInt16(code), UInt16(kUCKeyActionDown), state,
                                                    UInt32(LMGetKbdType()), OptionBits(kUCKeyTranslateNoDeadKeysBit),
                                                    &dead, chars.count, &length, &chars)
                        guard status == noErr, length == 1, chars[0] >= 0x20, chars[0] != 0x7F,
                              let scalar = Unicode.Scalar(chars[0]) else { continue }
                        let ch = Character(scalar)
                        if map[ch] == nil { map[ch] = (CGKeyCode(code), flags) }
                    }
                }
            }
            return map
        }
    }

    private static let aliases: [String: String] = [
        "control": "ctrl", "ctrl": "ctrl", "alt": "option", "opt": "option", "option": "option",
        "command": "cmd", "cmd": "cmd", "meta": "cmd", "super": "cmd", "win": "cmd",
        "enter": "return", "esc": "escape", "space": "space",
        // The key labelled delete on a Mac is backspace; forward delete (fn+delete) has its own names.
        "delete": "backspace", "del": "backspace", "backspace": "backspace",
        "forwarddelete": "forwarddelete", "fwddelete": "forwarddelete", "pgup": "pageup", "pgdn": "pagedown",
    ]

    /// Character keys on a US layout: the fallback when the current layout can't type a character.
    private static let usCodes: [String: CGKeyCode] = [
        "a": 0x00, "s": 0x01, "d": 0x02, "f": 0x03, "h": 0x04, "g": 0x05, "z": 0x06, "x": 0x07, "c": 0x08, "v": 0x09,
        "b": 0x0B, "q": 0x0C, "w": 0x0D, "e": 0x0E, "r": 0x0F, "y": 0x10, "t": 0x11, "o": 0x1F, "u": 0x20, "i": 0x22,
        "p": 0x23, "l": 0x25, "j": 0x26, "k": 0x28, "n": 0x2D, "m": 0x2E,
        "1": 0x12, "2": 0x13, "3": 0x14, "4": 0x15, "5": 0x17, "6": 0x16, "7": 0x1A, "8": 0x1C, "9": 0x19, "0": 0x1D,
        "=": 0x18, "-": 0x1B, "]": 0x1E, "[": 0x21, "'": 0x27, ";": 0x29, "\\": 0x2A, ",": 0x2B, "/": 0x2C, ".": 0x2F,
        "`": 0x32, " ": 0x31,
    ]

    /// Keys with names, which sit in the same place on every layout.
    private static let named: [String: CGKeyCode] = [
        "return": 0x24, "tab": 0x30, "space": 0x31, "backspace": 0x33, "escape": 0x35, "forwarddelete": 0x75,
        "home": 0x73, "end": 0x77, "pageup": 0x74, "pagedown": 0x79,
        "left": 0x7B, "right": 0x7C, "down": 0x7D, "up": 0x7E,
        "f1": 0x7A, "f2": 0x78, "f3": 0x63, "f4": 0x76, "f5": 0x60, "f6": 0x61, "f7": 0x62, "f8": 0x64,
        "f9": 0x65, "f10": 0x6D, "f11": 0x67, "f12": 0x6F,
    ]
}
