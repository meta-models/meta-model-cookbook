Port Pygments 2.21.0's `GoLexer` in `go.py` to a standalone Rust binary in `src/main.rs` using only `regex = "1"` (already in `Cargo.toml`) and the Rust standard library.

Requirements:
- Read UTF-8 Go source from stdin and print one JSON object per token per line: `{"t":"<TokenType>","v":"<exact text>"}`.
- Match Pygments `RegexLexer` semantics exactly:
  1. Normalize `\r\n` and `\r` to `\n`; append `\n` if the input does not end with `\n`.
  2. Match rules in `tokens['root']` order at the current byte offset (`(?m)\A`), first match wins; emit `bygroups` capture groups in order; unmatched chars emit `("Token.Error", char)` and advance 1 char.
  3. `words(list, suffix)` matches longest word first followed by `suffix`.
  4. Use Pygments canonical token names (`Token.Text.Whitespace`, `Token.Literal.String`, `Token.Literal.Number.*`, etc.) and Rust raw strings (`r#"..."#`) for regex patterns.
- Build with `cargo build --release`, then verify exact token parity and benchmark with `python3 verify.py --bench` until `SCORE pass=3 fail=0 total=3`.
