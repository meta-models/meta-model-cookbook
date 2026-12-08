Build pygments-rs/tools/diff.py and its tests yourself in this session; do not start subagents.

The checker runs the cloned Python reference and Rust CLI on the same input and compares the exact ordered token types and text, including empty-valued tokens.
- CLI: diff.py --lexer <alias> [--bin <exe>] [--inputs <dir>]. The default binary is the current checkout's or worktree's pygments-rs/target/release/pygments-rs.
- Default inputs: Pygments tests/examplefiles and tests/snippets for every alias, plus pygments-rs/corpus/crafted/<alias>. With --inputs, use only that directory. Take inputs exactly the way Pygments' own test harness does; skip ._* metadata. An unreadable input fails; it never disappears.
- Print SCORE pass=<n> fail=<n> total=<n>. Exit nonzero on mismatch, malformed output, zero inputs, child errors or timeouts. Bound every child process with a timeout.
- Keep the reference tied to the cloned pygments/ from the main checkout, including from worktrees, and check where it is actually imported from, not just a version string. No installed-Pygments fallback or saved expected-token files. Add --emit-reference for Python token JSON Lines and use it in bench.py. Split JSON Lines on "\n" only. Empty output is not the same as an empty-valued token.
- Test matching output and rejection of changed types/text, reordered/missing/extra tokens, malformed JSON, missing fields, empty output, child errors, timeout and zero inputs. Commit only diff.py, its tests and the bench.py change.

How to work:
1. Before writing it, read what the checker depends on: paths.py, bench.py, the Rust CLI, and the reference test harness that defines input files. Settle the contract details first.
2. Check your own result in this order: git show --stat and git status; reread the diff; run its tests; write a throwaway probe that feeds a real matching stream and deliberately broken streams; then, in a separate git worktree, confirm that the default binary is that worktree's build and that the reference is still the pinned clone. On the benchmark's assembled input, establish exact parity before timing anything.
3. If a check fails or an outside review finds a problem, reproduce it against the current source, make the smallest repair, then rerun the original failing case. Repeat until every check passes.

Report the commit and evidence, then wait before porting.

Run builds, tests and binaries under (ulimit -v 33554432; timeout 600 ...).
