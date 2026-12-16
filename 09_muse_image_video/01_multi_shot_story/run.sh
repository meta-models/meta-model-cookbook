#!/usr/bin/env bash
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

# Tell a 30-second story with consistent characters.
# Makes everything in out/.
#   ./run.sh                    two character sheets and the 30-second take
#   ./run.sh --repair-from 22   then a new ending from 22 s, joined to the take (needs ffmpeg)
# Settings (environment): MODEL_API_KEY is required. MUSE_IMAGE_MODEL, MUSE_VIDEO_MODEL, MODEL_API_BASE_URL and FFMPEG are optional; see "Settings" in the README.
set -euo pipefail
cd "$(dirname "$0")"
: "${MODEL_API_KEY:?Set MODEL_API_KEY to your Model API key (create one at https://dev.meta.ai)}"
export MUSE_IMAGE_MODEL="${MUSE_IMAGE_MODEL:-muse-image-2.0}"
export MUSE_VIDEO_MODEL="${MUSE_VIDEO_MODEL:-muse-video-2.0}"
export MODEL_API_BASE_URL="${MODEL_API_BASE_URL:-https://api.meta.ai/v1}"
export FFMPEG="${FFMPEG:-ffmpeg}"
exec python3 run.py "$@"
