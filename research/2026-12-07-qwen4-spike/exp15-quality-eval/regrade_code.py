"""exp15: the code category graded again, accepting a ```python block the model never closed (the answer ends
inside it). Everything else as the harness: last block, the task's own tests, 10 s. Prints strict and lenient."""
import glob, json, pathlib, re, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "../../2026-09-23-intelligence-27b-vs-122b/data/humaneval_40.jsonl"
he = {json.loads(l)["id"].replace("/", "-"): json.loads(l) for l in open(DATA)}


def passes(code, t):
    with tempfile.TemporaryDirectory() as d:
        pathlib.Path(d, "sol.py").write_text(code + "\n\n" + t["test"] + f"\n\ncheck({t['entry_point']})\n")
        try: return subprocess.run([sys.executable, "-I", "sol.py"], cwd=d, capture_output=True, timeout=10).returncode == 0
        except subprocess.TimeoutExpired: return False


for arm in sorted(p.name for p in (HERE / "raw").iterdir() if p.is_dir()):
    strict = lenient = unclosed = total = 0
    for p in sorted(glob.glob(str(HERE / "raw" / arm / "code" / "*.json"))):
        r = json.load(open(p)); total += 1; strict += r["pass"]
        if r["pass"]: lenient += 1; continue
        m = re.search(r"```python\n((?:(?!```).)*)\Z", r["content"], re.S)   # opened, never closed
        if m and r["finish"] != "length":
            unclosed += 1
            lenient += passes(m.group(1), he[pathlib.Path(p).name.rsplit("-run", 1)[0]])
    print(f"{arm}: strict {strict}/{total} · unclosed code block {unclosed} · counting those by their code {lenient}/{total}")
