# "Prefix cache on SSD": what it is called, and who else has it

Date 2026-12-12. Why: the owner asked whether "an SSD LRU for the prefill cache" has an official name, and who besides
lmk and strata supports it. Finding prefix `SPX-`. This updates `2026-09-20-local-server-survey` (SVY-001), three months on.
**Everything here was read from web pages and source code; nothing was run.** One claim was re-checked by hand (SPX-004).
Sources: official docs, READMEs, release notes, source files on GitHub, papers. Each row carries its source.

## Findings

### SPX-001 There is no single official name; three vocabularies
- **Hosted APIs** (the name users know): "prompt caching" (Anthropic, OpenAI, xAI), "context caching" (Google, DeepSeek,
  Kimi, Alibaba "Context Cache"). None of them says where the cache lives, except:
  - **DeepSeek, 2024-08-02: "DeepSeek API introduces Context Caching on Disk"** — "caches content that is expected to be
    reused on a distributed disk array" (https://api-docs.deepseek.com/news/news0802; zh: "创新采用硬盘缓存").
  - OpenAI's 24h retention "may store encrypted key/value tensors in GPU-local storage"
    (https://developers.openai.com/api/docs/guides/prompt-caching.md).
- **Engines**: "prefix caching" for the hit-and-skip part (vLLM "Automatic Prefix Caching", SGLang "RadixAttention");
  "KV cache offloading" for the lower tiers; SGLang calls the whole thing **"hierarchical KV caching" (HiCache)**,
  llm-d calls it a **"Tiered Prefix Cache"**.
- **Papers** coin a system name each time; closest to lmk's design is **CachedAttention / AttentionStore** (USENIX ATC '24,
  https://arxiv.org/abs/2403.19708): an idle session's KV is saved to a hierarchical store and reloaded when it resumes.
  Others: Mooncake "KVCache-centric" (FAST '25), IMPRESS "multi-tier prefix KV storage" (FAST '25), Pensieve "stateful LLM
  serving" (EuroSys '25, GPU+CPU only), LMCache "KV cache layer" (arXiv 2510.09665).
- **"Persistent KV cache"** as a formal name: not found in any major source. No common term names the "survives a
  restart" property.

Best phrases: for engineers, **"tiered prefix cache"** / "prefix caching with KV offload to SSD"; for users,
**"context caching on disk"** (DeepSeek's).

### SPX-002 Datacenter stacks: all have a disk tier now, all opt-in, none promise it survives a restart
| System | Term | Disk tier | Eviction | Restart (documented) | Source |
|---|---|---|---|---|---|
| vLLM `OffloadingConnector` (since v0.22) | "KV offloading … to slower but larger tiers" | `TieringOffloadingSpec` `type: "fs"` | `lru` (default) / `arc`; disk files are not evicted ("delete old subdirectories") | not stated; files named by block content hash | docs.vllm.ai/en/latest/features/kv_offloading_usage/ ; vllm.ai/blog/tiered-kv-offloading (2026-09-10) |
| LMCache | "KV cache layer" | L2: local disk / FS / GDS; remote Redis, S3, Mooncake | L1 LRU/ARC; L2 per adapter | not stated for disk | docs.lmcache.ai |
| SGLang HiCache | "hierarchical KV caching", L1 GPU / L2 host / L3 storage | `--hicache-storage-backend` file, mooncake, hf3fs, nixl… | radix `lru` default | not stated; `file` backend "for demonstration", `/tmp/hicache` | docs.sglang.io/advanced_features/hicache_design.html |
| NVIDIA Dynamo KVBM | G1 GPU / G2 host / G3 "Local SSD NVMe-backed KV block pool" / G4 remote | yes | not named | not stated | docs.nvidia.com/dynamo (kvbm-design) |
| TensorRT-LLM (KV cache manager V2, 1.4) | block reuse, "radix search tree" | `disk_cache_size`, `disk_cache_path` | "prioritized LRU" | not stated | nvidia.github.io/TensorRT-LLM/1.4.0rc4/features/kvcache.html |
| Mooncake Store | "multi-level cache design across DRAM and SSD/NVMe" | `--enable_offload` | SSD: none (default) / fifo / lru | store process outlives the engine; disk durability not stated | github.com/kvcache-ai/Mooncake |
| llm-d 1.0 | "Tiered Prefix Cache" (HBM → CPU → shared filesystem) | via the engine's connector | connectors do not evict the shared tier | a fresh pod restores from the shared FS | llm-d.ai/docs/well-lit-paths/foundations/tiered-prefix-cache |

Common shape: blocks addressed by a hash of the token sequence, so a disk hit is found by the same lookup as a GPU hit;
writes to slow tiers are asynchronous; eviction is LRU-family.

### SPX-003 Local / Mac servers: four ship an automatic disk tier; three claim it survives a restart
| Project (version, date) | Term | Auto prefix lookup | Disk | Eviction | Size limit | Survives restart | Source |
|---|---|---|---|---|---|---|---|
| **oMLX** 0.8.5 (2026-12) | "paged SSD cache", hot/cold tier | yes, 256-token blocks | yes | LRU (code) | `--paged-ssd-cache-max-size`, `auto` = 50% of free + existing | **yes** (README; code scans at startup) | github.com/jundot/omlx, `omlx/cache/paged_ssd_cache.py` |
| **vMLX** 1.6.95 (2026-12-09) | "Disk Cache (L2)", "Block Disk Cache" | yes | yes; default on with batching + prefix cache | LRU by last access (code) | `--block-disk-cache-max-gb`, 10% of volume | **yes** (README: "survives server restarts") | vmlx.net, github.com/jjang-ai/vmlx |
| **Ollama**, MLX runtime only, v0.40.22 (2026-12-05) | "Conversation paging" | yes (prefix trie) | yes, **on by default** | oldest first + 24 h expiry | `OLLAMA_KV_CACHE_DISK_SIZE`, 10% of the filesystem, keeps 5% free | **yes** (release notes, re-checked SPX-004) | github.com/ollama/ollama/releases/tag/v0.40.22 |
| **vllm-mlx** 0.6.0 (2026-10-20) | "SSD-tiered KV cache" | yes | `--ssd-cache-dir` | LRU (code) | `--ssd-cache-max-gb` 10 | not claimed (code reloads its SQLite index at start) | github.com/waybarrios/vllm-mlx |
| LM Studio mlx-engine (main, 2026-12-05) | "VLM prompt cache disk store" | yes | yes, **temporary** | LRU (code) | 30 GiB, ≤ ¼ of free disk | **no** — `storage=temporary cleanup=model_unload_or_process_exit` | github.com/lmstudio-ai/mlx-engine `blob_store.py` |
| llama.cpp llama-server b13171 (2026-12-11) | "prompt cache" `--cache-ram`; `--slot-save-path` | RAM only | manual save/restore of a whole slot | — | `--cache-ram` 8192 MiB | manual only | server README; disk-cache PR #32303 open, #26408/#28092 closed unmerged |
| stillwarm (wraps llama-server) | "sessions survive restarts" | no, keyed by session name | yes | LRU under a disk budget | `disk_budget_gb` | yes (README) | github.com/vimalnakrani08/stillwarm |
| mlx-lm server 0.32.2 | `LRUPromptCache` | RAM only | no (`--prompt-cache-dir` PR #1405 closed unmerged) | LRU | count / bytes | no | github.com/ml-explore/mlx-lm |
| koboldcpp, exo, Jan | — | — | no (koboldcpp: "not yet planned", 2026-12-11; exo PR #2618 open; Jan request #8405 open) | — | — | — | their GitHub |

Caveats read in their own docs/code:
- vMLX contradicts itself on whether the disk copy is quantized (README diagram "q4/q8 for storage" vs site/code "not
  quantized"); hybrid-model state on disk is off unless `VMLX_ENABLE_SSM_DISK_CACHE=1`.
- Ollama: open issue #20253, cache not reused when the thinking level changes (qwen4 35b) — the same thing lmk handles by
  making effort a server constant.
- oMLX stores hybrid (GDN / Qwen4 QSA) state per block boundary; SVY-003's open issues (#3699, #3608) not re-checked here.
- stillwarm README: restore is "silently-ineffective" under SWA unless `--swa-full`.

### SPX-004 Re-checked by hand: Ollama's release notes
`api.github.com/repos/ollama/ollama/releases/tags/v0.40.22` (anonymous), verbatim: "Ollama's MLX runtime now pages inactive
conversations to disk and restores them when you come back. Returning to a long chat after the model was unloaded, another
model was used, or Ollama restarted, picks up from the last saved checkpoint instead of reprocessing the prompt." and
"unused conversations expire after 24 hours and can use up to 10% of the filesystem". Matches the agent report.

### SPX-005 What changed since SVY-001 (2026-09-20)
- Then: oMLX, vMLX, llama.cpp slot save (+ stillwarm) on the list; LM Studio explicitly temporary.
- Now: add **Ollama (MLX runtime, on by default)** and **vllm-mlx**; LM Studio still temporary; llama.cpp still manual.
- "Survives a restart" is claimed by oMLX, vMLX, Ollama, stillwarm — all **on the docs' word**; only oMLX was ever run by
  us (SVY-005, Qwen3.8-27B, hit after restart matched before restart). No datacenter stack documents it.

## Not checked
- None of the servers was run here. Hit rates on hybrid models (Qwen4 family) after a restart are unmeasured for all of them.
- Kimi TTLs, Gemini implicit-cache details came from search summaries, not pages read in full.
- Mooncake's SSD page came through search snippets (direct fetch returned an empty page).
