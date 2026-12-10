# exp04 — a conversation cached by the released build is still a cache hit after the deploy

## 目的
Acceptance 4 of the design's point 5, the direct evidence that the tokens did not change: a conversation processed
by the build that renders with the template (v0.8.3) must be found in the cache by the build that renders with code.

## 方法
Resident service, recommended combination (see exp03). `probe.py` builds one conversation of about 30k tokens with
tools (system prompt, tool calls, tool results cut from this repo's docs) and sends it with `max_tokens: 16`.
- `before-1`: on the released build — processes the conversation (mostly uncached).
- `before-2`: the same request again on the released build — what a hit looks like on this conversation.
- deploy the branch (`make install`, which restarts the service);
- `after-1`: the same request on the new build.
For each, the prompt size and the uncached token count are read from that request's `LmkChatDone` line in the
service log.

## 预期（跑之前写）
1. `before-2`: uncached under 1,100 tokens (80% — a hit re-reads at most the last cache block or two).
2. `after-1`: prompt tokens equal to `before-1`'s (90%) and uncached within 600 tokens of `before-2`'s (80%). If the
   code renderer's tokens differed anywhere, the uncached count would be most of the 30k.

## 运行
`./before.sh`, then the deploy, then `./after.sh` (which sends the request twice: `after-1`, `after-2`)

## 结果
Run 2026-12-09 (`raw/result.txt`, `raw/run.log`). The conversation is 34,172 prompt tokens, and the text happens to
spell markers: both builds report 5 spellings kept as text.

| request | build | prompt tokens | not from the cache | restored from | first token after |
|---|---|---|---|---|---|
| `before-1` | v0.8.3 (template) | 34,172 | 34,172 | — | 118.2 s |
| `before-2` | v0.8.3 (template) | 34,172 | 1 | memory | 0.12 s |
| `after-1` | the branch (code) | 34,172 | **124** | disk, 34,048 tokens | 1.39 s |
| `after-2` | the branch (code) | 34,172 | 1 | memory | 0.12 s |

Against the expectations: both held. The build that renders by code found the conversation the template build had
cached, up to the last cache block; had any token before that differed, the count would be in the tens of
thousands. Because the conversation spells markers, this is also PFC-001's choice seen end to end.

Checked afterwards (owner asked): `before-1`'s cold read, 34,172 tokens in 118 s = 289 tokens a second, is this
model's ordinary speed at that size, not a slow one. I first wrote "far below this model's usual cold read" with
another model's figure in mind. The resident service's own log has earlier cold reads of the same model on the same
Mac with no other request running: 36,278 tokens at 288 tok/s, 36,394 at 288, 42,387 at 279, 71,317 at 237; the
model page's 314–331 tok/s is measured on about 4,000 tokens. Those log lines are requests that happened, not a
controlled run, and the time includes the first generated token.

`raw/text.txt` (the frozen text, `cat docs/design/*.md` at lmk 0857da8) is not kept: it is a copy of files already
in this repo at that commit.
