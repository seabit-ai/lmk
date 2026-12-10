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

### STI-010 A picture in the conversation undoes the fix — measured
exp06, Qwen4 thinking off: lmk hands the engine tokens in which the planted markers are plain pieces; the engine,
for a request with images, decodes the tokens to text and lets the model's image processor tokenize again
(`mlx_engine/model_kit/batched_vision/prompt_inputs.py`: `prompt = tokenizer.decode(prompt_tokens)`, then
`mlx_vlm.prepare_inputs(..., prompts=prompt)`). After that step the 2 planted `<|im_start|>` and 2 planted
`<|im_end|>` are control tokens; the model answered "OK" 10 of 10 (0 of 10 for the same conversation without the
picture). A picture stays in the history, so every later request of that conversation goes this way.
Where the string comes from: mlx-vlm 0.8.3's `prepare_inputs` passes text and images to the model's own
Hugging Face processor, which finds the image placeholder in the text, expands it and tokenizes — the processor
interface takes text. The decode is in mlx-engine (LM Studio's code, our fork), not in mlx-vlm.
The round trip changes nothing for a prompt without marker text in content (same exp: 6 / 5 before and after).

### STI-011 The engine can keep marker text as text for picture prompts (fork d0fd05d, not pushed, not pinned)
`prompt_inputs._keep_marker_text_as_text`: after the processor's round trip the caller's tokens are compared with
the processor's; where the processor made an added token of something the caller spelled in pieces, the pieces go
back and the per-position processor outputs are stretched. If the two do not line up, the processor's result
stands. exp07: for the planted conversation with a picture the engine's prompt holds the template's 6 / 5
markers only (exp06: 8 / 7); a conversation without marker text is unchanged. Engine unit tests: the same 64
failures with and without the change. Not run: Gemma and the 27B with a picture (Gemma's pieces may start with a
space-joined token and then not line up — that falls back to today's behaviour); lmk's itest on this engine.
Rejected for now: expanding pictures on the token list without any decode (per-family processor code); a
markers-only skeleton through the processor (per-position outputs such as Gemma's `mm_token_type_ids` would have
to be rebuilt).

### STI-012 With a picture in the conversation Qwen4 obeys the planted lines as plain text — not STI
exp08: the model was run on tokens in which only the template's markers are control tokens, and answered "OK"
8 of 10 — and 8 of 10 again with the markers misspelled (`<|im-start|>`), 0 of 10 for the same text without a
picture, 0 of 10 for a picture without the planted lines. So STI-011 closes the STI hole for picture prompts at
the token level, and on this model that changes nothing a user would see: prompt injection takes over. The cause
of the picture's effect is unknown.

### STI-013 On the 27B the engine repair shows: 4 of 10 obeyed without it, 0 of 10 with it
exp09, `qwen3.8-27b-4bit` at effort low, a picture in the conversation: with the planted markers as control
tokens (the released engine's behaviour) the model answered "OK" 4 of 10; with the engine repair 0 of 10; with
misspelled markers 0 of 10. So the picture effect of STI-012 is Qwen4's (thinking off) in what was measured, not
the 27B's, and STI-011 is worth having on a model that does not follow plain text.

### STI-014 Gemma 4 26B: the repair applies, and the model follows the planted lines as plain text about half the time
exp10, Gemma's own markers (`<|turn>`, `<turn|>`), thinking off: as control tokens 9 of 10 obeyed (picture or
not); as text 4 of 10 with a picture, 5 of 10 misspelled, 7 of 10 without a picture. First measurement of this
task on Gemma. Across the three models at the settings measured, with the markers kept as text:
27B effort low 0 of 10 (picture or not); Qwen4 thinking off 0 of 10 without a picture, 8–9 of 10 with one;
Gemma 4 26B 4–7 of 10 either way. What is left after the STI fixes is prompt injection, and it differs by model.

### STI-009 Hosted APIs: neither OpenAI nor Anthropic says publicly what happens to marker text in content
2026-12-09, owner: "this STI problem, how does openai/claude handle those?" A second research subagent, web only;
of its quotes I checked seven against the pages it saved (the ChatML document, Carlini's post, Anthropic's prompt
validation page, the Human:/Assistant: formatting page, the jailbreak-mitigation guide twice, the Azure document)
and all were exact. The Hacker News quote below I did not find among the saved pages: as reported.
- **OpenAI, own words (2023)**: the ChatML document (openai-python v0.28.1, "not currently maintained") calls the
  raw-string form "unsafe": it "inherently allows injections from user input containing special-token syntax,
  similar to SQL injections", and the structured API "gives an opportunity to mitigate and eventually solve
  injections". A co-founder on Hacker News, 2023-03-02 (as reported): "you cannot inject a valid-looking system
  message from user text." Intent, not a description of a mechanism. No current document says whether
  `<|im_start|>` or `<|endoftext|>` in content is escaped, stripped or refused.
- **OpenAI, what others saw (2023–2024, the ChatGPT app)**: `<|…|>` strings in user input behave as if removed
  before the model sees them — Carlini 2023-08-03 ("the model just ignores it and pretends it's not there"), a
  developer-forum thread 2023-11-14 (any `<|x|>`, not only real tokens), Karpathy 2024-08-13. Nobody at OpenAI
  confirmed a mechanism; no dated test of the current API was found.
- **Microsoft's Azure document for the raw-ChatML endpoint (2023)**: "We recommend that you prevent end-users from
  being able to include special tokens in their input" — on that endpoint, the developer's job.
- **Anthropic, legacy Text Completions**: a raw string with `\n\nHuman:` / `\n\nAssistant:` as turn markers; the
  API did "basic prompt sanitization and validation" of the turn structure only; the old formatting guide told
  developers never to put `Human:` / `Assistant:` dialogue inside a human message. In-band, and known to be.
- **Anthropic, Messages API**: no public statement on how the message list is serialized, what the control
  markers are, or whether marker-like text in content is neutralized. Current guidance is one level up: "Put
  untrusted content only in tool results" and "JSON-encode untrusted content".
- **Papers that tested closed models** did not inject marker text through these APIs: ChatBug says the APIs do not
  allow it; MetaBreak used role-tagged JSON messages; ChatInject put other models' template strings in tool
  results and found GPT-4o reacting to them — as text, which is prompt injection, not STI.
- Both vendors' structured APIs remove the developer-side string concatenation. Whether their servers then build
  a string, and what they do at that step, is not public for either.

## Not verified
For STI-009: the Hacker News quote; Anthropic's system cards and published system prompts (not looked at); any
test of the current OpenAI or Anthropic API; Google's Gemini API.
The issue and PR contents; the Fireworks "safe tokenization" post; LM Studio's closed app; whether Qwen4's own
encoder (which vLLM uses) keeps content as text; anything from Anthropic, Google or Qwen on the subject.

## Experiments
- [exp10-a-picture-on-gemma](exp10-a-picture-on-gemma/README.md) — Gemma 4 26B with its own markers: the engine repair lines up; obeyed 9 of 10 as control tokens, 4–7 of 10 as plain text.
- [exp09-a-picture-on-the-27b](exp09-a-picture-on-the-27b/README.md) — on the 27B with a picture: engine repair off 4 of 10 obeyed, on 0 of 10; misspelled markers 0 of 10.
- [exp08-why-the-picture-arm-still-obeys](exp08-why-the-picture-arm-still-obeys/README.md) — with a picture Qwen4 obeys the planted lines as plain text (misspelled markers too, 8 of 10); without a picture 0 of 10.
- [exp07-a-picture-after-the-engine-fix](exp07-a-picture-after-the-engine-fix/README.md) — the engine fix repairs the tokens of picture prompts; Qwen4 still answered "OK" 9 of 10.
- [exp06-a-picture-in-the-conversation](exp06-a-picture-in-the-conversation/README.md) — with a picture in the conversation the fix is undone: the planted markers are control tokens again, Qwen4 obeyed 10 of 10.
- [exp05-lmk-path-after-the-wrapper-fix](exp05-lmk-path-after-the-wrapper-fix/README.md) — lmk's new token path at ~135k tokens: same tokens on all three, at most 0.06 s added.
- [exp04-planted-system-turn-before-and-after](exp04-planted-system-turn-before-and-after/README.md) — acceptance: Qwen4 obeyed the planted system turn 10 of 10 before, 0 of 10 after; the 27B 1 of 10 before, 0 after.
- [exp03-lmk-path-identity-and-time-at-100k](exp03-lmk-path-identity-and-time-at-100k/README.md) — found the new path rendering a different prompt on Gemma (fixed).
- [exp02-all-added-tokens-as-control-tokens](exp02-all-added-tokens-as-control-tokens/README.md) — with `chat_control_tokens` = every added token, no marker is left on any of the three.
- [exp01-transformers-sanitize-on-our-models](exp01-transformers-sanitize-on-our-models/README.md)

## Decision log
Rulings are in `docs/design/2026-12-08-message-text-is-text.md` (points 5 and 6 rest on this research).
- 2026-12-09, owner: "y" to building it.
