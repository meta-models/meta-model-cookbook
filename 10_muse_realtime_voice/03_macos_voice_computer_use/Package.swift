// swift-tools-version:5.9
// Voice Computer Use: speed-optimized voice computer use on macOS with Muse Realtime Voice.
import PackageDescription

let package = Package(
    name: "VoiceComputerUse",
    platforms: [.macOS(.v14)],
    targets: [
        .executableTarget(name: "VoiceComputerUse", path: "Sources/VoiceComputerUse"),
    ]
)
