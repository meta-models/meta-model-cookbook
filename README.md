# Meta Model API cookbook

Recipes for building agents and coding tools on the Meta Model API, covering API fundamentals,
agent patterns, and end-to-end use cases.

Meta Model API lets you build with Muse Spark using the
tools you already run: it's drop-in compatible with the OpenAI
SDK, the Anthropic SDK, and agent CLIs like OpenCode and Claude Code.

Point your client at
the Model API base URL, set your key, and keep the rest of your code. Each recipe is a
self-contained, copy-paste starting point that proves a capability and gives you something to build
on. The default model is **Muse Spark** (`muse-spark-1.3`), which has a 1,048,576-token context
window; the preview is free.

## Getting started

You need a [Model API account](https://dev.meta.ai/) and an API key. Store the key as
an environment variable so it stays out of your code:

```bash
export MODEL_API_KEY="LLM|{numeric_id}|{secret}"
pip install openai
```

```python
import os

from openai import OpenAI

# The OpenAI SDK does not auto-read MODEL_API_KEY, so pass it explicitly.
client = OpenAI(
    base_url="https://api.meta.ai/v1",
    api_key=os.environ["MODEL_API_KEY"],
)

response = client.chat.completions.create(
    model="muse-spark-1.3",
    messages=[{"role": "user", "content": "Hello, world!"}],
)

print(response.choices[0].message.content)
```

## Recipes

This cookbook mirrors the three sections of the Meta Model API cookbook website. Each recipe
is a self-contained, copy-paste starting point. Start with **API fundamentals** to learn the
API primitives, then move into **agent patterns** and end-to-end **use cases**.

### [1. API fundamentals](01_api_fundamentals/)

Prove each API primitive works and get a starting point you can build on.

| # | Recipe | What it does |
|---|--------|--------------|
| 01 | [Quickstart: chat completions](01_api_fundamentals/01_chat_completions.ipynb) | Make your first Muse Spark call by pointing the OpenAI SDK at one new base URL. |
| 02 | [Streaming responses](01_api_fundamentals/02_streaming.ipynb) | Render tokens as they generate and read the final usage chunk. |
| 03 | [Tool and function calling](01_api_fundamentals/03_tool_calling.ipynb) | Detect tool calls and run the execute-and-feed-back loop. |
| 04 | [Structured output](01_api_fundamentals/04_structured_output.ipynb) | Get schema-guaranteed JSON that parses on the first try. |
| 05 | [Prompt caching](01_api_fundamentals/05_prompt_caching.ipynb) | Reuse a stable prompt prefix and track cached tokens. |
| 06 | [Reasoning and thinking tokens](01_api_fundamentals/06_reasoning_tokens.ipynb) | Control reasoning effort and replay reasoning across turns. |
| 07 | [Vision input](01_api_fundamentals/07_vision_input.ipynb) | Send images by URL or base64 and get structured analysis back. |
| 08 | [Long context](01_api_fundamentals/08_long_context.ipynb) | Pack repo-scale context into the context window. |
| 09 | [Error handling and retry](01_api_fundamentals/09_error_handling.ipynb) | Back off with jitter and skip retries on client errors. |
| 10 | [Search grounding](01_api_fundamentals/10_search_grounding.ipynb) | Ground responses in live web search results with inline citations. |

### [2. Agent patterns](02_agent_patterns/)

Build the loops that turn a model into an agent: planning, parallel work, and self-correction.

| # | Recipe | What it does |
|---|--------|--------------|
| 01 | [Basic agent loop](02_agent_patterns/01_agent_loop_basics/) | Wire up the core perceive-decide-act agent loop. |
| 02 | [Interleaved reasoning and tool use](02_agent_patterns/02_interleaved_reasoning/) | Interleave reasoning with tool calls in a single turn. |
| 03 | [Multi-turn context management](02_agent_patterns/03_managing_context/) | Manage growing context across a long agent run. |
| 04 | [Validated in-place edits](02_agent_patterns/04_validated_in_place_edits/) | Validated search-and-replace edits with a coding agent. |
| 05 | [Alert fatigue copilot](02_agent_patterns/05_alert_fatigue_copilot/) | Extract grounded patterns from a noisy alert feed, then probe → chat → self-assess with strict-JSON output. |
| 06 | [Prompt injection defenses](02_agent_patterns/06_prompt_injection_defenses/) | Protect a tool-using agent with four composable defense layers: data isolation, policy and taint guardrails, an isolated intent gate, and output redaction. |

### [3. Use cases](03_use_cases/)

End-to-end patterns: multimodal perception, orchestration, and full applications.

| # | Recipe | What it does |
|---|--------|--------------|
| 01 | [Chart analysis](03_use_cases/01_chart-explainer/) | Read charts and extract structured data from images. |
| 02 | [Error screenshot fix](03_use_cases/02_screenshot_bugfix/) | Diagnose a bug from an error screenshot and fix it. |
| 03 | [Smart glasses with OpenClaw](03_use_cases/03_visionclaw/) | Hands-free look-and-ask on Ray-Ban Meta glasses. |
| 04 | [Generating slides](03_use_cases/04_doc_generation/) | Generate a slide deck from a prompt or source content. |
| 05 | [Browser-verified web design](03_use_cases/05_web_design/) | Build a website with a coding agent that checks its own work in a real browser. |
| 06 | [Iterative game dev](03_use_cases/06_iterative_game_dev/) | Build a browser game end-to-end with a coding agent, verified in a real browser. |
| 07 | [Sandboxed execution](03_use_cases/07_sandbox_execution/) | Execute model-generated code in a sandbox. |
| 08 | [Multi-agent product studio](03_use_cases/08_multi_agent_orchestration/) | Orchestrate a four-profile Hermes team (PM, backend, frontend, tech writer) that coordinates through a shared Kanban board. |
| 09 | [One-shot game dev](03_use_cases/09_one-shot-game_dev/) | Build a complete 3D browser game in a single pass — an AGENTS.md plus one structured prompt, no iteration loop. |
| 10 | [Perception grounding](03_use_cases/10_perception_grounding/) | Identify food items in a fridge photo, pin interactive health-score dots at their pixel locations, and generate a self-contained HTML overlay. |
| 11 | [GitHub repo agent](03_use_cases/11_github_repo_agent/) | Autonomous GitHub Actions bot — triage, PR review, AI-slop detection, and bug-fix PRs — built on OpenCode + Muse Spark. |
| 12 | [Computer use](03_use_cases/12_computer_use/) | Drive a Linux desktop from screenshots — the agent finds an app, opens it, and plays it, clicking through a Cua sandbox. |
| 13 | [macOS computer use](03_use_cases/13_macos_cua/) | Drive a real Mac from screenshots with `metacua`, a native computer-use agent (Swift + Python) that clicks, types, and works out a GUI app on its own. |
| 14 | [Muse robotics](03_use_cases/14_muse_robotics/) | Orchestrate Muse Voice, Muse Spark, a full-mesh MuJoCo Panda, hosted SAM preview, Reachy Mini camera/audio/reactions, Muse Image, a kiosk, and file-first QR postcards. |
| 15 | [Local agent that asks before calling Muse Spark](03_use_cases/15_glimmer_api_agent/) | Run Muse Glimmer locally with Hermes and require approval before selected questions are sent to Muse Spark. |

### [4. Muse Code](04_muse_code/)

Build agents with sessions you can audit, safety that fails closed, and an agent team you can steer — each recipe ends with a proof point you can replay.

| # | Recipe | What it does |
|---|--------|--------------|
| 01 | [Append-only audit log and crash-safe resume](04_muse_code/01_append_only_audit_log/) | Export the append-only session log and walk the exact sequence of actions and approvals as replayable evidence, then kill the harness mid-task and resume where it stopped with no duplicate side effects. |
| 02 | [Deterministic Replay in CI](04_muse_code/02_deterministic_replay/) | Turn recorded Muse Code events into a focused golden fixture and replay its model-context projection as a merge-blocking check. |
| 03 | [Staged approvals for compound shell commands](04_muse_code/03_staged_approvals/) | Decompose a compound shell command into stages, auto-clear the safe ones, and hold the dangerous or unparseable ones for review — trust scoped per action and per workspace, failing closed. |
| 04 | [Contained execution you can prove](04_muse_code/04_contained_execution/) | Run shell commands inside an OS-level sandbox that live-probes its own enforcement and refuses to run when containment is not actually enforcing. |
| 05 | [The agent can't rewrite its own rules](04_muse_code/05_immutable_guardrails/) | Ask the agent to edit the guardrail file it runs under; the write stops for human review with no standing grant on offer, and a shell write to the same path fails read-only at the sandbox. |
| 06 | [Subagent fanout across isolated worktrees](04_muse_code/06_subagent_fanout/) | Fan one job out to parallel subagents, each in its own git worktree, steered or stopped from a single command center. |
| 07 | [Goal tracking with a judge](04_muse_code/07_goal_tracking/) | Declare a goal once; a judge decides whether the work is actually done and refuses to close the turn until every acceptance check passes. |
| 08 | [Bundled skills: a paved road from idea to shipped](04_muse_code/08_bundled_skills/) | Drive the built-in `/plan`, `/grilling`, `/grill-with-docs`, and `/taste` skills end to end — plan a change, stress-test it, record the decisions, and build UI that does not look AI-made. |
| 09 | [Loop and cron: scheduled agent work](04_muse_code/09_loop_and_cron/) | Schedule recurring or one-time agent work in natural language, then view, change, or cancel it from the same chat surface. |
| 10 | [Multi-turn side chats](04_muse_code/10_side_chats/) | Branch a multi-turn side conversation off a busy main thread with `/side` (or its alias `/btw`), isolated from the main transcript. |
| 11 | [Muse Code for Security Research](04_muse_code/11_mcp_security_tooling/) | Wire Burp Suite, Meta’s bug bounty research toolkit, headless Ghidra and LLDB into Muse Code over MCP, then point it at PortSwigger’s deliberately vulnerable demo site, a real bounty programme, and a real CVE buried in a stripped binary. |

### [5. Muse Image](05_muse_image/)

Generate and edit images through the conversational Responses API, driving each task end to end
in one chained conversation.

| # | Recipe | What it does |
|---|--------|--------------|
| 01 | [Generate, edit, and compose images](05_muse_image/01_image_api_fundamentals/) | Drive Muse Image through the Responses API: generate an image from a prompt, refine it over chained turns, and attach reference images to steer or compose several into one scene. |
| 02 | [Ground image generation in web search](05_muse_image/02_backyard_restyle/) | Let the model search the live web mid-generation, so it renders from furniture actually sold today, then place a coordinated outdoor set into a photo of a real backyard. |
| 03 | [Consistency across an image series](05_muse_image/03_anchored_generation/) | Anchor a whole series on a small reference set and carry it through the conversation, so the character, style, and setting stay on-model from one image to the next. |
| 04 | [Editing with image understanding and reasoning](05_muse_image/04_image_editing_with_reasoning/) | Edit a specific part of an image by describing it, letting the model reason over the frame and refine the same image across turns, changing what you ask for while preserving the rest. |

### [6. Muse Voice Transcribe](06_muse_voice/)

Turn speech into text as it is spoken. Muse Voice Transcribe is the one part of the Model API
that is not an HTTP endpoint — real-time transcription needs a bidirectional connection, so
these recipes use a WebSocket client rather than the OpenAI SDK.

| # | Recipe | What it does |
|---|--------|--------------|
| 01 | [Speech to text](06_muse_voice/01_voice_api_fundamentals/) | Transcribe a recording or a live microphone over the streaming WebSocket, get speaker-attributed turns with diarization, or post a whole recording in one HTTP request. |
| 02 | [Voice-controlled Apple Chess](06_muse_voice/02_voice_chess_cua/) | Turn exact spoken chess moves into locally validated Apple Chess actions with a passive HUD, calibrated grid, dry-run mode, and fail-closed native input. |

### [7. SAM 3](07_sam/)

Turn segmentation masks and video tracks into finished applications.

| # | Recipe | What it does |
|---|---|---|
| 01 | [SAM API basics](07_sam/01_api_basics/) | Segment images and videos in Python or TypeScript with the official `meta-sam` parsers. |
| 02 | [Video to animated sticker pack](07_sam/02_video_to_sticker_pack/) | Track an animal through a video and export transparent, messaging-ready animated stickers. |
| 03 | [Multi-speaker headlocked captions](07_sam/03_headlocked_speech_bubble_captions/) | Upload a conversation, map diarized voices to SAM-tracked people, and download the captioned video. |

### [8. Muse Ember](08_muse_ember/)

Pair Muse Ember with a larger model that plans, or let Muse Ember 1.1 plan and coordinate the job itself, and let Muse Ember run the high-volume work: parallel subagents and batch jobs.

| # | Recipe | What it does |
|---|--------|--------------|
| 01 | [Port Python to Rust with Muse Ember](08_muse_ember/01_python_to_rust/) | One Muse Ember 1.1 agent builds its own Rust lexing engine, checker and benchmark from scratch, then ports 16 Pygments lexers to Rust and scores 62 held-out files. |
| 02 | [Organizing images with subagents](08_muse_ember/02_organizing_images_with_subagents/) | One prompt in Muse Code: Muse Ember writes the photo pipeline and coordinates 16 Muse Ember subagents that caption, rename and sort a 10,000-photo camera roll. |
| 03 | [Find the one photo](08_muse_ember/03_find_the_one_photo/) | Muse Ember 1.1 describes all 10,000 photos once, then answers questions about the whole library from one prompt that holds every description. |

### [9. Muse Image 2 and Muse Video 2](09_muse_image_video/)

Make stills with Muse Image 2, edit them until the look is right, then animate them with Muse Video 2 from a single image, several references or timed keyframes.

| # | Recipe | What it does |
|---|--------|--------------|
| 01 | [Tell a 30-second story with consistent characters](09_muse_image_video/01_multi_shot_story/) | Make a character sheet for each character, then shoot a 30-second story in one video take from the sheets. |
| 02 | [Animate an explainer, stage by stage](09_muse_image_video/02_stage_by_stage_explainer/) | Draw each stage of a moka pot vs. siphon explainer, then animate them in one 20-second video take. |
| 03 | [Make a fast product ad from a single image](09_muse_image_video/03_single_image_product_ad/) | Turn one product photo into a product sheet, an opening frame and an end card, then make the 20-second ad in one continuous shot. |
| 04 | [Edit precisely, one change at a time](09_muse_image_video/04_precise_multi_turn_edit/) | Change one thing per turn and prove what changed with a diff map. |
| 05 | [Build with Muse Code's image and video tools](09_muse_image_video/05_muse_code_image_tool/) | Give Muse Code one design brief and the video generation skill: it builds a one-page site with four images and a looping hero video. |

### [10. Muse Realtime Voice](10_muse_realtime_voice/)

Talk to Muse Realtime Voice over a WebSocket, and let it hand work it can't do in conversation to a Muse model
that calls your tools, or to your own agent.

| # | Recipe | What it does |
|---|--------|--------------|
| 01 | [Voice assistant with vision](10_muse_realtime_voice/01_voice_relay_with_vision/) | Talk to Muse Realtime Voice from a web page through a Python WebSocket relay, and let it see through your camera with Muse Ember. |
| 02 | [Talk to your coding agent](10_muse_realtime_voice/02_voice_coding_agent/) | Put Muse Realtime Voice in front of Muse Code with client-side delegation, and ask for code changes out loud. |
| 03 | [Speed-optimized voice computer use on macOS](10_muse_realtime_voice/03_macos_voice_computer_use/) | A native Mac app that hands spoken tasks to an agent working through the accessibility tree, with screenshots only as a fallback. |
| 04 | [Muse Realtime Voice with LiveKit and Pipecat](10_muse_realtime_voice/04_livekit_and_pipecat/) | Serve browser and mobile apps through LiveKit Agents or Pipecat, in both server-side and client-side delegation. |

## License

See [LICENSE](LICENSE) for details.
