#!/usr/bin/env bash
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

# Launch Muse Code for the Python-to-Rust port. Run from the workspace root (~/pygments-port).
#
# Default (solo Muse Ember 1.1):
#   cd ~/pygments-port && bash <recipe>/launch/launch.sh
#
# Multi-agent mode (earlier Muse Wonder planner + Muse Ember port-workers recipe):
#   PLANNER_MODEL=muse-wonder-1.0 bash <recipe>/launch/launch.sh
#
# Environment variables:
#   EMBER_MODEL     default muse-ember-1.1 (used as the solo agent, or as port-workers in multi-agent mode)
#   EFFORT          default max (solo mode) or high (planner in multi-agent mode)
#   PLANNER_MODEL   unset for solo mode; set e.g. muse-wonder-1.0 to run the multi-agent recipe
#   MODEL_API_KEY   optional: export to use a Model API key instead of `muse login`
set -euo pipefail
PKG=$(cd "$(dirname "$0")/.." && pwd)

EMBER_MODEL="${EMBER_MODEL:-muse-ember-1.1}"
PLANNER_MODEL="${PLANNER_MODEL:-}"

[ -d pygments ] || { echo "run from the workspace root (pygments/ not found)" >&2; exit 1; }

# Muse Code gets a clean environment (env -i): only the names collected here reach it,
# so other tokens and credentials in your shell stay out. MUSE_NO_AUTO_UPDATE and XDG_*
# pass through when set.
CLEAN_ENV=(HOME="$HOME" PATH="$PATH" TERM="${TERM:-xterm-256color}" LANG="${LANG:-C.UTF-8}" CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-8}")
[ -z "${MODEL_API_KEY:-}" ] || CLEAN_ENV+=(META_API_KEY="$MODEL_API_KEY")
for v in MUSE_NO_AUTO_UPDATE $(compgen -e XDG_); do
  [ -z "${!v+x}" ] || CLEAN_ENV+=("$v=${!v}")
done

if [ -n "$PLANNER_MODEL" ]; then
  [ -f pygments-rs/Cargo.toml ] || { echo "multi-agent mode expects the prebuilt starter-kit (pygments-rs/Cargo.toml not found)" >&2; exit 1; }
  EFFORT="${EFFORT:-high}"
  AGENTS=$(EMBER_MODEL="$EMBER_MODEL" python3 - "$PKG/agents/agents.json" <<'EOF'
import json, os, sys
cfg = json.load(open(sys.argv[1]))
for v in cfg.values():
    v["model"] = os.environ["EMBER_MODEL"]
print(json.dumps(cfg))
EOF
  )
  exec env -i "${CLEAN_ENV[@]}" \
    muse --model "$PLANNER_MODEL" --reasoning-effort "$EFFORT" --agents "$AGENTS" \
    -c agents.execution_capacity=17 -c 'run.workflow_trigger_mode="off"' \
    --parallel-tool-calls --sandbox-network restricted --trust-workspace --approval-mode never
else
  EFFORT="${EFFORT:-max}"
  # Solo mode starts from an empty workspace and downloads Cargo crates as it builds its engine,
  # so it runs with network access, as the reference runs did (see SETUP.md).
  exec env -i "${CLEAN_ENV[@]}" \
    muse --model "$EMBER_MODEL" --reasoning-effort "$EFFORT" \
    -c 'run.workflow_trigger_mode="off"' \
    --parallel-tool-calls --trust-workspace --approval-mode never
fi
