# lmk backlog —— 现在到哪了、还欠什么

会变的东西放这里（`CLAUDE.md` 放不变的）。改了状态就回来改这份；条目做完就删，结论归到设计文档或 research。
最后核对：2026-09-26（2026-12-07 只加了 Qwen4 一节，其余未重核）。

## 现在到哪了
| 块 | 状态 | 出处 |
|---|---|---|
| 第一版 server（聊天 + 工具、思考分流、prefill 进度、调用方身份、warmup、持久化前缀 cache、图片输入） | 完成 | `docs/design/2026-09-19-lmk.md` |
| 开箱体验（`lmk pull/up/status/logs/down`、`~/.lmk/`、零必填配置的 example、HF 共享目录、`install.sh`） | 完成，已合 main | `docs/design/2026-09-20-lmk-oobe.md` |
| 内存护栏（加载前检查、准入队列四条规则、`requests.*` 三个配置、内存读数） | 完成，已合 main | `docs/design/2026-09-20-memory-guard.md` |
| 状态看板（`lmk status [-w]`：starting/prefill/decode、排队原因、刚结束的、cache 命中率） | 完成，已合 main | 同上 + `lmk/board.py` |
| 采样参数（temperature/top_p/top_k/min_p/repetition_penalty/stop；缺省读模型 `generation_config.json`） | 完成，已合 main | `docs/design/2026-09-21-sampling.md` |
| seed 可重放（fork 按请求、按生成位置取随机数；lmk 每次生成都有 seed，没带就抽，回给调用方；`LmkChatDone` 记 `seed`/`seedFrom`/`othersAtStart`/`othersPeak`） | 分支 `sampling-seed` + fork `lmk-seed`，单测过，**itest 未跑**（等 owner），未合 | `docs/design/2026-09-26-sampling-seed.md`、`research/2026-09-26-sampling-seed/` |
| 预热降级为最低优先级 + decode/prefill 进度随流推送 + 预热耗时行 + floor256 修复（"warmed N new tokens in Xs" / "already warm · Xs" / "yielded after Xs"，只算真正落进检查点的量） | 完成，已合 main | `research/2026-09-24-prewarm/`；机制设计在 kitten `docs/design/2026-09-24-llm-progress.md` |
| 自己的引擎路线：KV cache 量化（16/8/4 位）、投机解码（MTP 头 + DFlash2 两种草稿器，`model.draft`）、mlx-vlm 升级到 0.6.16、校验改普通前向；27B-4bit 缺省草稿器 dflash2（其余位宽仍 mtp）。已知限制：投机只单请求一次一条（多行探过 exp15，最多 1.16×，不做，SPD-021） | 完成，已合 main | `docs/design/2026-09-23-own-engine.md`、`research/2026-09-23-kv-cache-quant/`、`research/2026-09-23-speculative-decoding/`、`research/2026-09-24-engine-upgrade-vlm616/` |
| 智能评测 27B vs 122B（122B 不更聪明、只更快更省；27B + `reasoning_effort: low` 最佳，xhigh 每类都更差且常超限） | 完成 | `research/2026-09-23-intelligence-27b-vs-122b/`，模型页已据此更新 |
| `lmk up` 自动下载缺失模型/草稿器 + Homebrew tap（`brew install seabit-ai/tap/lmk`，`seabit-ai/homebrew-tap` 已建） | 完成，已合 main，tap 已发布 | `docs/design/2026-09-20-lmk-oobe.md` §D2、`packaging/homebrew/README.md` |
| `lmk bench` 金丝雀校验 + `lmk report`（一块可贴的 Markdown：机器/构建/引擎/配置/status/金丝雀答案/最近事件） | 完成，已合 main | README Benchmarks 节 |
| kitten 调用方身份头（`X-Lmk-Purpose` / `X-Lmk-Ref-Id`），kitten 集成测试从 `/lmk/v1/status` 读回名字 | 完成，已合 kitten main | kitten `merge cce7615` |
| repo | `github.com/seabit-ai/lmk`，公开（2026-09-22 起，v0.1.0），MIT；当前 `v0.7.1`。`brew install seabit-ai/tap/lmk` 或 `curl \| sh`；owner 机器 `make install` 部署，launchd 常驻 | — |
| n-gram 嵌入表留在 SSD（`model.ngram_table`，Qwen4 家族）+ 上表 `qwen3.8-flash-next-oq4e`（96 GB 起，表自动留 SSD） | 完成，已合 main（2026-12-10）；96 GB 以外的机器都没实测 | `docs/design/2026-12-09-ngram-table-on-ssd.md`、`research/2026-12-09-ngram-table-on-ssd/` |
| 一个模型一个配置文件（`~/.lmk/model-configs/<name>.yaml`，config.yaml 只留 `model: <name>` 一行；`lmk up` 把老配置迁一次并留备份）+ Flash-Next 退出 README 表与 `--choose`（页留着，写明 strata 在这台机器上更快） | 分支 `per-model-config`，单测/lint/itest 过（itest 13 过 5 跳），owner 机器上迁移 + `--choose` 切到 Qwen4 照用户跑过（2026-12-12），**未合**；Flash-Next 页链接的 research 在分支 `agent-vs-strata` 上 | `docs/design/2026-12-12-per-model-config.md`、`docs/design/2026-12-11-lmk-after-strata.md` |
| `model.experimental_speed_projection`（strata 的 control vector 搬到 lmk：一个路径键，Flash-Next 专用，文件用户自己拿） | 分支 `refusal-direction` 实现并验收完（exp08），**未合**；fork `lmk` = `ad2fd74` **未 push**（`ENGINE_COMMIT` 已指向它，owner 要先 push fork）；没在 owner 机器上 `make install` | `docs/design/2026-12-10-experimental-speed-projection.md`、`research/2026-12-10-refusal-direction/` |

测试：单测 214、跳过 8（`make test`，468ed98）。集成测试与真机验收的数字按功能分散记在各自 `research/` 里，不在此复述。



## 2026-12-10 Flash-Next 自带的 MTP 头（研究 `FMT`，只有研究，没有产品代码）
- 能拆、能加载（mlx-vlm 的 `split_qwen4_exp_mtp`；fork 的类型表要加 `qwen4_exp_mtp`，`reset` 不收 `left_padding`）。
- 原样用更慢（散文 0.89×、代码 0.94×）：mlx-vlm 的 Qwen4-exp 前向在多 token 时逐 token 做投影乘法（`_row_invariant_quantized_projection`），
  2-token 校验约等于两步。把它换成普通批量乘法后端到端散文 1.18×、代码 1.32×，接受率不变，agent 任务全对（FMT-014）。
- 开草稿后贪心答案与不开时 8/8 不同（打不打补丁都一样）；质量评测没做。
- 待 owner 定：做不做成功能、补丁放 fork 还是提上游、拆头放在哪一步、与 speed projection 互斥要不要改。
- ~~`lmk up --choose` 换模型后留下不合适的 `speculative_decoding` / `draft_weights`~~：分支 `per-model-config` 起每个模型自己一个文件，换模型不再带着上一个的设置。

## 2026-12-10 experimental speed projection：还欠的
- 没验收的形状：比三个 agent 任务更长的会话、带图片的请求、96 GB 以外的机器、别的向量文件。
- 与投机解码同配目前直接拒绝启动——Flash-Next 的草稿头在主权重文件里，lmk 拆不出来，这个组合跑不起来；哪天能给 Flash-Next 加载草稿器，要先数投机校验那条路径再放开。
- owner 的 `~/.lmk/config.yaml` 当天加载不了（`name: qwen3.8-27b-4bit` 与 `draft_weights: official` 同在，10:38 被改过；是不是 `lmk up --choose` 留下的没核实——若是，就是产品 bug：`--choose` 换成实测模型时没清掉 `draft_weights`）。常驻 lmk 当天按 owner 的话停了，没再起。
- exp01–03 的数是"只在读 prompt 时投影"的包装量出来的（RDP-008），别当成这个功能的数引用。

## 2026-12-08 上下文上限怎么告诉客户端（已合 main `c71fb5b`；未 push，未发版，未部署到常驻服务）
- 设计 `docs/design/2026-12-08-context-limit.md`，依据 `research/2026-12-08-context-limit-in-api/`。
- 第 1 点已做：超长 prompt 在发出任何字节前拒绝，HTTP 400 + `error.code: context_length_exceeded`（exp03 真机验过，流式与非流式）。
- 第 2 点已做：`/v1/models` 带 `context_length` 与 `max_model_len`，值是本机实际在用的窗口（单测；没拿真实 agent 客户端读过）。
- 第 3 点已做：`model.context_length` 起限制作用，在用的窗口 = min(配置值, 内存装得下的值)（exp04、exp05 真机验过）。只限 prompt，不省内存。
- 第 4 点已做：回答写到窗口为止，`finish_reason: length`（exp06 真机：306 token，总数正好 4,096）。没量：思考把余量用光时客户端只拿到 `length` 没有回答；被截断的工具调用。
- 已知缺口：带图片的超长 prompt（准入前只数了文字 token）仍会走到引擎、按旧样子失败；引擎在流开始后出的任何错，流式客户端拿到的仍是空的 200。
- 没量：真实 agent 客户端收到这个 400 之后的反应；64 GB 机器上 Qwen4 显示 1M 的原因（等 owner 的日志行）。
- 编号撞名：这次调研的 `CTX-` 与 `research/2026-09-26-context-check` 的 `CTX-` 重了，引用时带目录名。

## 2026-12-07 首次使用（已合 main，09fc0ec；未 push，未发版）
- 设计与实现记录 `docs/design/2026-12-07-first-run.md`（A–D 四条裁决 + 文末"实现"）。首次 `lmk up` 出按内存筛过的实测模型表
  （`--choose` 重选）；模型第一次启动接着测一遍，Ctrl-C 跳过；装不下的检查在下载前；README 第一屏改成承诺 / 哪些 Mac / 两条命令。
- 验收：`make test` 293 过、`make lint` 过、`make itest` 10 过 3 跳过；真机（M3 Ultra 96 GB，临时 `LMK_HOME`）首次 `lmk up` 全程与
  Ctrl-C 跳过都跑通。README 的测量样例取自机器空闲时的重跑。欠：
  改动后真正的下载路径没走过（本机模型都已下好）；16 / 24 / 32 GB 的 Mac 上没有任何实测（24 GB 推荐 26B-A4B 那条把握不大）。
- 试跑里看到的（不是这次改的）：种子配置下 27B 思考开着，测量的 decode 探针全是思考，`answers start    prose '' · code ''` 是两个空引号。
- 待 owner 过目：`lmk up` 里的测量不印 benchmarks.md 那一行；`status` / `logs` / `report` 不再种配置文件。
- 发版时 `packaging/homebrew/lmk.rb` 的 caveats 改了一句，要随新 tag 一起拷进 tap。
- 流失率没有数：GitHub Traffic、tap 的 clone 数、草稿头在 HuggingFace 的下载数都没看过。
## 2026-12-07 Qwen4-35B-A3B（引擎升级已合 main `e6124b6`，fork `lmk` = `19005d2`，push 归 owner；进表的分支 `qwen4-wiring` 已合 main，未 push，未发版；合并后的树 `make test` 296 过、`make itest` 10 过 3 跳过）
- 取证 `research/2026-12-07-qwen4-spike/`（Q4-001..020，exp01–10）。lmstudio 4bit（32.2 GB）下一步首 token 0.24–0.31 秒，decode 69–70 tok/s，
  加载后 30.3 GiB（M3 Ultra 96GB，单请求，贪心，≤6.9k token，单次）。
- **第 1 段完成：fork 与上游 `bfe8e16` 合并**（merge，不是 rebase——我定的，待 owner 确认，Q4-015）。fork `lmk-qwen4` = `6681160` 合并 +
  `c720f1e` 上下文校验认 Qwen4 的多流隐状态 + `19005d2` 投机校验接到 mlx-vlm 0.8.3 的 cache 事务（Q4-020）。`ENGINE_COMMIT` = `19005d2`。
  27B 验收：`make test` 270 过、`make lint` 过、`make cache-compat` 过（不用升 `CACHE_FORMAT_VERSION`）；itest 缺省 10、thinking off 10、
  mtp 12、dflash2 12、kv8+dflash2 12 全过；带草稿的 bench 行没变差（exp10）。
- `19005d2` 上补齐（2026-12-07）：`make itest` 缺省 10 过、`make cache-compat` 过；`make install` 部署到 owner 机器（常驻 27B uncensored 4bit，
  MTP 草稿，16-bit KV），照 agent 的样子三轮带 `tools` 的对话：工具调用正确，第二、三轮 3,171 / 3,238 token 来自 cache（0.8 秒 / 4.5 秒），
  起草接受 193/249（78%，三个请求全带 tools）。
- **欠**：kv8 单独的 itest 在钩子修好后没重跑（kv8+dflash2 那轮覆盖了同一个测试）；kv8+草稿与 DFlash 的 bench。
- **要 owner 做**：push fork 分支（`lmk-qwen4`，或把 `lmk` ff 过去）之后 CI / install.sh 才拿得到这个 hash。
- **第 2 段：Qwen4 进表，分支 `qwen4-wiring`，未合**（Q4-021..023，exp11–13）。已做：`lmk status` 显示在用的力度、来源、该模型的其它档（向模板问出来的，
  27B 同样受益）；`reasoning_effort: off` 与冲突组合的报错说人话；`TestedModel` `qwen4-35b-a3b-4bit` + `docs/models/qwen4-35b-a3b-4bit.md` + README 表 +
  bench 行。门槛（exp12）：itest 思考开/关各 10 过；三个 agent 任务在 high/low/xhigh/off 各 5/5（缺省采样）；bench 四档一致（1,424 / 首 token 0.25 s / 69.7）。
  长 prompt（exp13）：31k / 107k / 324k 读得动、答得对，下一步 0.75 / 1.5 / 7.4 秒。真机：临时 home 里按名字 `lmk pull` + serve + status + 任务 2 轮。
  `make test` 272 过、`make lint` 过。**没做**：`make install` 把常驻服务换成 Qwen4（常驻是 27B，换不换是 owner 的事）；19005d2 之后没再跑 27B 的 itest（本分支只动了 lmk 侧）。
- 我定的、等 owner 过目：推荐配置 = `thinking: false`（exp15）；关思考只有 `thinking: false` 一种写法；1M 窗口照引擎公式写 1,033k 并在页上标"实测到 324k"；
  字面 `<think>` 与"数值放大"都写进 Known issues 而不拦上架；第一版 16-bit KV、无草稿。
- 质量评测做了（exp15，Q4-025/026）：27B-low 当天对照 138/138 · 120/120 · 30/30 · 15/15；Qwen4 关思考 137/138 · 113/120 · 25/30 · 15/15；Qwen4 low 137/138 · 111/120 · 23/30 · 15/15。
  **Qwen4 快一倍、不更聪明**；推荐配置改为 `thinking: false`。`high`/`xhigh` 按 owner 的意见没跑。评测自己的毛病：4 道数学题参考答案有争议、代码判分不认没闭合的代码块（9 月的 27B/122B 成绩带着同样的问题，旧 harness 没改）。
- "听指令"题库（exp16）：v0 试跑中；owner 要求分难度档、迭代几轮，题库稳定前数字不上模型页。
- **owner 已裁（2026-12-07）**：窗口写 1,033k 不加"实测到 324k"；推荐 `thinking: false`；字面标记与末位不稳定列 Known issues 不拦上架；
  无草稿、16-bit KV 作为 Known issue 上架。（“下一版做草稿与 8-bit KV”已撤，见下 2026-12-08。） 待 owner 授权合并 → v0.8.0。
- **合并前的验证做完了（2026-12-07，f1e5084）**：`make test` 273 过、`make lint` 过、`make itest`（27B）10 过 3 跳过；`make install` 到 owner 机器，
  带 tools 的两步对话第二步 1.2 秒（392 token 里 366 命中）、`lmk bench` 校验通过。全部上架模型在新引擎上重测（exp18），表与模型页已更新；
  `lmk bench` 的校验题预算 512 → 2,048，思考没完不再报 wrong output。
- 听指令题库：exp16（v0 试跑，Q4-027）→ exp17（v1，三档难度；Qwen4 关思考已跑完 Q4-028，27B low 那组 Q4-029：约束题与文件里的聊天标记都好于 Qwen4，“用中文回答”同样 9 场全没守住，no-tests 规则下 7/9 场撞 4,000 token 上限——原因没查）。数字在题库稳定前不进模型页。
  文件里的对话标记被当系统消息照做（Qwen4 3/3）：已写进模型页 Known issues；lmk 侧要不要转义是一个待设计的点。
- **2026-12-08 Qwen4 的草稿与 8-bit KV：量过，没建（分支 `qwen4-draft-kv8`，只有实验记录；Q4-030..032，exp19–22）。** 三条路各自的账：
  ① 自带 MTP 头（1.72 GB，可按字节范围单独取）：mlx-vlm 自己的循环里，缺省采样下代码 +13–22%、带工具结果的改写 +2–8%、散文 −18–21%；
  接进引擎要给这种“自带注意力 cache、要整段 prompt 隐状态”的草稿器写一套新轮次（几百行），还带着“恢复的 cache 没有隐状态”的限制。
  ② 第三方 DFlash 2（RadixArk，0.79 GB）：mlx-vlm 0.8.3 与 main 都不支持它的因果块，要从 SGLang 移植。
  ③ 8-bit KV：cache 省 40%，125k 处读速 1,464 → 635 tok/s，原因在 mlx-vlm 的稀疏核只吃浮点 key。**owner 裁（2026-12-08）：三条都不做，写给用户看——`docs/design/2026-12-08-qwen4-no-draft-no-kv8.md`，模型页 Known issues 已改。** 重开条件：mlx-vlm 支持因果 DFlash 2 块 / 给量化 key 做稀疏核。
- **2026-12-08 “下一步”走内存还是走磁盘（Q4-033/034，exp23–25）。** 引擎本来就把最近一个请求的状态留在内存里（一个位）；思考关、或客户端把
  `reasoning_content` 原样发回时，下一步从内存接上（107k：首 token 0.23 秒）。思考开且客户端只回答案时要往回裁，递归状态层裁不了，整份作废退回磁盘
  （107k：1.4–1.5 秒；27B 同样）。模型页已改。
  **已修（分支 `next-step-from-memory`，引擎 8f1aeee，exp26 / Q4-035；未合，fork 未 push）**：递归状态层在 prompt 末尾前一个 token 处留一份状态，
  回退在生成线程做。思考开、只回答案：27B 31k 1.91 → 0.47 秒，Qwen4 107k 1.4 → 0.29 秒。代价：这类模型最后一次 prefill 前向固定 1 个 token，
  原本就走内存的路径 Qwen4 107k 0.23 → 0.27–0.34 秒（owner 裁：不为这点时间加请求参数）。
  仍欠：一个位装不下两段交替的对话；内存里那份状态（324k 约 8 GB）护栏算没算进去没查；324k 第一次读回慢仍无解释（不是等写盘）。
- **2026-12-08 `lmk up` 的模型列表改版（分支 `model-list`，未合）**：owner 在 64 GB 机器上 brew 首装后提的——Qwen4 排第 8 只因为按下载大小排。现在手排（Qwen4、27B、122B、Gemma 26B / 31B / E4B），每行一句定位，大小写成 `32 of 64 GB`，推荐是独立标记（规则不变），27B 其它位宽收成一行、敲名字可选。设计 `docs/design/2026-12-08-model-list.md`。README 的 Models 表顺序没动（未裁）。
- **2026-12-08 brew 首次运行的提示（分支 `brew-first-run`，未合）**：装 1 GB 运行环境之前先说在装什么、装完接着跑用户敲的命令；brew 下不再印 `next: lmk up`。用 `packaging/homebrew/try.sh` 的步骤在临时目录验过（脚本本身被本机 brew 的一个无关清理错误打断，后半段手跑）。
- **2026-12-09 STI 与图片（分支 `sti-images-fix`，未合；fork `lmk` = `d0fd05d` 未 push；`ENGINE_COMMIT` 已指过去——push 顺序：先 fork 后 lmk）**：引擎 fork 加了 `_keep_marker_text_as_text`，带图的 prompt 经过 processor 来回后把调用方拆成碎片的标记放回去，对不上就保持原样。三个家族都量了（每组 10 次，标记保持为文字之后还照做的次数）：27B effort low 带图 4/10 → 0/10；Gemma 4 26B 带图 9 → 4，不带图 9 → 7；Qwen4 思考关 带图 9/10 不变（exp08：有图时它把那几行当纯文字也照做，标记拼错一样 8/10；不带图 0/10）。`make test` 311、`make itest` 12 过（新引擎）。
  剩下的是 prompt injection，按模型不同，已写进 Qwen4 与 Gemma 26B 模型页的 Known issues。没查：图片为什么让 Qwen4 更听文件的话；27B 带图的 prompt 多一个 `<|im_start|>`、64×64 的图占 322 token；Gemma 31B / E4B、各模型另一档思考设置。
- **用代码拼 prompt（27B、Qwen4、Qwen3.5 122B 都已合 main，最后一个是 `03a7b69`；常驻服务上是只含 27B 渲染器的构建；都未发版）**：设计 `docs/design/2026-12-09-prompt-from-code.md`（六点全裁；第 6 点：Qwen3.5 模板把助手正文里的 `</think>` 当切点，裁决是不切），验收 `research/2026-12-09-prompt-from-code/`（PFC-001..006，三个模板各五条全过）。`lmk/promptcode.py` 登记三份模板：Qwen3.8 27B、Qwen4 35B-A3B、Qwen3.5 122B（4bit 与 48gb 同一份；验收只加载了 48gb）。**欠**：Gemma 4 的 26B / E4B / 31B，每份单独开工；模板拒绝一段对话时客户端拿到哪个 HTTP 状态码没查；Qwen4 与 122B 的渲染器只在临时服务上验收。**顺带发现**：① 122B-48gb（思考关）对工具结果里埋的假 system 段 10/10 照做，有图无图都一样，纯文字也照做（exp09，已写进该模型页的 Known issues；4bit 版没量，分不清是模型还是 2–3 bit 量化）；② 122B 思考关时 `test_a_client_that_drops_the_thinking_still_continues_from_memory` 在 main 上也不过——每一轮都从磁盘而不是内存恢复，因为模板写历史里的助手段时不带生成时那个空 think 块（长对话上的代价没量）；③ 27B 冷读随长度变慢（日志：4k 约 320、3.5 万约 288、7 万约 237 tok/s），模型页只有 4k 一个数，受控测量没做。
- **四个问题的名字（owner 2026-12-09，表在 `docs/design/2026-12-08-message-text-is-text.md` 开头）**：STI（special token injection，已修，图片请求除外）· template reads content（模板渲染时拿内容里的标记做判断；已知存在，影响没查——27B 的 `<tool_response>` 检查在 STI 修复后会不会被用户内容触发，没构造过用例）· prompt injection（纯文字诱导，lmk 修不了）· flat provenance（协议里标不出内容的来源，没动）。
- **2026-12-09 消息内容里的标记当普通文字（已合 main `d57dad7`；未 push，未发版，未部署到常驻服务）**：设计 `docs/design/2026-12-08-message-text-is-text.md`（六点全裁），依据 `research/2026-12-09-marker-text-in-content/`（STI-001..008）。用 transformers 自带的 `sanitize_control_tokens`，全部 added token 算控制标记，只改 lmk。验收 exp04：埋的假 system 段 Qwen4 改前 10/10 照做、改后 0/10；27B 改前 1/10、改后 0/10。普通对话 token 不变（约 13.5 万 token，三个 tokenizer），开销至多 0.06 秒。
  欠：**带图片的请求没覆盖——已实测（exp06，STI-010）**：对话里有一张图，Qwen4 对埋的假 system 段 10/10 照做（同一对话不带图 0/10）。原因在引擎 fork 的 `prompt_inputs.prepare_prompt_inputs`：有图时把 token 解码回文字交给模型的图像处理器重切（mlx-vlm 只是转交给 HF processor，问题不在它）。修法设想（没验证）：不解码内容，只让 processor 处理占位符，在 token 列表里原地展开；Gemma 上没跑验收任务（ChatML 字串不是它的标记，要另写一份埋它自己标记的文件）；纯文字的诱导（假工具报错）这次不管，Qwen4 仍 3/3 照做。
- 欠：324k 之后第一次读回慢一倍的原因（exp14，Q4-024）；Qwen4 的 high/xhigh 质量；更难的题（多文件 agent 任务）；kv8 / 草稿 / 并发；`presence_penalty`。
- **TODO（owner 2026-12-07 要求记入）：Qwen4 把 ~1e-6 的扰动放大约 10^5 倍，是不是 bug、在哪**（Q4-019）。已排除分块代码与我们的合并；
  没分开的三种可能：mlx-vlm 的 Qwen4 实现、4-bit 量化、模型本性。区分实验：exp09 的加噪声探针换到 8-bit 或未量化权重（下载约 40 / 70 GB）；
  还敏感就对 PyTorch 参考实现——参考不敏感 = mlx-vlm 的 bug，报上游；也敏感 = 写进 Known issues。现在页上按"原因未明"写着；这条是否拦上架由 owner 定（输出随块大小 / cache 命中 / KV 精度漂移）。
- 本机留下的东西：HF cache 里的 `lmstudio-community/Qwen4-35B-A3B-MLX-4bit`（32 GB）；引擎 worktree `.engine/mlx-engine-qwen4`；
  exp01 用的上游引擎树与 venv 在会话临时目录，重启可能没了，重建方法在 exp01 的 `run.sh` 头部。

## 2026-11-01 prefill 块 512（分支 `prefill-chunk`，待合）与 sink-mask 修复（已合 main）
- 裁决 `docs/design/2026-11-01-prefill-chunk.md`；取证 `research/2026-11-01-sink-mask-review/`（SMR-001..013，exp01–05）。
- **fork 要 owner push**（`seabit-ai/mlx-engine` 分支 `lmk`：`c3ee66f` sink mask + `e863778` chunk 512）才能过 CI（install.sh 按 hash 下 tarball）。fork 分支 `kv-quant-chunk` 已作废删除。
- 欠：E4B 页的 Speed 表在 512 下重跑 `lmk bench`（exp05 量到 prefill 慢 9–11%）；122B / 26B-a4b / 31B 在 512 下没量（27B 差 <1%，推测同）；多于 2 个并发、小于 512 的块都没试。27B 在 512 下带草稿器的 bench 行已进 `docs/benchmarks.md`（exp06：接受率与 2048 完全一样）。
- Robert Price 的回信草稿在 owner 的 Gmail Drafts 里，待 owner 过目。

## 2026-10-29 已合 main、还欠的验收与未决（owner 2026-10-29 要求记入）
- **`make itest` 一次都没跑**，欠三项已合并的改动：MTP 草稿器（repo/path 模型）、cache.max_size 跨模型淘汰、`input_modalities()` 看视觉塔。
  对应最相关的 itest：`test_the_model_reads_an_image`（需要有视觉塔的模型）、`test_a_request_with_tools_drafts_when_a_draft_is_loaded`（`LMK_ITEST_DRAFT`）、
  `test_prefix_cache_survives_a_process_restart`。真机上按用户的样子跑过（见下面各节），但那不是 itest。
- **引擎后台线程死掉的处理（未裁）**：引擎对致命异常 `sys.exit(1)`，在 lmk 的同进程里只结束那个线程，进程不退，`lmk status` 仍报 up，之后每个请求 500。
  `stream: true` 的请求先发 200 再跑引擎，出错时 `server.py` 什么都不写就断连，客户端（kitten）只看到 `LmkConnectionDropped`。
  方案 A（lmk 侧）：检测线程已死 → 记一次 `LmkEngineDead` → 流已开始就写一条 SSE 错误事件、没开始就返回 503（消息只带异常末行，不放 traceback）→ 退出让 launchd 重拉。
  方案 B（fork）：给一个请求准备输入时出错只让这个请求失败。**未决：死后是退出让 launchd 重拉（推荐），还是留着报 503 直到 `lmk up`**（即 2026-09-24 候选第 4 条）。
- 补测：新模型（有视觉，官方 MTP 头）关掉 thinking 后的代码请求的接受率；上一次的数是在思考文本上量的（不带 tools 72%、带 tools 91%、合计 74%）。

## 2026-10-20 repo/path 模型用 MTP 草稿器（分支 `draft-for-any-model`，未合）
- 设计 `docs/design/2026-10-20-draft-for-any-model.md`（全部裁完）。已做：`lmk/drafts.py`（自带头转换、兼容检查）、`model.draft_weights`、
  `serve` 干净退出路径（`LmkDraftUnusable`）、`lmk status` 说明头从哪来、README/配置模板；单测 266 过。
- 真机验收（临时 lmk，端口 1299，社区 4-bit 微调版，自带头）：不带 tools 接受 244/310，带 tools 41/50，tool call 正确。载荷与原始输出在 owner 私有笔记，不在本 repo。
- 欠：`make itest`；`draft_weights: official` 与 `model` 之外取值（仓库/目录）只有单测、没在真机跑；只认 `optiq/mtp.safetensors` 一种边文件布局，
  主分片里带 `mtp.*` 的转换还没支持（会明确拒绝）。
- 跟进（未做）：贪心下有草稿与无草稿的输出分叉（换头不变，疑似验证那一遍的浮点取整），没做区分实验。

## 2026-10-20 cache.max_size 跨模型淘汰（分支 `cache-spans-models`，未合）
- 设计 `docs/design/2026-10-20-cache-limit-spans-models.md`。bug：换模型后新模型只拿到 `max_size` 减旧模型占用的余量（owner 机器上 77.7 MB），
  要等重启。已做：按记录跨模型 LRU、状态行合并报告、单测（253 过）、独立 LMK_HOME 真机验证（见设计文档）。
- 欠：`make itest`；合并前和 `draft-for-any-model` 分支会在 README/configfiles 上有小冲突；Trimmed 日志偏碎（每次存盘一条）；owner 机器上要部署后看一次
  200G 的实际表现（旧模型的 cache 会被按记录淘汰，不是整个丢）。

## 2026-10-20 谎报 "image in"（分支 `truthful-modalities`，未合）
- 现象：纯文本权重（无视觉塔）的 Qwen3.8 微调版，`lmk status` 报 `text, image in`；带图片的请求进引擎后 `vision_tower is None`，
  引擎后台线程致命退出，之后所有请求（含 warmup）都失败，服务仍显示 up，要重启。根因：`input_modalities()` 只看引擎类名里有没有 "Vision"，
  而批处理路径对所有这类架构都用 `BatchedVisionModelKit`。
- 已做：改为同时要求 `kit.model.vision_tower is not None`；单测；真机（独立 LMK_HOME）：纯文本权重 → `text in`、图片请求 400 且服务继续；
  默认的 qwen3.8-27b-4bit → `text, image in`、图片请求 200。
- 欠：引擎一个坏请求就让后台线程死掉、服务仍报 up，是引擎 fork 的健壮性问题（lmk 侧至少该发现并报 `LmkEngineDead` 或退出让 launchd 重拉），没做；
  `make itest`。

## 2026-09-25 长上下文与 KV 精度（`research/2026-09-25-spec-long-context`）
- 本机已改 kv16（SLC-007：128k 22.1 对 15.4 tok/s）。在做：MLX 缓冲池上限（128k 时进程 52–54 GB、MLX 峰值 42–43 GB，约 10 GB 是缓冲池；
  `mx.set_cache_limit` lmk 与引擎都没调）；补量 kv8 的进程内存，定"按内存自动选 KV 精度"的档位线（kv16 同时在内存的 token 1.84M → 0.98M）。
- 想法（别当计划）：融合反量化的 SDPA 向量 kernel——kv8 慢在算子拆分（每 1k 上下文每步 +0.30 ms 对 kv16 的 +0.15）；先看上游 MLX 有没有在做，不自己写。
- 想法：采样与贪心的差距在接受率（53% 对 59%，SLC-014），要追需 p/q 拒绝采样，另开题。

## 2026-09-25 带 tools 的请求用上投机解码（分支 `spec-with-tools`，fork `lmk-spec-proc` 42a248c）
- 已做：投机轮逐位过 logits processor（设计 `docs/design/2026-09-25-spec-with-tools.md`）；顺带修两个互相掩盖的老 bug：交接处 bonus token 喂两次（SPD-028）、
  在轮里结束的请求热 cache 比 all_tokens 少一个（SPD-032/033，真机 807 对 806）。真机 8/8 个 agent 步起草、接受 65%（SPD-035）。
- 跟进（未做）：
  - **SPD-034** kv8 下同一 prompt 从热 cache 续跑与从磁盘恢复续跑，首位置 logprob 差到 2.75（修复前后都有），可能也是"关草稿冷/热 sha 不同"的根。
    有鉴别力的实验：关草稿造热 cache 再与磁盘恢复比，kv16 各跑一次。
  - MTP 行逐位 lm_head 投影串行（可整块算）；DFlash `RoundResult.accepted` 现为 kept，与统计口径不同（无人读）。
- 结构化输出（分支 `structured-output`，设计已全关、计划 0d0c971）排在它之后，复用这套逐位 walk：计划里"约束期间关投机"一条要改成"照常起草"。

## 2026-09-26 seed 可重放（分支 `sampling-seed`，fork `lmk-seed`）
- 已做：见设计文档；单测（引擎 test_seeded_sampling 33 个、lmk 241 过）+ lint。review 修正：seed 定为 uint64、顺序路径、贪心不抽、提前结束的请求离开引擎批（SEED-008..011）。
- 欠：itest（命令在 `research/2026-09-26-sampling-seed/notes.md`）→ 真机照用户的样子跑（kitten 一轮，看 `LmkChatDone` 的 seed 与 othersPeak）→
  owner push fork `lmk-seed` → 合。合并前 `ENGINE_COMMIT` 指向的 fork commit 必须已在 GitHub 上（install.sh 按 hash 下 tarball）。
- 重放把 SPD-034 变成可测的：同 seed 下冷算与恢复续跑分叉即是线索（owner 2026-09-26：prefix cache 只允许浮点舍入级的差别，更大就是 bug）。
- 顺手发现（未做）：kitten 如果要自己重放，它得存下 `lmk.seed`；kitten 侧没改。

## 2026-09-26 带 DFlash 时恢复后的 RoPE 位置错（fork `39c17a2` 已修，在 `context-check` 分支上）
- 恢复前缀后那段 prefill 的位置从 0 数起，首 token 分布偏 TV 0.3（`research/2026-09-26-sampling-seed/exp01-divergence-logits`）。
  可能是事故 000193 的原因（推测）：用修前引擎 + 000193 的请求 + dflash2 磁盘恢复复现一次即可证实。
- **合并时要定**：磁盘 cache 里修前写下的块是坏的，要不要 `CACHE_FORMAT_VERSION` +1（清 cache，用户要重新冷算一次）。

## 2026-09-26 上下文自检（分支 `context-check`，基于 `sampling-seed`；fork `context-check`）
- 起因：事故 000193（恢复 83712 token 后模型像丢了整段对话，重放正常）。设计 `docs/design/2026-09-26-context-check.md`。
- 已做：prefill 段尾 512 个位置的 teacher-forced surprise + 恢复来源，进 `LmkChatDone` / `LmkWarmupDone`；单测。
- 欠：itest（命令在 `research/2026-09-26-context-check/notes.md`）；开销实测（CTX-003）；正常区间 → 报警阈值（CTX-004，现为只记不报）。

## 2026-10-12 cache miss 可见性（分支 `miss-visibility`，fork 同名分支 a92995e）
- 起因：owner 的 FR（nova `infra/lmk-feature-requests/prefix-cache-miss-visibility.md`）；根因调查在
  `research/2026-10-09-prefix-cache-miss/`（结论：两次 miss 都是客户端 prompt 真变了，PCM-001..007）。
- 已做：`matchedTokens`（token 能匹配多深，忽略 checkpoint；fork 的 `matched_prefix_tokens` → ContextCheck →
  `LmkChatDone`/`LmkWarmupDone`）；驱逐计数进 `stats()`、status 的 cache 行（`full: evicted N since start`）与
  每条 Done 日志（`cacheUsedMib`/`cacheEvictedMib`）。单测 + fork 测试（失败集与基线一致）+ itest 全过；
  已 `make install` 真机验收（冷请求 matched=0、同前缀 matched=768、驱逐计数在动）。
- 欠：owner push fork 分支 `miss-visibility`（ENGINE_COMMIT=a92995e，没上 GitHub 之前 CI/install.sh 会挂）→ 合 main。
- 跟进（未裁）：dflash 多 token 一步会越过 256 边界、decode 期不落 checkpoint——答案段下轮可能整段重算；先立实验量损失（见 research notes PCM-004）。

## 下一个：structured output（`response_format` / `json_schema`）
owner 已同意方向（2026-09-25），SAD 还没开题。引擎侧已有 `json_schema` 参数；与思考段、工具调用的关系没想清楚（口子留在 `docs/design/2026-09-21-sampling.md`）。

## 2026-09-24 `lmk up` 卡 10 分钟的事故——修了什么、还欠什么
修了（都有单测，真机验证过：崩溃循环与干净退出各 1–2 s 内报出，正常启动显示 "x of 15.0 GB"）：installer 标记匹配但引擎文件缺也重装；`lmk serve` 引擎 import 失败 → `LmkRuntimeMissing`、exit 0；`lmk up` 读 launchd 的 pid/runs/last exit code 立刻报崩溃或退出，不再等 600 s 超时；进度按服务进程常驻字节对模型权重字节算，不再显示秒数；崩溃循环有专门的状态行；报错里的 last events/output 只取本次启动之后的行。

候选（owner 2026-09-25 已裁一条，其余仍开）：
1. `lmk logs` 缺省只看 jsonl，崩溃时 traceback 只在 `--raw` 里——要不要在最后一条事件之后自动把 stderr 的 traceback 一并打出来。
2. 日志不轮转：owner 机器上约 5 天后 `lmk.jsonl` 382 KB、`lmk.stderr.log` 717 KB，仍在长大。
3. 体积单位：`lmk pull` 说的 "GB"（十进制，HF 的数）与加载进度/status 的 "GB"（其实是 GiB，`human_bytes` 按 1024）不是一回事；`config.yaml.example` 里已区分 "GB download / GiB loaded"，别处没有。
4. 崩溃循环里 launchd 每 30 s 重拉一次直到有人管（`lmk status` 会说）；`lmk serve` 要不要在顶层再兜一层未知异常记 `LmkCrashed` 后 exit 1 保留重启，还是 exit 0 停下——没裁。

**否决（owner，2026-09-25）**：候选 5「进度 N 秒没变就报」——原则是把进度实时报给用户，让用户自己判断是不是错误，lmk 不该替用户猜原因。`lmk up` 已经在实时显示加载进度，够了。

## 122B 投机解码：试了，没接
`research/2026-09-24-splash/`：122B 的 MTP 头拆出来能加载，但接受 0/2555、校验输出与普通解码分叉，两个嫌疑没查清（草稿器权重映射 / MoE 校验前向）。没进 `models.py`，模型页不动。

## 等 owner 定的
- owner 机器上 `~/.lmstudio/models/` 里那份同款模型（15G）已无人使用，删不删。
- Splash（对手）的主张记成 SPL-001..006，未验证；要不要同机实测（brew 装、约一小时、跑时要停常驻）。

## 没验证过的（写进 README 的都验证过；这些没有）
- **重启机器后 launchd 自动拉起**——自第一版起就没验证过。下次重启后 `lmk status` 看一眼。
- 小内存 Mac：准入规则三（token 账）只有单测；加载前检查的"装不下"分支只有单测。我们只有一台 96GB 的机器。
- 准入规则四（内存压力危急）在真机上从未触发——要触发就得把机器压到危急，没做。
- cache 取回的代价只量到 27k token（约 0.37 秒；约 75ms + 10ms/1k）；更长的上下文、**重启机器后的真冷读**没量。
- 并行：27k 会话只量了 2 个同时；4 个没量。短 prompt 量了 1/2/4。
- 已实测家族：Qwen3.8（27B，4/5/6/8 位）、Qwen3.5-122B-A10B（4bit/48GB）、Gemma 4（12B/26B-a4b/31B/e4b；12B 是 tried-not-listed）。纯 attention（无 hybrid/线性注意力）模型上与 oMLX 的差距是否消失——预期消失，仍未专门量过。
- 等待中的客户端断开：断开检测目前只在流式生成阶段起作用（写失败即 `ClientGone`）；还在准入队列里排队的请求感知不到断开，会占着队位直到被放行后第一次写失败、或等满 `max_wait_seconds`。没加探测。
- PDF 输入不支持。

## 想法（没裁过，别当计划）
- ~~给上游 mlx-engine 提"持久化前缀 cache"~~ **已做（2026-10-12，bruce-claw）**：#354 评论与新 issue #379（per-request seed）都已发出（UPS-005/006）。等维护者回应；有回应后 seed rebase 成独立 PR（首次 PR 触发 CLA，签署要 owner 点头）。
- 给 oMLX 提 issue："混合架构模型在每次请求末尾补一个 256 边界的 snapshot"——它在这类模型上每步慢约 9 秒的原因（SVY-006）。
- `lmk status` 的 `starting` 阶段要不要细分出 `restore`（`restoreMs` 已在日志里，看板上还是笼统写 starting）。
- 本地 cache 不过期、命中代价约为重算的 0.5%（MG-009）——对 agent 侧"为保 cache 不敢动历史"的设计是个不同的前提（kitten 的 cache-aware compaction）。

## 2026-12-10 n-gram 表留 SSD / Flash-Next：还欠的
- **给上游 mlx-vlm 的两处小修没发**（要 owner 发）：`_QUANTIZATION_LAYOUTS` 缺分组 64（lmk 在进程里补，`ngramtable.allow_group_size_64`，上游修了就删）；
  manifest builder 只认 `shards.N` 拼法，不认 `shard_N`（lmk 自己写 manifest，NGT-005）。
- Flash-Next 的模板没有登记代码渲染器（走模板 + 清洗的老路；itest 里那条对照测试因此跳过）。照 `promptcode.py` 的规程加。
- 没量过 / 没查原因：34k 的读速是 4k 的一半（354 对 675 tok/s，NGT-007）；重启后读回 cache 固定约 2.5 秒（NGT-010）；
  加载后第一个请求读得慢（exp09）；`reasoning_effort: low` 下的 itest（只跑了 xhigh 与关）；xhigh / medium 的评测；8-bit KV（能换更长的上下文）；
  模型自带 MTP 头的投机解码；接近 72k 上限的对话；96 GB 以外的任何机器（128 GB 的 262k 是算的，192 GB 起整模型进内存没加载过）。
- Qwen4 在 32 GB 的 Mac 上自动把表留 SSD、README 从 32 GB 起列它（owner 裁，2026-12-10，设计 §6）。**32 GB 真机没跑过**：唯一一次模拟没结果（NGT-004），模型页用粗体写明了。有真机就跑一遍，把页上的 77k 和速度换成实测。
- `lmk bench` 在服务端从内存接续（`restoreSource: hot`）时仍印 "now it comes back from disk" 和一个 cached prefill 速度（Flash-Next 上印出 4033k tok/s）。
  benchmarks.md 里 Flash-Next 那行的 cached 数是 exp09 另量的。
- `lmk up` 列表顺序：Flash-Next 已退出列表（owner 2026-12-12，分支 `per-model-config`），按名字仍能加载。
- TensorFold 3-bit 那份（91 GB，不能用）和 Jundot 这份（108 GB）都还在本机 HF cache 里；前者可删，owner 定。
- 模型来源按"整份下载装不装得下"在下载前判断：`model.repo` 给的 Qwen4 家族模型，下载前不知道表多大，装不下整份就拒绝下载（实测表里的模型按 `ngram_table_gb` 放行）。

