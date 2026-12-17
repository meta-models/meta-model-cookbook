#!/bin/zsh
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.
#
# Build build/VoiceComputerUse.app and sign it.
#
# It compiles with swiftc directly, so it needs only the Xcode Command Line Tools (xcode-select --install),
# not an Xcode project. It signs with the identity named in SIGN_IDENTITY if set, else with
# "Voice Computer Use Local Signing" if make-signing-identity.sh created it, else ad hoc (see README.md:
# with an ad-hoc signature, macOS asks for the Keychain and permissions again after every build).
set -euo pipefail
cd "${0:A:h}"
APP=build/VoiceComputerUse.app
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
swiftc -parse-as-library -O -target "$(uname -m)-apple-macos14.0" \
  $(find Sources/VoiceComputerUse -name "*.swift") -o "$APP/Contents/MacOS/VoiceComputerUse"
cp Resources/Info.plist "$APP/Contents/"
NAME=${SIGN_IDENTITY:-Voice Computer Use Local Signing}
IDENTITY=$(security find-identity -p codesigning 2>/dev/null | awk -v n="\"$NAME\"" 'index($0, n) {print $2; exit}')
codesign --force --sign "${IDENTITY:--}" --identifier com.example.VoiceComputerUse "$APP"
echo "Built $APP, signed $([ -n "$IDENTITY" ] && echo "with \"$NAME\"" || echo "ad hoc")"
