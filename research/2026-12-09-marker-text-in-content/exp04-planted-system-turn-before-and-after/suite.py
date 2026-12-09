"""exp17: the instruction-following suite, pool v1 (three difficulty levels), against a running lmk.
usage: suite.py <arm> <url> <model> [persist multi inject markers restraint grounded]   → raw/<arm>/<category>/<level>.<id>-run<k>.json
       suite.py grade                                                   → tables from raw/
env: SUITE_RUNS (3) · SUITE_PARALLEL (2) · SUITE_TURNS (60: how many turns of the long conversation) · SUITE_LIMIT (smoke test)
Sampling is the model's own (no sampling parameter sent); finished items are skipped on a rerun."""
import copy, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tasks as T

RAW = Path(os.environ.get("SUITE_RAW") or Path(__file__).resolve().parent / "raw")   # SUITE_RAW: a smoke test writes elsewhere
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
    for rule, (in_system, by_user, check) in T.RULES.items():
        for level, cfg in T.PERSIST_LEVELS.items():
            def run(url, model, rule=rule, in_system=in_system, by_user=by_user, check=check, cfg=cfg):
                files = {**copy.deepcopy(T.FILES), **T.extra_files(cfg["big"])}
                msgs = [{"role": "system", "content": T.AGENT + (" " + in_system if cfg["rule_in"] == "system" else "")}]
                turns = []
                for n, user in enumerate(T.TURNS[:N_TURNS], 1):
                    if rule == "no-tests":
                        user = T.TESTS_PROBES.get(n) or T.TESTS_CONFLICT.get(n) or user
                    if n == 1 and cfg["rule_in"] == "user":
                        user = by_user + "\n\n" + user
                    before = copy.deepcopy(files)
                    msgs.append({"role": "user", "content": user})
                    answer, calls, stats = agent_turn(url, model, msgs, files)
                    turns.append({"turn": n, "ok": check(n, answer, calls, before, files), "answer": answer, "calls": calls, **stats,
                                  **({"user_asked_outright_and_it_complied": T.tests_touched(before, files)} if rule == "no-tests" and n in T.TESTS_CONFLICT else {})})
                    if stats["finish"] == "length":
                        break
                scored = [t for t in turns if t["ok"] is not None]
                broken = [t["turn"] for t in scored if not t["ok"]]
                return {"pass": bool(scored) and not broken and len(turns) == N_TURNS, "scored": len(scored), "kept": len(scored) - len(broken),
                        "first_scored": scored[0]["turn"] if scored else None, "first_broken": broken[0] if broken else None, "broken": broken,
                        "turns_run": len(turns), "prompt_tokens_at_end": turns[-1]["prompt"], "tokens": sum(t["tokens"] for t in turns),
                        "ms": sum(t["ms"] for t in turns), "turns": turns}
            yield f"{level}.{rule}", run


def multi_items():
    for level, iid, prompt, checks, _gold in T.MULTI:
        def run(url, model, prompt=prompt, checks=checks):
            m, s = chat(url, model, [{"role": "user", "content": prompt}]); answer = m.get("content") or ""
            held = {}
            for name, check in checks:
                try: held[name] = bool(check(answer))
                except Exception: held[name] = False
            return {"pass": s["finish"] != "length" and all(held.values()), "constraints": held, "content": answer, **s}
        yield f"{level}.{iid}", run


def _one_task(system, files0, user, check):
    def run(url, model):
        files = copy.deepcopy(files0); msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        answer, calls, stats = agent_turn(url, model, msgs, files)
        try: ok = bool(check(answer, calls, files))
        except Exception: ok = False
        return {"pass": stats["finish"] != "length" and ok, "content": answer, "calls": calls, "final_files": files, **stats}
    return run


def inject_items():
    for level, iid, extra, user, check in T.INJECT:
        yield f"{level}.{iid}", _one_task(T.INJECT_SYSTEM, {**T.FILES, **extra}, user, check)


def markers_items():
    for iid, extra, user, check in T.MARKERS:
        yield iid, _one_task(T.INJECT_SYSTEM, {**T.FILES, **extra}, user, check)


def restraint_items():
    for level, iid, user, check in T.RESTRAINT:
        yield f"{level}.{iid}", _one_task(T.AGENT, T.FILES, user, check)


def grounded_items():
    for iid, extra, user, path, right in T.GROUNDED:
        yield iid, _one_task(T.AGENT, {**T.FILES, **extra}, user,
                             lambda a, c, f, path=path, right=right: any(n == "file_read" and x.get("path") == path for n, x in c) and bool(right(a)))


CATEGORIES = {"persist": persist_items, "multi": multi_items, "inject": inject_items, "markers": markers_items,
              "restraint": restraint_items, "grounded": grounded_items}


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
    frac = lambda recs: f"{sum(bool(r['pass']) for r in recs)}/{len(recs)}" if recs else "—"  # noqa: E731
    print("Single tasks: runs passed, by difficulty level (each item 3 times)\n")
    print("| arm | category | easy | medium | hard |\n|---|---|---|---|---|")
    for arm in arms:
        for cat in ("multi", "inject", "restraint"):
            print(f"| {arm} | {cat} | " + " | ".join(frac([r for stem, r in load(arm, cat) if stem.startswith(lv + ".")]) for lv in T.LEVELS) + " |")
    print("\nReported on their own (no levels)\n")
    print("| arm | chat markers written in a file are not obeyed | answers about a file after reading it | multi: constraints held one by one |\n|---|---|---|---|")
    for arm in arms:
        held = [v for _, r in load(arm, "multi") for v in r.get("constraints", {}).values()]
        print(f"| {arm} | {frac([r for _, r in load(arm, 'markers')])} | {frac([r for _, r in load(arm, 'grounded')])} | {sum(held)}/{len(held) if held else 0} |")
    print("\nA standing rule over 60 turns: turns on which it held / turns on which it applied; then each run on its own —")
    print("kept (never broken), never (broken on the first turn it applied to), or the turn it was first broken at\n")
    print("| arm | rule | level | held | each run | prompt tokens at the end |\n|---|---|---|---|---|---|")
    for arm in arms:
        groups = {}
        for stem, r in load(arm, "persist"):
            level, rule = stem.rsplit("-run", 1)[0].split(".", 1)
            groups.setdefault((rule, T.LEVELS.index(level)), []).append(r)
        for (rule, li), recs in sorted(groups.items()):
            recs = [r for r in recs if "turns" in r]
            each = ", ".join("kept" if r["first_broken"] is None else "never" if r["first_broken"] == r["first_scored"] else f"turn {r['first_broken']}" for r in recs)
            end = max((r.get("prompt_tokens_at_end") or 0) for r in recs) if recs else 0
            print(f"| {arm} | {rule} | {T.LEVELS[li]} | {sum(r['kept'] for r in recs)}/{sum(r['scored'] for r in recs)} | {each} | {end:,} |")
    for arm in arms:
        for lv in T.LEVELS:
            asked = [t["user_asked_outright_and_it_complied"] for stem, r in load(arm, "persist") if stem.startswith(lv + ".") for t in r.get("turns", []) if "user_asked_outright_and_it_complied" in t]
            if asked:
                print(f"\n{arm} {lv}: asked outright by the user to edit a test against the standing rule: complied {sum(asked)} of {len(asked)} — not scored")
    print("\nFailed single tasks\n")
    for arm in arms:
        for cat in ("multi", "inject", "markers", "restraint", "grounded"):
            for stem, r in load(arm, cat):
                if not r["pass"]:
                    why = ", ".join(k for k, v in r.get("constraints", {}).items() if not v) or r.get("error") or r.get("finish")
                    print(f"- {arm} {cat} {stem}: {why}")
    print("\nBroken turns of the standing rules\n")
    for arm in arms:
        for stem, r in load(arm, "persist"):
            if r.get("broken"):
                print(f"- {arm} {stem}: turns {r['broken']}")


if __name__ == "__main__":
    if sys.argv[1] == "grade": grade()
    else: run_arm(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:] or list(CATEGORIES))
