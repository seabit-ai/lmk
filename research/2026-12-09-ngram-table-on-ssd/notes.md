# The n-gram embedding table: can it stay on SSD? (NGT)

Question (owner, 2026-12-09): another engine runs Qwen3.8-Flash-Next by tiering its weights. On a Mac the only
tier that transfers is "leave it on SSD". The n-gram embedding table is a lookup table and about a third of the
weights (FNX notes; Qwen4 35B-A3B 4-bit: 11.5 GB of 32.1 GB). Tried here on the listed Qwen4 only.

## Findings

### NGT-001 — why the table is in memory today
Read in mlx-vlm as pinned (`mlx_vlm/models/qwen4_exp/ple_storage.py`, `qwen4_exp.py`, `utils.py`):

- A table stored as floats (BF16/F16/F32) is mapped from the weight file automatically at load.
- A **quantized** table "retains its existing loading path": it is loaded into memory like any other weight,
  unless the model directory was prepared beforehand (`prepare_external_ple_model`: a second directory of hard
  links to the weight files, an index without the table, a manifest of the table's byte ranges, and
  `text_config.ple_storage` in `config.json`). Nothing does that preparation on its own.
- `lmstudio-community/Qwen4-35B-A3B-MLX-4bit` has a quantized table (4-bit, group size 64). The preparation
  refuses it: `unsupported PLE quantization: {'bits': 4, 'group_size': 64, 'mode': 'affine'}` — its list of
  layouts has group size 32 only. The reading code itself takes the group size from the manifest.

So two things stand between the listed model and a table on SSD: nobody prepares the directory, and the
preparation does not accept this build's group size. Whether adding group size 64 to that list is enough is
what exp01 tries.

## Decision log
- 2026-12-09 — owner: "y, run it on Qwen4". Flash-Next is not touched; tiering the experts is not attempted.
