Port these 16 lexers yourself in this session: java, c, cpp, csharp, go, rust, javascript, lua, swift, kotlin, scala, perl, css, haskell, sql, r. No subagents, workflows or delegated agents.

- The Python port from Prompt 0 is the worked example. Confirm it with the checker (SCORE fail=0 on all 90 upstream inputs) and the benchmark before you port any other language.
- Add 5 test inputs per language. Never add expected tokens.
- Freeze the checker, reference, inputs and shared engine only after the inputs are reviewed and committed, the tree is clean, and the hashes are recorded.
- Port each language in its own lexer file, with its registration in mod.rs.
- Review your commits, rejecting unrelated changes. A clean result means the final cargo tests pass, every language has SCORE fail=0 on upstream and added inputs, and Rust is no slower than Python on each benchmark with available input. SQL may have no upstream benchmark input; report that explicitly. Never weaken the checker, drop test inputs, or treat partial results as success.
- Then freeze the final code, report the supplied-input scores and benchmarks, and wait for the held-out files. Once they are provided, score heldout/<alias> for each language without code changes in response. Report per-language scores and benchmarks, rejected commits, shared-engine changes, retries and step times. Stop with the report: no extra languages, PRs or pushes.

How to work:
1. Before planning, survey all 17 targets with one throwaway script. For each, record its source file and class, size, aliases, flags and states; which engine mechanisms it uses; anything it does outside the engine's current model; and its upstream input count per alias. Read the engine, its tests and the checker alongside the survey. Look for structure the languages share, and for gaps, before you start porting.
2. Plan the phases in this order: example confirmed; shared gaps closed and example revalidated; inputs; freeze; ports; review; final gates.
3. Close shared gaps before porting the other languages, then rerun cargo test and the example's checker and benchmark before anything depends on the change.
4. Before freezing, commit the inputs, count them per language, confirm a clean status, and record hashes. Recheck those hashes before you report.
5. Look at actual failing check output, not summaries. If a failure lies in the shared engine, pause dependent work, reproduce it, repair it, revalidate the example, then recheck every port against the final engine.
6. After the last port, rerun the build, cargo test, every checker run and every benchmark on the final tree. Record HEAD and a clean status before and after held-out scoring.

Run builds, tests and binaries under (ulimit -v 33554432; timeout 600 ...).
