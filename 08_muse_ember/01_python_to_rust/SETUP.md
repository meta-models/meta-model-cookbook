# Setup

Do this once, in the shell you will launch Muse Code from.

## Requirements

- **Network access** to github.com (the Pygments clone), raw.githubusercontent.com (the held-out files, after Prompt 2), crates.io (`index.crates.io` and `static.crates.io`, for Cargo crates), the Muse Code installer and Model API, and the Rust installer (`sh.rustup.rs`, `static.rust-lang.org`). If your network needs a proxy, export `https_proxy` (and `http_proxy`, `no_proxy`) for these setup commands and `fetch.py`: git, rustup, cargo and `fetch.py` read them as usual.
- **Solo mode runs with network access.** It starts from an empty workspace and downloads Cargo crates while it builds its own engine, so `launch.sh` doesn't restrict its network, as in the reference runs. Multi-agent mode starts from the starter kit, whose crates are cached during setup, and runs with `--sandbox-network restricted`.
- **Muse Code**, with `muse` on your `PATH` (the launch script finds it there):

  ```bash
  curl -fsSL https://dev.meta.ai/install.sh | bash
  # restart your shell, then:
  command -v muse                                                  # prints the path to muse
  ```

- **Rust 1.98.1** through [rustup](https://rustup.rs). Keep the default `~/.cargo` and `~/.rustup` locations: the launch script does not pass `CARGO_HOME` or `RUSTUP_HOME`.

  ```bash
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh   # skip if rustup is installed
  . "$HOME/.cargo/env"
  rustup toolchain install 1.98.1 && rustup default 1.98.1
  ```

- **git 2.31 or newer, with an identity.** The setup commit and the agent's commits use it:

  ```bash
  git config --global user.name "Your Name"
  git config --global user.email "you@example.com"
  ```

- **Python 3.10 or newer** (standard library only).

## Create the workspace (default: Muse Ember 1.1 builds its own starter kit)

Create the workspace outside this package, so the agent cannot see the held-out list. These commands use `~/pygments-port`:

```bash
mkdir -p ~/pygments-port
cd ~/pygments-port
printf 'pygments/\nheldout/\npygments-rs/target/\n' > .gitignore
git clone https://github.com/pygments/pygments.git pygments
git -C pygments checkout --detach a43b45dcf081b6010c6ab4428f149f7f6d2499c4
git init -q && git add .gitignore && git commit -q -m "Init workspace"
```

`pygments/` is the pinned Python reference (Pygments 2.21.0). It is git-ignored, so it is not part of the commit.

### Check the workspace

```bash
rustc --version              # rustc 1.98.1 (...)
git -C pygments rev-parse HEAD   # a43b45dcf081b6010c6ab4428f149f7f6d2499c4
git status --short           # empty
```

The workspace has no held-out files. Download them only after Prompt 2 finishes (see [README.md](README.md), Prompt 3).

---

## Optional: start from the prebuilt starter kit (or run the earlier multi-agent setup)

If you want to skip Prompt 0 and start directly from the prebuilt Rust lexing engine—either with Muse Ember 1.1 alone or with the earlier Muse Wonder planner + Muse Ember workers setup—copy `starter-kit/` into an **empty** `~/pygments-port` (delete any existing one first; the copy below would otherwise nest inside it) and pre-cache its crates:

```bash
cp -r <package>/starter-kit/. ~/pygments-port
cd ~/pygments-port
git clone https://github.com/pygments/pygments.git pygments
git -C pygments checkout --detach a43b45dcf081b6010c6ab4428f149f7f6d2499c4
git init -q && git add -A && git commit -q -m "Starter kit"
(cd pygments-rs && cargo test --release)   # caches crates in ~/.cargo for --sandbox-network restricted
python3 -m unittest discover -s pygments-rs/tools -p 'test_*.py'   # Ran 2 tests ... OK
git status --short                         # empty
```

The starter kit registers no lexers yet, and `prompts/PROMPT_2.md` expects the Python port from Prompt 0 to exist as the worked example. If you start from the starter kit with Muse Ember 1.1 alone, first have the agent write the Python port (the Prompt 0 step, with its parity check) before pasting `PROMPT_2.md`. Otherwise the agent fails that gate or invents a step.
