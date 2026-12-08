# What macOS calls lmk's background item

2026-12-08. The owner installed lmk from Homebrew on a managed 64 GB Mac; System Settings → General → Login Items &
Extensions lists the service as **"python"** with a question-mark icon, and macOS announced a background item of
that name. Nothing in lmk's output or README says that "python" is lmk.

## Findings

### BGI-001 The item is named after the program launchd is told to run
lmk registers one LaunchAgent (`ai.kitten.lmk`) whose `ProgramArguments[0]` is `~/.lmk/app/.venv/bin/python`
(`lmk/service.py`). The file is not signed by a developer, so the list has only the file's name to show. In the
owner's screenshot of the same list another unsigned item, Homebrew's `mysqld_safe` — a `/bin/sh` script — is shown
under its own file name, not as "sh".

### BGI-002 The list cannot be read from a script without an administrator
`sfltool dumpbtm` asks for `system.privilege.admin` and fails without a person at the keyboard. What the list shows
has to be looked at in System Settings (or with `sudo sfltool dumpbtm`).

## Experiments
- [exp01-register-the-lmk-command](exp01-register-the-lmk-command/README.md)

## Decision log
- 2026-12-08, owner: "let's do b" — make the item show as lmk. I had recommended saying so in `lmk up`'s output
  first (certain) and trying the rename as an experiment; the owner chose the rename. Not done: the line of
  explanation.
