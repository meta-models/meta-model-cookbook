# Five-Minute Quickstart: Port One Lexer From Python to Rust

Port a single self-contained lexer from the full 16-language recipe — Pygments 2.21.0's Go lexer ([`go.py`](go.py), 91 lines) — to a standalone Rust binary (`src/main.rs`) using **Muse Ember 1.1**, then verify exact token-for-token parity against Python on Pygments' three upstream Go test cases (`3199.go`, `generics.go`, `unicode.go`).

No starter kit and no Pygments repository clone are needed.

## Prerequisites (For Local Build And Verification)

- Rust (`cargo` / `rustc`)
- Python 3.10+ with Pygments 2.21.0: `pip install pygments==2.21.0`

## Option A — Coding Agent (Muse Code, OpenCode, Or Any Agent Harness)

1. Copy this `quickstart/` folder to a fresh directory outside the cookbook checkout.
2. Open that folder in your coding agent configured with **Muse Ember 1.1** (`muse-ember-1.1`, `high` reasoning effort).
3. Paste [`PROMPT.md`](PROMPT.md).
4. Muse Ember 1.1 reads `go.py`, writes `src/main.rs` (using only `regex = "1"`), builds `cargo build --release`, and runs:

   ```bash
   python3 verify.py --bench
   ```

   Expected output:
   - `SCORE pass=3 fail=0 total=3` (exact token-for-token match on `3199.go`, `generics.go`, and `unicode.go`)
   - `BENCH go bytes=... python_s=... rust_s=... speedup=...`

## Option B — Chat Playground (Generate In Browser, Verify Locally)

A chat playground generates the Rust source but does not execute code.

1. Select **Muse Ember 1.1** (`high` reasoning effort) in your chat playground.
2. Copy [`playground-copy-paste.md`](playground-copy-paste.md) (which combines [`PROMPT-playground.md`](PROMPT-playground.md) and [`go.py`](go.py)) and paste it into the playground. Muse Ember 1.1 returns a single `src/main.rs` code block.
3. To verify locally, save that code block to `src/main.rs` inside a copy of this folder and run:

   ```bash
   cargo build --release
   python3 verify.py --bench
   ```

## Attribution And License

`go.py` and the three embedded Go test inputs in `verify.py` (`3199.go`, `generics.go`, `unicode.go`) are from [Pygments 2.21.0](https://github.com/pygments/pygments/tree/a43b45dcf081b6010c6ab4428f149f7f6d2499c4) (BSD-2-Clause; full license text in [`LICENSE-PYGMENTS`](LICENSE-PYGMENTS)). All other files in this folder use the repository's [LICENSE](../../../LICENSE).
