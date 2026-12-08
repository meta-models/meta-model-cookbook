# Example output

From the reference run. The scripts don't use these files.

- `index_sample.txt`: the first 12 lines of the 10,000-line `index.txt` that `build_index.py` wrote with
  `muse-ember-1.1`.
- The first round of answers to the three questions, asked of both models with `ask.py` (low reasoning effort, the
  whole index in one prompt, about 675K input tokens each):

| Question | Model | Answer |
|---|---|---|
| Find the photo of something up in the sky that looks like a sea creature. | `muse-ember-1.0` | IMG_03362 — It is a yellow fish-shaped hot air balloon flying in a clear blue sky. |
| | `muse-ember-1.1` | IMG_03362 - A yellow fish-shaped hot air balloon with fins, lips and an eye is flying against a clear blue sky, resembling a sea creature in the air. |
| Find the photo of a musical instrument that looks like a piece of antique furniture. | `muse-ember-1.0` | IMG_01505 — A vintage upright piano painted creamy white with gold Art Nouveau trim, whose cabinet, carved panels and curved legs make it look like antique furniture. |
| | `muse-ember-1.1` | IMG_01069 — The antique wooden cabinet gramophone phonograph is a musical instrument housed in an oak-grained cabinet with drawers and doors, resembling antique furniture. |
| Which photo would make the best cover for a book about old Japan? | `muse-ember-1.0` | IMG_00016 — Its ornate traditional Japanese temple/shrine roofs with gold leaf and carved crests perfectly evoke old Japan for a book cover. |
| | `muse-ember-1.1` | IMG_01267 — A traditional Japanese castle with white plaster walls, dark gray tiled roofs, and a massive dark stone foundation sits beside a calm green moat reflecting its image, with a small arched wooden bridge to its gated entrance. This iconic castle reflected in its moat instantly evokes historic, feudal Japan and makes a striking, recognizable cover. |

Where a model separated the id from its reason with `|`, it is shown as `—` so the table renders. Line breaks inside
an answer are joined into one line.
