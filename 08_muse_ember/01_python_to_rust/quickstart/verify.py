#!/usr/bin/env python3
# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Verify a standalone Rust GoLexer binary token-for-token against Python Pygments GoLexer.

Usage:
  python3 verify.py [--bin ./target/release/go-lexer-rs] [--tests <dir>] [--bench]
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

CASES = [
    ("3199.go", 'package main\n\nfunc main() {\n\tvar (\n\t\tfloat float32\n\t\t_ = float64(float)\n\t\t_ map[string]any\n\t\t_ chan int\n\t\t_ = [...]int{0o755, 0O_644, 0777}\n\t\tx = 0b1100 ^ 0B1001 | 0b00_10\n\t\t_ = 1_000_000\n\t\t_ = 0x_fefe_1a3d\n\t\t_ = !(x > 0 && x < 8)\n\t)\n\tx ^= 0b_0101\n}\n'),
    ("generics.go", 'package generics\n\ntype Int interface {\n\t~int | ~int8 | ~int16 | ~int32 | ~int64\n}\n\nfunc Abs[T Int](v T) T {\n\tif v < 0 {\n\t\treturn -v\n\t} else {\n\t\treturn v\n\t}\n}\n\nfunc Equal[T comparable](a, b T) bool {\n\treturn a == b\n}\n\nfunc PtrOf[T any](v T) *T {\n\treturn &v\n}\n'),
    ("unicode.go", 'package main\n\nimport "fmt"\n\nfunc main() {\n    世界 := "Hello, world!"\n    さようなら := "Goodbye, world!"\n    fmt.Println(世界)\n    fmt.Println(さようなら)\n}\n'),
]


def load_lexer():
    extra = os.environ.get("PYGMENTS_DIR")
    if extra:
        sys.path.insert(0, str(Path(extra).resolve()))
    from pygments.lexers.go import GoLexer
    return GoLexer()


def run_rust(binary: str, text: str):
    proc = subprocess.run([binary], input=text.encode("utf-8"), capture_output=True, timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"exited {proc.returncode}: {proc.stderr.decode('utf-8', 'replace')}")
    return [
        (obj["t"], obj["v"])
        for obj in (json.loads(line) for line in proc.stdout.decode("utf-8").splitlines())
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bin", default="target/release/go-lexer-rs", help="Path to compiled Rust binary")
    ap.add_argument("--tests", default=None, help="Optional directory of .go files (default: 3 upstream cases)")
    ap.add_argument("--bench", action="store_true", help="Time Python vs Rust on ~1 MB of Go source")
    args = ap.parse_args()

    lexer = load_lexer()
    cases = (
        [(p.name, p.read_text(encoding="utf-8")) for p in sorted(Path(args.tests).glob("*.go"))]
        if args.tests
        else CASES
    )

    passed = 0
    for name, text in cases:
        expected = [(str(t), v) for t, v in lexer.get_tokens(text)]
        try:
            got = run_rust(args.bin, text)
        except Exception as exc:
            print(f"FAIL {name}: {exc}")
            continue
        if got == expected:
            print(f"PASS {name} ({len(expected)} tokens)")
            passed += 1
        else:
            for i, (e, g) in enumerate(zip(expected, got)):
                if e != g:
                    print(f"FAIL {name}: first diff at token {i}: expected {e!r}, got {g!r}")
                    break
            else:
                print(f"FAIL {name}: token count differs: expected {len(expected)}, got {len(got)}")

    print(f"SCORE pass={passed} fail={len(cases) - passed} total={len(cases)}")
    if passed != len(cases):
        return 1

    if args.bench:
        chunk = "\n".join(text for _, text in CASES) + "\n"
        big = (chunk * (1_000_000 // len(chunk) + 1))[:1_000_000].encode("utf-8")
        py_dir = os.environ.get("PYGMENTS_DIR", "")
        py_code = (
            "import json,sys;"
            + (f"sys.path.insert(0,{py_dir!r});" if py_dir else "")
            + "from pygments.lexers.go import GoLexer; d=sys.stdin.read(); w=sys.stdout.write\n"
            + "for t,v in GoLexer().get_tokens(d): w(json.dumps({'t':str(t),'v':v})+'\\n')"
        )
        py_t, rs_t = [], []
        for _ in range(5):
            t0 = time.perf_counter(); subprocess.run([sys.executable, "-c", py_code], input=big, stdout=subprocess.DEVNULL, check=True); py_t.append(time.perf_counter() - t0)
            t0 = time.perf_counter(); subprocess.run([args.bin], input=big, stdout=subprocess.DEVNULL, check=True); rs_t.append(time.perf_counter() - t0)
        pm, rm = statistics.median(py_t), statistics.median(rs_t)
        print(f"BENCH go bytes={len(big)} python_s={pm:.4f} rust_s={rm:.4f} speedup={pm/rm:.2f}x")
    return 0


if __name__ == "__main__":
    sys.exit(main())
