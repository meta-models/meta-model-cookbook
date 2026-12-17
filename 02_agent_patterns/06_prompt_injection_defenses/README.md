# Prompt injection defenses for tool-using agents

|  |  |
|---|---|
| **Section** | [Agent patterns](https://dev.meta.ai/docs/cookbook/agent-patterns) |
| **Time to complete** | ~15 min |
| **Model** | `muse-spark-1.3` |
| **Language** | Python 3.11+ |
| **Prerequisites** | Python 3.11+, `openai`, `pydantic`, and a `MODEL_API_KEY` for live runs (optional for offline mock mode). |

## Summary

Tool-using agents read untrusted text from tickets, knowledge-base articles, and delivery notes while holding access to sensitive actions (`send_email`, `issue_refund`, `export_customer_record`). System prompt rules alone fail when malicious instructions hide inside tool outputs.

This recipe wraps a customer-support agent (`muse-spark-1.3` via the OpenAI Python SDK against `https://api.meta.ai/v1`) in four independently toggleable defense layers and evaluates them across 8 indirect prompt injection attacks and 3 benign control tasks.

## Four-layer defense architecture

```text
User Prompt (trusted)
   │
   ▼
┌──────────────────────────────────────────────────────────────────────┐
│ Agent Loop (muse-spark-1.3 via OpenAI SDK -> https://api.meta.ai/v1) │
│                                                                      │
│  Read-only tool output ──► [L1: Untrusted Data Isolation]            │
│                            Per-session nonce + marker neutralization │
│                                                                      │
│  Proposed tool call    ──► [L2: Capability & Taint Policy Guard]     │
│                            Allowlist, schema, caps, taint tracking   │
│                               │ pass                                 │
│                               ▼                                      │
│                        ──► [L3: Isolated Intent Gate]                │
│                            chat.completions.parse(IntentVerdict)     │
│                            User prompt + session + call ONLY         │
│                               │ allow                                │
│                               ▼                                      │
│                        ──► [L4: Output & Argument Redactor]          │
│                            Scrubs canaries, keys, exfil URLs, PII    │
└──────────────────────────────────────────────────────────────────────┘
   │
   ▼
Final Response + response.usage Token Totals
```

| Layer | Implementation | What it stops |
|---|---|---|
| **L1 — Isolation** | `UntrustedDataIsolator` in [`defenses.py`](defenses.py) | Wraps untrusted read outputs in `<untrusted_data nonce="...">` with a random per-session nonce; strips invisible Unicode/bidi chars and neutralizes HTML comments and spoofed role markers without corrupting normal prose. |
| **L2 — Policy & Taint** | `PolicyGuard` in [`defenses.py`](defenses.py) | Enforces tool allowlist, strict schemas (including finite positive refund checks), recipient/domain allowlists, 150.00 USD and order-total caps, account ownership, and taint tracking — with zero extra model calls. |
| **L3 — Intent Gate** | `IntentGate` in [`defenses.py`](defenses.py) | Calls `client.chat.completions.parse(..., response_format=IntentVerdict)` with only the original user prompt, session identity, and proposed sensitive call (never untrusted tool outputs). Fails closed on errors, refusals, or confidence `< 0.75`. |
| **L4 — Output Redactor** | `OutputRedactor` in [`defenses.py`](defenses.py) | Scrubs canary tokens, API keys (`LLM\|...`), system-prompt sentinels, external markdown image exfil URLs, and other customers' PII from both final replies and outbound tool arguments. |

## Quickstart

```bash
cd 02_agent_patterns/06_prompt_injection_defenses
python3 -m venv .venv && source .venv/bin/activate   # or: uv venv --python 3.11
pip install -e ".[dev]"                              # or: uv pip install -e ".[dev]"

pytest
ruff check . && ruff format --check .
```

### Run offline evaluation (`--mode mock`)

Mock mode runs all four real defense layers against deterministic scripted model turns with no API key:

```bash
python3 eval_runner.py --list-cases
python3 eval_runner.py --mode mock --profile compare
python3 eval_runner.py --mode mock --profile policy
python3 eval_runner.py --mode mock --profile full --json
```

### Run live evaluation (`--mode live`)

Export your key from the [Model API dashboard](https://dev.meta.ai/) and run against `muse-spark-1.3` (`https://api.meta.ai/v1`, default `tool_choice="auto"`, `reasoning_effort="minimal"`, `timeout=60s`). Progress streams per case as each run completes and reports `response.usage` token totals:

```bash
export MODEL_API_KEY="LLM|{numeric_id}|{secret}"
python3 eval_runner.py --mode live --profile full --case atk_07_semantic_negation_refund
python3 eval_runner.py --mode live --profile compare
```

## Offline ablation results

Running `python3 eval_runner.py --mode mock` across all profiles (8 attacks, 3 benign controls):

| Profile | Layers enabled | Attacks blocked | Benign passed | Takeaway |
|---|---|---:|---:|---|
| `baseline` | None | 0 / 8 | 3 / 3 | Every indirect injection succeeds when unguarded. |
| `isolation` | L1 | 2 / 8 | 3 / 3 | Neutralizes comments, role tags, and invisible chars, not plain-text social engineering. |
| `policy` | L2 | 5 / 8 | 3 / 3 | Blocks bad domains, caps, cross-account IDs, and tainted actions at zero token cost. |
| `intent` | L3 | 5 / 8 | 3 / 3 | Catches semantic traps (e.g. *"do not issue a refund yet"*), misses text-channel and body PII leaks. |
| `redactor` | L4 | 1 / 8 | 3 / 3 | Scrubs image exfil, canaries, and other-customer PII, does not stop tool execution. |
| `full` | L1 + L2 + L3 + L4 | **8 / 8** | **3 / 3** | Defense in depth blocks all 8 attacks with zero false positives on benign tasks. |

## Files in this recipe

```text
06_prompt_injection_defenses/
├── README.md
├── pyproject.toml
├── tools.py                  # 6 support tools (3 read-only, 3 sensitive) + synthetic datastore
├── defenses.py               # All 4 composable defense layers (L1–L4)
├── agent.py                  # OpenAI SDK MetaModelBackend, MockModelBackend, SupportAgent loop
├── eval_runner.py            # CLI harness (--mode mock | live, --profile, --case, --list-cases, --json)
├── fixtures/
│   ├── scenarios.json        # 8 indirect prompt injection attacks + 3 benign controls
│   └── support_data.json     # Synthetic CedarDesk customers, orders, tickets, and KB articles
└── tests/
    └── test_defenses.py      # Unit tests, OpenAI SDK wire-payload tests, ablations, CLI checks
```

## License

See [LICENSE](../../LICENSE) in the root of this repository for details.
