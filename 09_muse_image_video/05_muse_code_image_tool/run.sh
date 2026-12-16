#!/usr/bin/env bash
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

# Make the recipe's hero image with a direct Muse Image 2 call.
# Makes everything in out/.
# Settings (environment): MODEL_API_KEY is required. MUSE_IMAGE_MODEL and MODEL_API_BASE_URL are optional; see "Settings" in the README.
set -euo pipefail
cd "$(dirname "$0")"
: "${MODEL_API_KEY:?Set MODEL_API_KEY to your Model API key (create one at https://dev.meta.ai)}"
export MUSE_IMAGE_MODEL="${MUSE_IMAGE_MODEL:-muse-image-2.0}"
export MODEL_API_BASE_URL="${MODEL_API_BASE_URL:-https://api.meta.ai/v1}"
exec python3 direct_call.py "$@"
