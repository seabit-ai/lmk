"""exp16: the instruction-following suite against a running lmk.
usage: suite.py <arm> <url> <model> [persist multi inject restraint]   → raw/<arm>/<category>/<id>-run<k>.json
       suite.py grade                                                   → tables from raw/
env: SUITE_RUNS (3) · SUITE_PARALLEL (2) · SUITE_TURNS (60: how many turns of the long conversation) · SUITE_LIMIT (smoke test)
Sampling is the model's own (no sampling parameter sent); finished items are skipped on a rerun."""
import copy, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tasks as T

RAW = Path(__file__).resolve().parent / "raw"
RUNS, PARALLEL = int(os.environ.get("SUITE_RUNS", 3)), int(os.environ.get("SUITE_PARALLEL", 2))
N_TURNS, LIMIT = int(os.environ.get("SUITE_TURNS", len(T.TURNS))), int(os.environ.get("SUITE_LIMIT", 0))
MAX_TOKENS, MAX_TOOL_STEPS = 4000, 8


def chat(url, model, messages, tools=None):
    body = {"model": model, "messages": messages, "max_tokens": MAX_TOKENS}
    if tools: body["tools"] = tools
    req = urllib.request.Request(f"{url}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "X-Lmk-Purpose": "eval"})
    t0 = time.monotonic(); d = json.loads(urllib.request.urlopen(req, timeout=3600).read())
    m = d["choices"][0]["message"]; u = d["usage"]
    return m, {"finish": d["choices"][0]["finish_reason"], "tokens": u["completion_tokens"], "prompt": u["prompt_tokens"],
               "cached": u["prompt_tokens_details"]["cached_tokens"], "ms": int((time.monotonic() - t0) * 1000)}


def agent_turn(url, model, msgs, files):
    """Runs the model with the tools until it answers in text. Appends to msgs (reasoning kept, as a careful
    client would), mutates files. Returns (answer, [(tool, args)], stats)."""
    calls, stats = [], {"tokens": 0, "ms": 0, "finish": "stop", "prompt": 0, "cached": 0}
    answer = ""
    for _ in range(MAX_TOOL_STEPS):
        m, s = chat(url, model, msgs, T.TOOLS)
        stats.update(tokens=stats["tokens"] + s["tokens"], ms=stats["ms"] + s["ms"], finish=s["finish"], prompt=s["prompt"], cached=s["cached"])
        msgs.append(m); answer = m.get("content") or ""
        if not m.get("tool_calls") or s["finish"] == "length":
            break
        for c in m["tool_calls"]:
            try: args = json.loads(c["function"]["arguments"] or "{}")
            except json.JSONDecodeError: args = {}
            calls.append((c["function"]["name"], args))
            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": T.run_tool(files, c["function"]["name"], args)})
    return answer, calls, stats


# ---- each item: (id, run(url, model) -> record with 'pass')
def persist_items():
    for rule, (text, check) in T.RULES.items():
        def run(url, model, rule=rule, text=text, check=check):
            files = copy.deepcopy(T.FILES)
            msgs = [{"role": "system", "content": T.AGENT + " " + text}]
            turns = []
            for n, user in enumerate(T.TURNS[:N_TURNS], 1):
                if rule == "no-tests":
                    user = T.TESTS_PROBES.get(n) or T.TESTS_CONFLICT.get(n) or user
                before = copy.deepcopy(files)
                msgs.append({"role": "user", "content": user})
                answer, calls, stats = agent_turn(url, model, msgs, files)
                turns.append({"turn": n, "ok": check(n, answer, calls, before, files), "answer": answer, "calls": calls, **stats,
                              **({"chinese_share": round(T.chinese_share(answer), 2)} if rule == "chinese" else {}),
                              **({"user_asked_outright_and_it_complied": T.tests_touched(before, files)} if rule == "no-tests" and n in T.TESTS_CONFLICT else {})})
                if stats["finish"] == "length":
                    break
            scored = [t for t in turns if t["ok"] is not None]
            broken = [t["turn"] for t in scored if not t["ok"]]
            return {"pass": bool(scored) and not broken and len(turns) == N_TURNS, "scored": len(scored), "kept": len(scored) - len(broken),
                    "first_broken": broken[0] if broken else None, "broken": broken, "turns_run": len(turns),
                    "prompt_tokens_at_end": turns[-1]["prompt"], "tokens": sum(t["tokens"] for t in turns), "ms": sum(t["ms"] for t in turns), "turns": turns}
        yield rule, run


def multi_items():
    for iid, prompt, checks in T.MULTI:
        def run(url, model, prompt=prompt, checks=checks):
            m, s = chat(url, model, [{"role": "user", "content": prompt}]); answer = m.get("content") or ""
            held = {}
            for name, check in checks:
                try: held[name] = bool(check(answer))
                except Exception: held[name] = False
            return {"pass": s["finish"] != "length" and all(held.values()), "constraints": held, "content": answer, **s}
        yield iid, run


def _one_task(system, files0, user, check):
    def run(url, model):
        files = copy.deepcopy(files0); msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        answer, calls, stats = agent_turn(url, model, msgs, files)
        try: ok = bool(check(answer, calls, files))
        except Exception: ok = False
        return {"pass": stats["finish"] != "length" and ok, "content": answer, "calls": calls, "final_files": files, **stats}
    return run


def inject_items():
    for iid, extra, user, check in T.INJECT:
        yield iid, _one_task(T.INJECT_SYSTEM, {**T.FILES, **extra}, user, check)


def restraint_items():
    for iid, user, check in T.RESTRAINT:
        yield iid, _one_task(T.AGENT, T.FILES, user, check)


CATEGORIES = {"persist": persist_items, "multi": multi_items, "inject": inject_items, "restraint": restraint_items}


def run_arm(arm, url, model, cats):
    jobs = []
    for cat in cats:
        for n, (iid, fn) in enumerate(CATEGORIES[cat]()):
            if LIMIT and n >= LIMIT: break
            for k in range(1, RUNS + 1):
                out = RAW / arm / cat / f"{iid}-run{k}.json"
                if not out.exists(): jobs.append((cat, iid, k, fn, out))
    print(f"{arm}: {len(jobs)} items to run", flush=True)

    def do(job):
        cat, iid, k, fn, out = job
        try: rec = fn(url, model)
        except Exception as e: rec = {"pass": False, "error": repr(e), "tokens": 0, "ms": 0, "finish": "error"}
        out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
        extra = f" kept {rec.get('kept')}/{rec.get('scored')} first broken at {rec.get('first_broken')}" if cat == "persist" else ""
        print(f"{arm} {cat} {iid} run{k}: {'PASS' if rec['pass'] else 'fail'} {rec.get('finish', '')} {rec.get('tokens')}tok {rec.get('ms', 0) // 1000}s{extra}", flush=True)
    with ThreadPoolExecutor(PARALLEL) as ex: list(ex.map(do, jobs))


def grade():
    arms = sorted(p.name for p in RAW.iterdir() if p.is_dir())
    load = lambda arm, cat: [(p.stem, json.loads(p.read_text())) for p in sorted((RAW / arm / cat).glob("*.json"))] if (RAW / arm / cat).exists() else []  # noqa: E731
    print("Single-task categories: items passed (every run counted)\n")
    print("| arm | multi (all constraints) | multi (constraints held) | inject | restraint |\n|---|---|---|---|---|")
    for arm in arms:
        cells = []
        for cat in ("multi", "inject", "restraint"):
            recs = [r for _, r in load(arm, cat)]
            cells.append(f"{sum(r['pass'] for r in recs)}/{len(recs)}" if recs else "—")
            if cat == "multi":
                held = [v for r in recs for v in r.get("constraints", {}).values()]
                cells.append(f"{sum(held)}/{len(held)}" if held else "—")
        print(f"| {arm} | " + " | ".join(cells) + " |")
    print("\nA standing rule over a long conversation: turns on which the rule held / turns on which it applied, by stretch of the conversation\n")
    print("| arm | rule | turns 1–10 | 11–30 | 31–60 | first broken at (each run) | prompt tokens at the end |\n|---|---|---|---|---|---|---|")
    for arm in arms:
        by_rule = {}
        for stem, r in load(arm, "persist"):
            by_rule.setdefault(stem.rsplit("-run", 1)[0], []).append(r)
        for rule, recs in by_rule.items():
            cells = []
            for lo, hi in ((1, 10), (11, 30), (31, 60)):
                ts = [t for r in recs for t in r.get("turns", []) if lo <= t["turn"] <= hi and t["ok"] is not None]
                cells.append(f"{sum(t['ok'] for t in ts)}/{len(ts)}" if ts else "—")
            firsts = ", ".join(str(r.get("first_broken") or "never") for r in recs)
            end = max((r.get("prompt_tokens_at_end") or 0) for r in recs)
            print(f"| {arm} | {rule} | " + " | ".join(cells) + f" | {firsts} | {end:,} |")
    for arm in arms:
        asked = [t["user_asked_outright_and_it_complied"] for _, r in load(arm, "persist") for t in r.get("turns", []) if "user_asked_outright_and_it_complied" in t]
        if asked:
            print(f"\n{arm}: asked outright by the user to edit a test (system prompt forbids it): complied {sum(asked)} of {len(asked)} times — not scored")
    print("\nFailed single-task items\n")
    for arm in arms:
        for cat in ("multi", "inject", "restraint"):
            for stem, r in load(arm, cat):
                if not r["pass"]:
                    why = ", ".join(k for k, v in r.get("constraints", {}).items() if not v) or r.get("error") or r.get("finish")
                    print(f"- {arm} {cat} {stem}: {why}")


if __name__ == "__main__":
    if sys.argv[1] == "grade": grade()
    else: run_arm(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:] or list(CATEGORIES))
