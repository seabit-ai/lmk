from lmk import bench


def fake_stream(script):
    """A StreamFn that replays (ms, chunk) lists per call, and records the bodies it was given."""
    calls = []

    def run(body):
        calls.append(body)
        return script[len(calls) - 1]
    run.calls = calls
    return run


def chunks(first_ms, total_ms, prompt, cached, completion, restore_ms=None, accepted=None, drafted=None, text="x", source=None):
    lmk = {"restore_ms": restore_ms, "restore_source": source}
    if drafted is not None:
        lmk.update(draft_accepted=accepted, draft_drafted=drafted)
    return [(first_ms, {"choices": [{"delta": {"content": text}}]}),
            (total_ms, {"choices": [], "usage": {"prompt_tokens": prompt, "completion_tokens": completion,
                                                 "prompt_tokens_details": {"cached_tokens": cached}},
                        "lmk": lmk})]


CODE_CHUNKS = lambda: chunks(400, 7_400, 40, 0, 400, accepted=170, drafted=200)   # code: 400 tokens in 7.0 s, 85% accepted
CANARY_OK = lambda: chunks(300, 2_000, 30, 0, 60, text="1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20")
CANARY_BAD = lambda: chunks(300, 2_000, 30, 0, 60, text="E anon anonadonaadona anon anonadona odata")


def test_the_three_probes_and_what_is_computed_from_them():
    stream = fake_stream([chunks(300, 500, 20, 0, 8),                # warm-up
                          CANARY_OK(),
                          chunks(12_775, 14_143, 4060, 0, 32),      # cold: 4060 uncached in 12.8 s
                          chunks(450, 1_800, 4060, 4060, 32, restore_ms=72, source="disk"),  # hit: all cached, back from disk in 72 ms
                          chunks(422, 17_869, 66, 0, 400),          # decode, prose: 400 tokens in 17.4 s after ttft
                          CODE_CHUNKS()])
    r = bench.run_bench(stream, "m", seed=7)
    assert round(r.cold_prefill_tok_s) == 318 and r.hit_first_token_s == 0.45 and round(r.decode_tok_s, 1) == 22.9
    assert round(r.decode_code_tok_s, 1) == 57.1 and r.decode_code.acceptance == 0.85 and r.decode.acceptance is None
    assert round(r.hit_tok_s) == 56389                                           # 4,060 cached tokens in 72 ms
    assert r.canary_ok is True
    bodies = stream.calls
    assert all(b["temperature"] == 0 and b["stream"] is True and b["model"] == "m" for b in bodies)
    assert bodies[1]["messages"][0]["content"] == bench.CANARY_PROMPT and bodies[1]["max_tokens"] == bench.CANARY_TOKENS
    assert bodies[2]["messages"] == bodies[3]["messages"]                        # the hit is the same request
    assert bodies[2]["messages"][0]["content"].startswith(f"Benchmark run {bench.nonce_for(7)}.\n") and r.seed == 7
    assert bodies[4]["max_tokens"] == bodies[5]["max_tokens"] == bench.DECODE_TOKENS and r.warmup.first_token_ms == 300
    assert bodies[5]["messages"][0]["content"] == bench.DECODE_CODE_PROMPT


def test_the_nonce_is_ten_digits_from_the_seed_so_the_token_count_does_not_move():
    n = bench.nonce_for(1)
    assert len(n) == 10 and n.isdigit()
    assert bench.nonce_for(1) == n and bench.nonce_for(2) != n
    # the first version made every digit from a fresh Random(seed): ten possible prompts in all,
    # and a "cold" run hit the cache after a few tries
    assert len({bench.nonce_for(s) for s in range(200)}) == 200


def test_a_reused_seed_that_hits_the_cache_is_reported_as_such_not_as_a_cold_number():
    stream = fake_stream([chunks(300, 500, 20, 0, 8), CANARY_OK(), chunks(1_000, 1_800, 4060, 3840, 32, 70),
                          chunks(1_000, 1_800, 4060, 3840, 32, 70), chunks(422, 17_869, 66, 0, 400), CODE_CHUNKS()])
    r = bench.run_bench(stream, "m", seed=7)
    assert not r.cold_was_cold
    assert "seed 7 reused" in bench.human_block(r) and "tokens/s\n" not in bench.human_block(r).split("\n")[0]
    row = bench.markdown_row(r, {"chip": "c", "memory_gb": 1}, {"model": {"id": "m", "context_length": 1}}, "d")
    assert "| — (seed reused: 3,840 cached) |" in row


def test_markdown_row_carries_the_conditions_next_to_the_numbers():
    r = bench.BenchResult(seed=1, warmup=bench.Probe(20, 0, 8, 300, 500), cold=bench.Probe(4060, 0, 32, 12_775, 14_143), hit=bench.Probe(4060, 4060, 32, 450, 1800, restore_ms=72, restore_source="disk"),
                          decode=bench.Probe(66, 0, 400, 422, 17_869))
    row = bench.markdown_row(r, {"chip": "Apple M3 Ultra", "memory_gb": 96},
                             {"model": {"id": "qwen3.8-27b-4bit", "context_length": 262144}, "build": "v0.1.0",
                              "engine": "08f0c07abcdef"}, "2026-09-22")
    assert row == ("| Apple M3 Ultra | 96 GB | qwen3.8-27b-4bit | 262,144 | 318 tok/s (4,060 tokens) | "
                   "56k tok/s (4,060 cached; first token 0.45 s) | 22.9 tok/s | v0.1.0 | 08f0c07 | 2026-09-22 |")
    assert row.count("|") == bench.ROW_HEADER.splitlines()[0].count("|")


def test_the_row_and_the_banner_say_which_switches_were_on_and_how_much_the_draft_was_accepted():
    """Owner, 2026-09-24, reading a row: "I have no idea what's the current config, whether draft
    enable, whether we are running in 8-bit kv". The model cell names the non-default switches and
    the decode cell has prose and code, with the acceptance rate where a draft was in use."""
    r = bench.BenchResult(seed=1, warmup=bench.Probe(20, 0, 8, 300, 500), cold=bench.Probe(4060, 0, 32, 12_775, 14_143),
                          hit=bench.Probe(4060, 4060, 32, 450, 1800, restore_ms=72),
                          decode=bench.Probe(66, 0, 400, 400, 9_400, draft_accepted=100, draft_drafted=200),
                          decode_code=bench.Probe(40, 0, 400, 400, 7_400, draft_accepted=170, draft_drafted=200))
    on = {"id": "qwen3.8-27b-4bit", "context_length": 262144, "thinking": False, "kv_cache_bits": 8, "speculative_decoding": True}
    row = bench.markdown_row(r, {"chip": "c", "memory_gb": 96}, {"model": on, "build": "b", "engine": "e"}, "d")
    assert "| qwen3.8-27b-4bit (KV cache 8-bit, speculative decoding) | 262,144 |" in row
    assert "| 44.4 tok/s prose · 57.1 code (85% of drafted tokens accepted) |" in row
    assert row.count("|") == bench.ROW_HEADER.splitlines()[0].count("|")
    assert bench.settings_note({"id": "m", "kv_cache_bits": 16, "speculative_decoding": False}) == ""
    block = bench.human_block(r)
    assert "  decode, prose       44.4 tokens/s (50% of drafted tokens accepted)" in block
    assert "  decode, code        57.1 tokens/s (85% of drafted tokens accepted)" in block


def test_human_block_is_three_numbers_and_flags_a_slow_warm_up_only_when_it_happened():
    fast = bench.BenchResult(seed=1, warmup=bench.Probe(20, 0, 8, 300, 500), cold=bench.Probe(4060, 0, 32, 12_775, 14_143),
                             hit=bench.Probe(4060, 3840, 32, 1_010, 1_800, restore_ms=72, restore_source="disk"), decode=bench.Probe(66, 0, 400, 422, 17_869))
    # the first line is in seconds — what a step costs on this Mac; the rates after it are for comparing Macs
    assert bench.human_block(fast) == ("  next step        1.01 s to continue a 4,060-token conversation "
                                       "(reading it the first time took 12.8 s; now it comes back from disk)\n"
                                       "  prefill              318 tokens/s\n"
                                       "  cached prefill       53k tokens/s   (3,840 of 4,060 from disk; "
                                       "first token 1.01 s incl. the last partial block)\n"
                                       "  decode, prose       22.9 tokens/s\n"
                                       "  answers start    prose ''")
    slow = bench.BenchResult(seed=1, warmup=bench.Probe(20, 0, 8, 37_000, 37_500), cold=fast.cold, hit=fast.hit, decode=fast.decode)
    assert bench.human_block(slow).endswith("(the warm-up request took 37 s: the weights had to be paged back in; not counted)")


def test_a_hit_still_in_memory_has_no_disk_rate_and_says_where_it_came_from():
    """Backlog 2026-12-10: the hit right after the cold probe comes back from memory (the server's `hot` restore,
    ~3 ms), and bench printed "now it comes back from disk" with a rate of millions of tokens/s."""
    hot = bench.BenchResult(seed=1, warmup=bench.Probe(20, 0, 8, 300, 500), cold=bench.Probe(4045, 0, 32, 2_967, 3_100),
                            hit=bench.Probe(4045, 4044, 32, 106, 300, restore_ms=3, restore_source="hot"),
                            decode=bench.Probe(66, 0, 400, 422, 17_869))
    assert hot.hit_tok_s is None
    block = bench.human_block(hot)
    assert "now it comes back from memory)" in block and "comes back from disk" not in block and "tokens/s   (" not in block
    assert ("  cached prefill         —           (4,044 of 4,045 still in memory from the last request: "
            "nothing read from disk, no rate to report)") in block
    row = bench.markdown_row(hot, {"chip": "c", "memory_gb": 96}, {"model": {"id": "m", "context_length": 1}}, "d")
    assert "| — from memory (4,044 cached; first token 0.11 s) |" in row
    older = bench.BenchResult(seed=1, warmup=hot.warmup, cold=hot.cold, decode=hot.decode,
                              hit=bench.Probe(4045, 4044, 32, 106, 300, restore_ms=3))     # a server that does not say where
    assert older.hit_tok_s is None and "now it comes back from the cache)" in bench.human_block(older)
    assert "(this lmk does not say where the cache came from)" in bench.human_block(older)
    assert "| ? (4,044 cached;" in bench.markdown_row(older, {"chip": "c", "memory_gb": 96}, {"model": {"id": "m", "context_length": 1}}, "d")


def test_a_shared_turn_header_of_a_few_cached_tokens_is_still_a_cold_run():
    stream = fake_stream([chunks(300, 500, 20, 0, 8), CANARY_OK(), chunks(2_180, 2_600, 4037, 10, 32, 4),
                          chunks(260, 900, 4037, 3840, 32, 60), chunks(200, 3_700, 30, 0, 400), CODE_CHUNKS()])
    r = bench.run_bench(stream, "m", seed=3)
    assert r.cold_was_cold and round(r.cold_prefill_tok_s) == 1847     # 4,027 uncached in 2.18 s


def test_the_canary_catches_an_engine_that_produces_wrong_text_and_says_so_everywhere():
    """Splash 1.0.2 on an M3 Ultra benched a tidy 22.9 tok/s of "odataodataadona" (research/2026-09-24-splash, SPL-008):
    speed numbers from wrong text are worthless, so the canary verdict leads the block and marks the row."""
    stream = fake_stream([chunks(300, 500, 20, 0, 8), CANARY_BAD(), chunks(12_775, 14_143, 4060, 0, 32),
                          chunks(450, 1_800, 4060, 4060, 32, restore_ms=72), chunks(422, 17_869, 66, 0, 400, text="E anon odata"),
                          chunks(400, 7_400, 40, 0, 400, text="```odataodata")])
    r = bench.run_bench(stream, "m", seed=7)
    assert r.canary_ok is False
    block = bench.human_block(r)
    assert block.splitlines()[0].startswith("  answer           DIFFERS from the reference — this Mac may be producing wrong text: 'E anon anonadona")
    assert "  answers start    prose 'E anon odata' · code '```odataodata'" in block
    row = bench.markdown_row(r, {"chip": "c", "memory_gb": 96}, {"model": {"id": "m", "context_length": 1}, "build": "b", "engine": "e"}, "d")
    assert "| m — **wrong output** (the canary answer did not match) | 1 |" in row
    ok = bench.run_bench(fake_stream([chunks(300, 500, 20, 0, 8), CANARY_OK(), chunks(12_775, 14_143, 4060, 0, 32),
                                      chunks(450, 1_800, 4060, 4060, 32, restore_ms=72), chunks(422, 17_869, 66, 0, 400), CODE_CHUNKS()]), "m", seed=7)
    assert bench.human_block(ok).splitlines()[0] == "  answer           matches the reference   (1, 2, 3, 4, 5… 20)"
    assert "wrong output" not in bench.markdown_row(ok, {"chip": "c", "memory_gb": 96}, {"model": {"id": "m", "context_length": 1}}, "d")
    # spacing and a preamble do not fail it; a missing number does
    assert bench.canary_matches("Sure! 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20.") is True
    assert bench.canary_matches("1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20") is False


def test_a_canary_that_spent_its_whole_budget_thinking_is_not_called_wrong_output():
    """The 122B at its default effort thought past the canary's budget and bench marked its row **wrong output**
    (Q4 exp18, 2026-12-07). No answer is nothing to judge: say so, and leave the row unmarked."""
    r = bench.BenchResult(seed=1, warmup=bench.Probe(20, 0, 8, 300, 500), cold=bench.Probe(4060, 0, 32, 12_775, 14_143),
                          hit=bench.Probe(4060, 4060, 32, 450, 1800, restore_ms=72), decode=bench.Probe(66, 0, 400, 422, 17_869),
                          canary=bench.Probe(29, 0, bench.CANARY_TOKENS, 400, 9_000, text=""))
    assert r.canary_ok is None and r.canary_unanswered
    assert bench.human_block(r).splitlines()[0] == "  answer           not checked — the model was still thinking after 2,048 tokens"
    assert "wrong output" not in bench.markdown_row(r, {"chip": "c", "memory_gb": 96}, {"model": {"id": "m", "context_length": 1}}, "d")
    short = bench.BenchResult(seed=1, warmup=r.warmup, cold=r.cold, hit=r.hit, decode=r.decode, canary=bench.Probe(29, 0, 40, 400, 900, text=""))
    assert short.canary_ok is False        # an empty answer with budget to spare is still wrong
