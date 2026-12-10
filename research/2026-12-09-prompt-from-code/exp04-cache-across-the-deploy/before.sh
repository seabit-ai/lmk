#!/bin/bash
# exp04, on the released build: freeze the text, send the conversation twice.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
cat "$L"/docs/design/*.md > raw/text.txt
echo "before: $(~/.local/bin/lmk status | grep -o 'build.*') $(date)" | tee raw/run.log
"$L/.venv/bin/python" -I probe.py before-1 | tee raw/result.txt
"$L/.venv/bin/python" -I probe.py before-2 | tee -a raw/result.txt
