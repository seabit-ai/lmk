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
