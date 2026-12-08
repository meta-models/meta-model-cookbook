# Muse Ember

Recipes for building with **Muse Ember** (`muse-ember-1.0`, `muse-ember-1.1`) on Meta Model API. Muse Ember is
built for high-volume, repeated work: pair it with a larger model that plans, or let Muse Ember 1.1 plan and
coordinate the job itself, and let Muse Ember run the subagent tasks and batch jobs.

## Recipes

| # | Recipe | What it does |
|---|--------|--------------|
| [01](01_python_to_rust/) | Port Python to Rust with Muse Ember | One Muse Ember 1.1 agent builds its own Rust lexing engine, checker and benchmark from scratch, then ports 16 Pygments lexers to Rust and scores 62 held-out files. |
| [02](02_organizing_images_with_subagents/) | Organizing images with subagents | One prompt in Muse Code: Muse Ember writes the photo pipeline and coordinates 16 Muse Ember subagents that caption, rename and sort a 10,000-photo camera roll. |
| [03](03_find_the_one_photo/) | Find the one photo | Muse Ember 1.1 describes all 10,000 photos once, then answers questions about the whole library from one prompt that holds every description. |

## Configuration

Sign in to Muse Code with your plan, or use a Model API key:

```bash
export MODEL_API_KEY="<your Model API key>"
```

## Adding a recipe

Follow [CONTRIBUTING.md](../CONTRIBUTING.md): a numbered `NN_short_name/` folder with a
`README.md` that opens with the summary table, self-contained code, token usage (not dollar
costs), and a row in both this table and the root [README](../README.md).
