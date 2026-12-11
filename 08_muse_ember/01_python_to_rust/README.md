# Port Python to Rust with Muse Ember

|  |  |
|---|---|
| **Section** | [Muse Ember](https://dev.meta.ai/docs/cookbook/muse-ember) |
| **Time to complete** | About 40–45 minutes from scratch (~20–25 minutes from the prebuilt starter kit) |
| **Model** | `muse-ember-1.1` (single agent, `max` reasoning effort) |
| **Harness** | Muse Code |
| **Prerequisites** | Linux, Git, Python 3.10+, Rust 1.98.1 through [rustup](https://rustup.rs), Muse Code |

## Summary

Port 16 Pygments lexers from Python to Rust with one small model and four prompts. Starting from an empty workspace and a pinned clone of Pygments, **Muse Ember 1.1** builds its own Rust lexing engine, CLI, benchmark and Python worked example (`PROMPT_0.md`), writes the token-for-token checker (`PROMPT_1.md`), ports all 16 lexers (`PROMPT_2.md`), and scores 62 held-out files (`PROMPT_3.md`)—with no larger planner model and no prebuilt starter kit.

A lexer splits source code into typed tokens such as keywords, names, strings and comments. Each port must match the Python lexer token for token, and Prompt 3 scores it on 62 held-out files the agent never saw.

*Models are non-deterministic; your code, time and results may differ.*

## When To Use

- You have an executable reference implementation to check against automatically (token-for-token parity, differential tests, or golden outputs).
- The work spans shared engine design and many language/module ports that benefit from keeping context in one long-horizon agent loop.
- You want to start from scratch without maintaining a multi-agent planner/worker harness.

To run the earlier multi-agent version (Muse Wonder planning + 41 Muse Ember workers starting from the prebuilt `starter-kit/`), see [Running the earlier multi-agent setup](#running-the-earlier-multi-agent-setup) below.

## Try It In Five Minutes

Want a quick hands-on test before running the full 16-lexer migration? [`quickstart/`](quickstart/) extracts one self-contained lexer from this recipe — Pygments 2.21.0's Go lexer ([`go.py`](quickstart/go.py), 91 lines, single state, zero lookaround/backreference regexes) — with a standalone verifier ([`verify.py`](quickstart/verify.py)) covering Pygments' three upstream Go test cases (`3199.go`, `generics.go`, `unicode.go`). No starter kit or Pygments clone is required.

- **In a coding agent (Muse Code, OpenCode, or another agent harness):** copy [`quickstart/`](quickstart/), install `pygments==2.21.0`, open the folder with `muse-ember-1.1`, and paste [`quickstart/PROMPT.md`](quickstart/PROMPT.md). The agent writes a standalone `src/main.rs` (using only `regex = "1"`), builds the release binary, and checks exact token-for-token parity with `python3 verify.py --bench`.
- **In a chat playground:** copy [`quickstart/playground-copy-paste.md`](quickstart/playground-copy-paste.md) (which combines [`quickstart/PROMPT-playground.md`](quickstart/PROMPT-playground.md) and [`quickstart/go.py`](quickstart/go.py)) and paste it into a playground running Muse Ember 1.1. The playground generates a single `src/main.rs` code block without executing it; to verify the output, save `src/main.rs` into a local copy of `quickstart/` and run `cargo build --release && python3 verify.py --bench`, or run `PROMPT.md` through a coding agent.

See [`quickstart/README.md`](quickstart/README.md) for setup details and [`quickstart/LICENSE-PYGMENTS`](quickstart/LICENSE-PYGMENTS) for Pygments' BSD-2-Clause license.

## How The Run Progresses

| Prompt | What Muse Ember 1.1 builds | Gate |
|---|---|---|
| [`PROMPT_0.md`](prompts/PROMPT_0.md) | New `pygments-rs/` crate: regex lexer engine, CLI, `tools/paths.py`, `tools/bench.py`, and the Python lexer as a worked example | `cargo test`, exact parity on all 90 upstream Python inputs, Rust faster than Python on ~1 MB |
| [`PROMPT_1.md`](prompts/PROMPT_1.md) | `pygments-rs/tools/diff.py` and its unit tests (comparing the pinned Python clone against the Rust CLI) | All unit tests pass, broken-stream probes rejected, worktree isolation verified |
| [`PROMPT_2.md`](prompts/PROMPT_2.md) | 5 crafted inputs per language, shared engine fixes, and all 16 language ports (`java`, `c`, `cpp`, `csharp`, `go`, `rust`, `javascript`, `lua`, `swift`, `kotlin`, `scala`, `perl`, `css`, `haskell`, `sql`, `r`) | `cargo test`, `SCORE fail=0` on every upstream + crafted input, Rust faster than Python on every benchmarked language |
| [`PROMPT_3.md`](prompts/PROMPT_3.md) | Scores all 16 languages on 62 held-out files with no code changes | Exact token parity on held-out files |

## Set Up The Workspace

Install Muse Code with `curl -fsSL https://dev.meta.ai/install.sh | bash`. Sign in with your plan, or use an API key with a low spend limit.

Create the workspace **outside** your clone of the cookbook, so the agent can't see the held-out list:

```bash
mkdir -p ~/pygments-port
cd ~/pygments-port
printf 'pygments/\nheldout/\npygments-rs/target/\n' > .gitignore
git clone https://github.com/pygments/pygments.git pygments
git -C pygments checkout --detach a43b45dcf081b6010c6ab4428f149f7f6d2499c4
git init -q && git add .gitignore && git commit -q -m "Init workspace"
```

[SETUP.md](SETUP.md) lists the full requirements, including the Git identity used for commits and the optional prebuilt `starter-kit/` setup.

## Launch Muse Code

In the commands below, `<recipe>` is this directory in your clone of the cookbook:

```bash
export MODEL_API_KEY=...   # only if you use an API key
cd ~/pygments-port && bash <recipe>/launch/launch.sh
```

`launch.sh` starts one Muse Code agent on `muse-ember-1.1` at `max` reasoning effort with a clean environment (`env -i`). It runs unattended, so use a disposable workspace.

Optional settings: `EMBER_MODEL` (default `muse-ember-1.1`), `EFFORT` (default `max`), and `PLANNER_MODEL` (unset for solo mode; set `PLANNER_MODEL=muse-wonder-1.0` to run the earlier multi-agent setup).

## Run Prompts 0 Through 2

1. **Build the engine and Python example:** paste [`prompts/PROMPT_0.md`](prompts/PROMPT_0.md). Muse Ember 1.1 reads Pygments' lexer machinery, designs and builds `pygments-rs/`, ports Python with all its aliases, verifies parity and the ~1 MB benchmark, commits `pygments-rs/`, and stops.
2. **Build the checker:** paste [`prompts/PROMPT_1.md`](prompts/PROMPT_1.md). Muse Ember 1.1 writes `pygments-rs/tools/diff.py` and its tests, checks matching and deliberately broken streams, verifies worktree isolation, commits, and stops.
3. **Port the 16 languages:** paste [`prompts/PROMPT_2.md`](prompts/PROMPT_2.md). Muse Ember 1.1 surveys all 17 lexers, closes shared engine gaps, commits 5 crafted inputs per language, freezes the checker and engine, ports each language, verifies every checker and benchmark gate, and reports the final `git rev-parse HEAD`.

## Score The Held-Out Files With Prompt 3

In a second terminal, download the held-out files (62 files from public repositories, pinned by SHA-256):

```bash
python3 <recipe>/heldout-tools/fetch.py --dest ~/pygments-port/heldout
```

Paste [`prompts/PROMPT_3.md`](prompts/PROMPT_3.md). It scores all 16 languages without any code changes.

## Recorded Results

Recorded from a single unattended run of Prompts 0–3 on `muse-ember-1.1` (`max` effort, 0 human steers, ~43 minutes total). Every supplied input (333/333) and all 62/62 held-out files matched the pinned Pygments 2.21.0 reference token for token.

| Lexer | Supplied inputs | Held-out files | Speedup vs Python |
|---|---:|---:|---:|
| Python (worked example) | 90/90 | — | 13.9x |
| Java | 18/18 | 4/4 | 13.0x |
| C | 26/26 | 4/4 | 10.6x |
| C++ | 17/17 | 4/4 | 7.9x |
| C# | 10/10 | 4/4 | 14.1x |
| Go | 8/8 | 4/4 | 13.6x |
| Rust | 12/12 | 4/4 | 17.8x |
| JavaScript | 23/23 | 4/4 | 11.0x |
| Lua | 12/12 | 4/4 | 10.9x |
| Swift | 8/8 | 4/4 | 13.6x |
| Kotlin | 16/16 | 4/4 | 14.3x |
| Scala | 48/48 | 4/4 | 15.5x |
| Perl | 8/8 | 4/4 | 12.4x |
| CSS | 8/8 | 2/2 | 12.9x |
| Haskell | 10/10 | 4/4 | 12.0x |
| SQL | 5/5 | 4/4 | — |
| R | 14/14 | 4/4 | 13.2x |

`bench.py` times the Python lexer and the Rust CLI on about 1 MB of input per language (median of 5 runs), after checking that both produce the same tokens; times include process startup. SQL has no speedup because the pinned Pygments clone has no SQL example files to benchmark.

### Token Usage (Muse Ember 1.1 Solo, Prompts 0–3)

| Phase | Model calls | Input tokens | Cached input | Output tokens (reasoning) |
|---|---:|---:|---:|---:|
| Prompt 0 (engine, CLI, bench, Python port) | 117 | 25,713,994 | 25,351,952 | 110,852 (48,691) |
| Prompt 1 (checker & tests) | 22 | 7,984,957 | 7,949,176 | 20,217 (9,004) |
| Prompt 2 (16 language ports) | 78 | 34,012,662 | 33,914,456 | 56,508 (20,848) |
| Prompt 3 (62 held-out files) | 4 | 1,886,731 | 1,882,064 | 1,576 (607) |
| **Total** | **221** | **69,598,344** | **69,097,648** | **189,153 (79,150)** |

Cached input is included in input tokens; reasoning tokens are included in output tokens.

### Comparison With Earlier Runs (Token Usage)

- **Multi-agent recipe, rerun on 2026-12-03 (`muse-wonder-1.0` planner at `high` + 41 `muse-ember-1.0` workers at `max`, starting from the prebuilt `starter-kit/`):** 1,857 calls, 170,617,097 input tokens (165,669,588 cached), 1,032,922 output tokens, 62/62 held-out, 2.8–7.0x Rust speedups, ~39 minutes (excluding building the starter kit). Muse Ember 1.1 alone—including building its own starter kit—used **59% fewer input tokens**, **82% less output**, and **8.4x fewer model calls**. The Muse Ember 1.0 version of this recipe reports an earlier run of the same setup (1,522 calls, 161,969,560 input tokens); against that run the input saving is 57%.
- **Muse Ember 1.1 alone starting from the prebuilt `starter-kit/` (Prompts 1–3 only):** 136 calls, 27,755,973 input tokens (27,390,508 cached), 104,812 output tokens, 62/62 held-out, ~22 minutes.

## Running The Earlier Multi-Agent Setup

The prebuilt `starter-kit/`, `agents/agents.json`, and multi-agent prompts under `prompts/multi-agent/` remain in this folder if you want to compare the planner + parallel workers architecture:

```bash
# Set up ~/pygments-port from starter-kit/ (see SETUP.md), then:
cd ~/pygments-port && PLANNER_MODEL=muse-wonder-1.0 EMBER_MODEL=muse-ember-1.0 bash <recipe>/launch/launch.sh
```

Then run `prompts/multi-agent/PROMPT_1.md`, `PROMPT_2.md`, and `PROMPT_3.md` in order.

## Common Failure Modes

### A Turn Ends Before Its Work Is Done

Type `Continue.`

### A Held-Out File Fails

Report the failure. Changing code in response turns the held-out files into another development set.

### Multi-Agent Mode: A Worker Seems Stuck

Open `/workflows` and read the worker's conversation. The planner looks for the worker's commit before it redispatches the task.

This recipe is part of the Meta Model API Cookbook and uses the repository's [LICENSE](../../LICENSE). Pygments uses BSD-2-Clause; the held-out manifest records each source's license.
