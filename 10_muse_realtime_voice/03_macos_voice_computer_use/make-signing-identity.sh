#!/bin/zsh
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.
#
# Create a self-signed code-signing identity, "Voice Computer Use Local Signing", in your login keychain.
#
# Why: macOS ties the saved Keychain item and the Accessibility and Microphone permissions to the app's
# signature. An ad-hoc signature changes with every build, so each build would ask again. Signed with this
# identity, every build keeps the same identity. It's only for your own machine: nobody else trusts it.
#
# Remove it later with: security delete-identity -c "Voice Computer Use Local Signing"
# (or in Keychain Access: login → My Certificates → "Voice Computer Use Local Signing" → Delete).
set -euo pipefail
NAME="Voice Computer Use Local Signing"
KEYCHAIN=${KEYCHAIN:-$HOME/Library/Keychains/login.keychain-db}
if security find-identity -p codesigning "$KEYCHAIN" 2>/dev/null | grep -q "\"$NAME\""; then
  echo "\"$NAME\" already exists."
  exit 0
fi
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/cert.cnf" <<CNF
[req]
distinguished_name = dn
x509_extensions = ext
prompt = no
[dn]
CN = $NAME
[ext]
keyUsage = critical, digitalSignature
extendedKeyUsage = critical, codeSigning
basicConstraints = critical, CA:false
CNF
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -config "$TMP/cert.cnf" \
  -keyout "$TMP/key.pem" -out "$TMP/cert.pem" 2>/dev/null
# OpenSSL 3 and later need -legacy for a PKCS#12 file the macOS keychain can read; LibreSSL (macOS's own
# openssl) and OpenSSL 1.1 don't.
LEGACY=()
if [[ $(openssl version) =~ '^OpenSSL ([0-9]+)' ]] && (( ${match[1]} >= 3 )); then LEGACY=(-legacy); fi
PASS=$(openssl rand -hex 16)
openssl pkcs12 -export "${LEGACY[@]}" -inkey "$TMP/key.pem" -in "$TMP/cert.pem" -name "$NAME" \
  -out "$TMP/identity.p12" -passout "pass:$PASS"
# -T lets codesign use the key without asking each time.
security import "$TMP/identity.p12" -k "$KEYCHAIN" -P "$PASS" -T /usr/bin/codesign
echo "Created \"$NAME\". Run ./build.sh to build and sign with it."
