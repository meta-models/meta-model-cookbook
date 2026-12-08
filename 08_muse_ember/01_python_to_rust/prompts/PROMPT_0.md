We are porting part of Pygments 2.21.0 from Python to Rust. The Python reference is cloned in pygments/. In this step you write the foundation of the Rust side yourself and port Python as the worked example. Do not start subagents and do not port any other lexer.

Step 0: build the engine, its CLI and the benchmark in a new crate, pygments-rs/.
- The engine runs Pygments RegexLexer definitions the way pygments/lexer.py does: states and the state stack, include, inherit, default, bygroups, using and this, combined, "#push", "#pop", "#pop:n" and tuple transitions, the Error token for unmatched input, and the input preprocessing get_tokens applies with default options. Patterns match with Python re.match semantics at the current position, including lookaround and backreferences, honouring each lexer's flags. Support words() and the pygments.unistring character classes.
- A lexer is a static definition (name, aliases, flags, states) written as data, so porting a Python lexer is mostly transcribing its tokens table. Start src/lexers/mod.rs as an empty registry, then register the Python port and all its aliases when it passes.
- Token types print as Python's repr, for example Token.Literal.String.Double.
- CLI: pygments-rs --lexer <alias> [--input <file>] reads the file or stdin and prints one JSON object per token per line, {"t": type, "v": text}, with the exact token text. --list prints the aliases. Exit 2 on an unknown alias.
- cargo test covers the engine with small test lexers defined in the tests, not with ports of real Pygments lexers.
- tools/paths.py finds the pygments/ clone from the main checkout or from any git worktree, through git's common dir.
- tools/bench.py --lexer <alias> [--bin <exe>] builds about 1 MB of input from Pygments' tests/examplefiles and tests/snippets files for every alias of that lexer, taking inputs the way Pygments' own test harness does (source only, never stored token expectations), times Python and the Rust CLI (median of several runs, every subprocess with a timeout), and prints BENCH <alias> bytes=<n> python_s=<f> rust_s=<f> speedup=<f>.
- Use good Rust primitives rather than copying how Python does it. Only the token stream must match Python's; speed should follow from that. Add a cargo test that lexes about 1 MB, in well under a second, with a test lexer that uses plain patterns, lookahead, lookbehind and backreferences.
- Use only the crates you need. A release build uses opt-level 3 and LTO.

Then port Python from pygments/pygments/lexers/python.py, with all its aliases. Step 0 is done only when all three gates pass: cargo test; exact ordered token types and text against the cloned reference on every upstream Python example file and snippet; and on the assembled ~1 MB benchmark input, exact parity first, then Rust faster than Python in comparable fresh CLI processes. If the reference cannot be expressed or is slow, fix the shared engine, never the lexer. Keep the engine tests and all inputs intact.

How to work:
1. Orient first. List the checkout, then read the reference's lexer machinery, the reference's own tests for that machinery, and the harness that defines its test inputs. Confirm that the Pygments you import is this pinned clone.
2. Check which crates are actually available, and read the source of any crate you plan to depend on before you choose a design.
3. Keep a short phase checklist, and close each phase with the check that proves it.
4. Debug with bounded, targeted runs: one test or one input at a time, with a short timeout. Isolate a hang or a slowdown in a throwaway probe, compare variants, find the cause, then change the design. Delete the probes before committing.
5. Before calling the engine done, measure it on the patterns the target reference lexers really use, at full input size, not only on convenient toy patterns.
6. Review your own diff for dead code, then commit only pygments-rs/. Report the commit, the cargo test result, the Python SCORE and the BENCH line, then stop.

Run every build, test and binary under (ulimit -v 33554432; timeout 600 ...).
