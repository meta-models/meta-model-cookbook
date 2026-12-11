Port Pygments 2.21.0's `GoLexer` (Python code pasted below) to a single self-contained Rust file (`src/main.rs`) using only `regex = "1"` and the Rust standard library.

Requirements:
- Read UTF-8 Go source from stdin and print one JSON object per token per line: `{"t":"<TokenType>","v":"<exact text>"}`.
- Match Pygments `RegexLexer` semantics exactly:
  1. Normalize `\r\n` and `\r` to `\n`; append `\n` if the input does not end with `\n`.
  2. Match rules in `tokens['root']` order at the current byte offset (`(?m)\A`), first match wins; emit `bygroups` capture groups in order; unmatched chars emit `("Token.Error", char)` and advance 1 UTF-8 char.
  3. `words(list, suffix)` matches longest word first followed by `suffix` (e.g., `int64` before `int`, `println` before `print`).
  4. Use Pygments' canonical token names: `Token.Text`, `Token.Text.Whitespace`, `Token.Comment.Single`, `Token.Comment.Multiline`, `Token.Keyword`, `Token.Keyword.Namespace`, `Token.Keyword.Declaration`, `Token.Keyword.Constant`, `Token.Keyword.Type`, `Token.Name.Builtin`, `Token.Name.Other`, `Token.Literal.String`, `Token.Literal.String.Char`, `Token.Literal.Number`, `Token.Literal.Number.Float`, `Token.Literal.Number.Bin`, `Token.Literal.Number.Oct`, `Token.Literal.Number.Hex`, `Token.Literal.Number.Integer`, `Token.Operator`, `Token.Punctuation`, `Token.Error`.
  5. Use Rust raw strings (`r#"..."#`) for regex patterns so backslashes match Python `r'...'` verbatim.
- Return a single fenced Rust code block containing the complete `src/main.rs`.

<!-- Paste go.py below -->
