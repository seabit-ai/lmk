# One config file per model

Date 2026-12-12. SAD with the owner. Status: points 1–5 decided. A ruling, not a go.

## Why
- `lmk up --choose` rewrites only the `name:` line (`configfiles.set_model_name`). Keys that belong to the old model stay;
  one of them, `draft_weights`, is refused for a tested model (`config.py`), so the service exits cleanly and does not come
  back. Logged twice in the backlog (2026-12-10), never fixed.
- The owner keeps nine `config.yaml.bak-*` copies in `~/.lmk/`: switching between models and wanting each one's tuning
  back is real use, done by hand today.
- The line already exists in the file: every key that follows the model lives under `model:` (name / repo / path,
  thinking, reasoning_effort, kv_cache_bits, speculative_decoding, draft, draft_weights, draft_tokens, ngram_table,
  context_length, experimental_speed_projection); `listen`, `cache`, `requests`, `log` belong to the machine.

## 1. The split (owner, 2026-12-12: "agree, A")
Each model gets its own file holding exactly what is today the `model:` section. The main config names which one is in
use in a single line. `--choose` creates the file from the model page's recommended configuration when it does not exist
yet, then changes that line; switching back finds the earlier settings untouched. The cache identity does not change: it
is computed from the model and the values, not from which file they came from.

Rejected:
- **B: one file, `--choose` replaces the whole `model:` section and keeps the old one aside.** Smallest change, but
  switching back means digging the old section out — half of what the owner does by hand with `.bak` files.
- **C: several model sections in one file, one marked active.** Every model's settings in one place invites editing
  the wrong section.
- **D: write a file for every tested model up front** (owner asked, 2026-12-13; kept as decided: "Ok"). Files are never
  overwritten, so the recommendation would freeze on the install day for models not used yet; models that do not fit or
  were never downloaded leave files nobody needs. Editing the `model:` line by hand already works: `lmk up` writes a
  tested model's file from its page when it is missing.

## 2. Where they live (owner, 2026-12-12: "agree")
`~/.lmk/model-configs/<name>.yaml`, next to `config.yaml`. The file name is the name the main config's line uses. For a
tested model it is the model's name (`qwen4-35b-a3b-4bit.yaml`), and that is what lmk writes; for a HuggingFace repo or
a local folder the user picks the name and writes `repo:` or `path:` inside.

Rejected: **`~/.lmk/` itself** (mixed in with `app`, `bin`, `python`); **`models.d/`** (`.d` means "every file in here
applies", here one does); **moving `config.yaml` into a new `config/` folder** (every existing install and document
changes path, for no gain to the user).

## 3. The line and the file (owner, 2026-12-12: "agree")
- Main config: `model: qwen4-35b-a3b-4bit` — the file's name in `model-configs/`, without `.yaml`.
- A model file has the same shape as the model page's Recommended configuration: a `model:` section with the keys under
  it. The page's block pastes as a file unchanged, and an old config's `model:` section moves over unchanged.
- A model file holds the `model:` section and nothing else; `listen`, `cache` or any other section there is an error
  naming the line, not merged (otherwise one key can have two values and a rule for which wins).
- The model id clients send still comes from `name` / `repo` / `path` inside; the file name is a label, renaming it
  changes nothing for clients.

Rejected: **keys at the top level, no `model:` wrapper** — one less indent, but the page's block no longer pastes as is.

## 4. Moving an existing config over (owner, 2026-12-12: "agree")
- `lmk serve` reads both shapes: `model:` as a section is the old one, as a name points at the file. After an upgrade the
  service launchd starts keeps running on the old file.
- `lmk up` on an old file moves it once: the `model:` section's text, comments included, into
  `model-configs/<name>.yaml`; one line `model: <name>` in its place; the original kept as `config.yaml.bak-<date>`; one
  line printed saying where the settings went. `lmk up` is the command the user types and already writes the config.
- README and the example show the new shape only.

Rejected: **refuse the old shape** (an upgrade stops the service, and the user does not see why); **a separate
`lmk migrate`** (a decision the user should not have to make, one more command to know); **move only on `--choose`**
(two shapes live on users' machines for good, and every report starts with "which one is yours").

## 5. Examples (owner, 2026-12-12: "agree")
Two, each the shape of the file it shows, both rewritten at every `lmk up`:
- `~/.lmk/config.yaml.example`: the main config — `model: <default>` with the tested names as commented lines, then
  `listen`, `cache`, `requests`, `log`.
- `~/.lmk/model-configs/model.yaml.example`: a model file with every model key, wording as today's `model:` section.
  Only `*.yaml` in that folder is a model file.
- A model file lmk writes (the page's two or three lines) starts with a comment pointing at `model.yaml.example`.

Rejected: **the tested names as commented lines in `config.yaml` itself** (my proposal, 2026-12-13, withdrawn): the
seeded config full of comments is what the owner called noise on 2026-09-22; the list lives in the example and in
`lmk up --choose`.

Also rejected: **one example with the model file as a commented block** — the example stops being a config that runs, and
copying the model part means uncommenting and re-indenting.
