#!/bin/bash
# exp04, after `make install` of the branch: the same conversation once more.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
echo "after: $(~/.local/bin/lmk status | grep -o 'build.*') lmk $(git -C "$L" rev-parse --short HEAD) $(date)" | tee -a raw/run.log
grep -h '"LmkPromptRenderer"' ~/.lmk/logs/lmk.jsonl | tail -1 | tee -a raw/run.log
"$L/.venv/bin/python" -I probe.py after-1 | tee -a raw/result.txt
"$L/.venv/bin/python" -I probe.py after-2 | tee -a raw/result.txt
sed -i '' "s#$HOME#\$HOME#g" raw/run.log raw/result.txt
