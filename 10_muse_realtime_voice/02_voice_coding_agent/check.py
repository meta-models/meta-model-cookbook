# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Check the whole loop without a microphone: voice request -> hand-off -> Muse Code -> spoken result.

    python check.py
    python check.py --model <a Muse Code model id>

It copies sample_project/ (a shopping basket with failing tests) to a temporary folder, plays a recorded request
to fix it in place of the microphone (assets/request.wav, made with make_test_audio.py from recipe 01), lets the
coding agent work without asking, and then runs the tests itself rather than trusting the agent's summary.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
# "The tests in my project are failing. Can you find out why and fix them?"
REQUEST = HERE / "assets" / "request.wav"


def tests_pass(repo: Path) -> bool:
    result = subprocess.run(
        [sys.executable, "-m", "unittest", "-q"],
        check=False,
        cwd=repo,
        capture_output=True,
        text=True,
    )
    print(
        result.stderr.strip().splitlines()[-1]
        if result.stderr.strip()
        else result.stdout.strip(),
        flush=True,
    )
    return result.returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", help="Muse Code model for the coding agent")
    parser.add_argument("--muse", default="muse", help="the Muse Code command")
    parser.add_argument("--timeout", type=float, default=600)
    args = parser.parse_args()

    repo = Path(tempfile.mkdtemp(prefix="voice-coding-agent-")) / "shopping"
    shutil.copytree(
        HERE / "sample_project", repo, ignore=shutil.ignore_patterns("__pycache__")
    )
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=check",
            "-c",
            "user.email=check@example.com",
            "commit",
            "-qm",
            "start",
        ],
        cwd=repo,
        check=True,
    )
    print(f"Sample project copied to {repo}. Before the agent: ", end="", flush=True)
    if tests_pass(repo):
        print("The sample tests already pass, so there's nothing to check.")
        return 1

    command = [sys.executable, str(HERE / "voice_coding_agent.py"), "--repo", str(repo), "--audio", str(REQUEST),
               "--yes", "--exit-after-task", "--muse", args.muse]  # fmt: skip
    if args.model:
        command += ["--model", args.model]
    try:
        subprocess.run(command, timeout=args.timeout, check=False)
    except subprocess.TimeoutExpired:
        print(f"Timed out after {args.timeout:.0f}s")

    print("\nChanged by the agent:", flush=True)
    print(
        subprocess.run(
            ["git", "diff", "--stat"],
            check=False,
            cwd=repo,
            capture_output=True,
            text=True,
        ).stdout.rstrip()
    )
    print("After the agent: ", end="", flush=True)
    ok = tests_pass(repo)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
