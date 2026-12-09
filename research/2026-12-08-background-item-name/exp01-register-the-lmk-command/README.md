# exp01 — register the `lmk` command instead of python: what does the list show?

## 目的
Does macOS list the service as "lmk" when the LaunchAgent runs `~/.lmk/bin/lmk serve` (lmk's own command: a
`/bin/sh` script that sets two variables and `exec`s the same python) instead of the python binary?

## 方法
Branch `background-item-name`: `service.build_plist` puts `<home>/bin/lmk serve` in `ProgramArguments`. `make
install` on the owner's M3 Ultra (macOS 27.2), which rewrites the plist and restarts the service. The owner reads
the row in System Settings → General → Login Items & Extensions (BGI-002: it cannot be read from here).
Also checked from here: the service comes up, `launchctl print` shows one run and a live pid, and that pid is the
python process (the script `exec`s, so launchd's restart-after-crash still watches the right process).

## 预期（跑之前写）
1. The row reads **"lmk"** (70%). For: `mysqld_safe`, a shell script, is listed by its own name on the owner's
   other Mac (BGI-001). Against: I have not seen documentation of the rule, and that row is from another macOS
   install; it could read "sh".
2. The old "python" row is gone rather than left beside the new one (60%): same label, same plist file. If macOS
   keys rows by label it is replaced; if by program it may linger until the next login.
3. macOS announces a background item again, once (80%): the program changed.
4. Service behaviour unchanged: up within the usual time, pid is python, `runs = 1` (90%).

## 运行
`make install`, then look.

## 结果
Owner's screenshot of System Settings → General → Login Items & Extensions on the M3 Ultra, 2026-12-08, with
build v0.8.2-3-g682a2a8 deployed:

- **The row reads "lmk"** ("Running in background", generic exec icon). Expectation 1 (70%) held.
- No "python" row in the part of the list the screenshot shows (LM Studio, lmk, node). The screenshot is a crop,
  so "the old row is gone" (expectation 2) is likely, not confirmed.
- Whether macOS showed a new notification (expectation 3): not reported.
- The service kept answering after the change (expectation 4), checked from the shell at deploy time.
