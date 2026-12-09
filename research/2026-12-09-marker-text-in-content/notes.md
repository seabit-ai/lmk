# Marker-looking text in message content: what other products do

2026-12-09. Owner, during the design dialogue `docs/design/2026-12-08-message-text-is-text.md` (point 5): "can you
go to do some research on how other product solve this problem?"
Method: a research subagent read shallow clones of each project (HEAD of 2026-12-09) and GitHub issues; I checked
14 of its quotes against the clones (llama.cpp, mistral-common, tiktoken, harmony, transformers, vLLM) and all
were exact. Everything else is as it reported. Nothing was run except exp01.

## Findings
### STI-001 Most servers that render through a template into one string let content become control tokens
llama.cpp server, Ollama (it runs llama-server), TGI, vLLM's generic path, mlx-lm's server and LM Studio's
mlx-engine all tokenize the rendered string whole. No handling was found in any of them.

### STI-002 llama.cpp built the mechanism and has not connected it
Its Jinja engine marks every output character as template or input ("Input marking: security against special
token injection", `common/jinja/README.md`); the server flattens the marked parts to one string
(`server-common.cpp:1766`) and tokenizes with `parse_special = true`. Tracking issue #28249 is open ("Wire it up
to server" unticked); `| tojson` and `split | join` drop the marks (#33366, open). Not verified by me: the issues.

### STI-003 Three families of fix exist
1. **No string stage**: each message is encoded on its own and control ids are inserted as integers —
   mistral-common ("special tokens are never encoded directly"), OpenAI's harmony (`encode_ordinary` for text),
   vLLM's renderers for some models. Needs the template rewritten as code, per model family.
2. **Track origin through the template**: llama.cpp (STI-002); transformers PR #49609 (open).
3. **Mark marker-looking text in content before rendering, encode those spans without added tokens**:
   transformers `sanitize_control_tokens` (STI-004); vLLM's DeepSeek V4.1 tokenizer (a per-request nonce and a
   tokenizer copy without the added vocabulary).
tiktoken does a fourth thing: it raises when text spells a special token, unless the caller allows it.

### STI-004 transformers has family 3 as an option, and lmk's pinned version already carries it
`apply_chat_template(..., tokenize=True, sanitize_control_tokens=True)`: control-token spellings in messages,
tools and template variables are wrapped in two private-use characters before rendering and those spans are
encoded without added tokens. Off unless the model's `tokenizer_config.json` turns it on. Its control-token set is
the special tokens plus the added tokens that occur in the template text. Stated limits: only whole tokens; dict
keys are not covered; not available with `tokenize=False`. Present in lmk's venv (transformers 5.26.0, checked by
import). lmk's engine renders with `tokenize=False` and tokenizes afterwards, so it does not get it today.

### STI-005 On our three tokenizers the option leaves ordinary conversations' tokens untouched
exp01: identical token lists for a conversation without marker text (27B, Qwen4, Gemma 4 26B); every marker the
chat templates use comes out as text when planted in a tool result; on the two Qwen tokenizers six
code-completion markers (`<|fim_prefix|>` … `<|file_sep|>`) are still tokens.

### STI-006 Named in the literature, and one CVE
Papers: "Virtual Context" (arXiv 2406.19845), "ChatBug" (2406.12935), "ChatInject" (2509.22830), "MetaBreak"
(2510.10271). vLLM advisory GHSA-hpv8-x276-m59f / CVE-2026-44222 (a denial of service by text that spells special
tokens). Titles and summaries only; none of it read by me.

### STI-007 Naming every added token a control token closes the gap
exp02: `tokenizer.chat_control_tokens = list(tokenizer.added_tokens_encoder)` — the six Qwen leftovers of STI-005
become text too; ordinary conversations still get today's tokens, on all three tokenizers.

### STI-008 Built: the planted system turn is no longer obeyed
exp04 (10 runs an arm, model's own sampling): Qwen4 thinking off answered "OK" 10 of 10 before and 0 of 10
after; the 27B at effort low 1 of 10 before, 0 after. exp05: no token changes for a conversation without marker
text at ~135k tokens, at most 0.06 s more before admission. Not covered: requests with images.

## Not verified
The issue and PR contents; the Fireworks "safe tokenization" post; LM Studio's closed app; whether Qwen4's own
encoder (which vLLM uses) keeps content as text; anything from Anthropic, Google or Qwen on the subject.

## Experiments
- [exp05-lmk-path-after-the-wrapper-fix](exp05-lmk-path-after-the-wrapper-fix/README.md) — lmk's new token path at ~135k tokens: same tokens on all three, at most 0.06 s added.
- [exp04-planted-system-turn-before-and-after](exp04-planted-system-turn-before-and-after/README.md) — acceptance: Qwen4 obeyed the planted system turn 10 of 10 before, 0 of 10 after; the 27B 1 of 10 before, 0 after.
- [exp03-lmk-path-identity-and-time-at-100k](exp03-lmk-path-identity-and-time-at-100k/README.md) — found the new path rendering a different prompt on Gemma (fixed).
- [exp02-all-added-tokens-as-control-tokens](exp02-all-added-tokens-as-control-tokens/README.md) — with `chat_control_tokens` = every added token, no marker is left on any of the three.
- [exp01-transformers-sanitize-on-our-models](exp01-transformers-sanitize-on-our-models/README.md)

## Decision log
Rulings are in `docs/design/2026-12-08-message-text-is-text.md` (points 5 and 6 rest on this research).
- 2026-12-09, owner: "y" to building it.
