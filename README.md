# RastaGate

Windows readiness gate for AI agent repositories, by [TechAura](https://techaurah.com).

Rasta means path or route in Urdu and Hindi. Most agent frameworks are built on macOS or Linux first. Windows support gets claimed in the README, then breaks on the first real machine: a hardcoded `/tmp` path, an install script that only speaks bash, a file named `aux.txt` that Windows refuses to check out, two files that differ only by letter case, or CI that never runs on Windows at all so nobody notices.

RastaGate scans a repository folder read-only, standard library only, no network calls, and reports those blockers before a Windows user finds them.

## What it checks

- Reserved Windows device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1` to `COM9`, `LPT1` to `LPT9`) and filenames ending in a dot or space, which Windows strips silently.
- Case-insensitive filename collisions, long relative paths, and symlinks that need Developer Mode or admin rights on Windows.
- Hardcoded POSIX paths such as `/tmp/`, `/home/`, `/usr/local/` and `~/.` in code (high), docs (medium) and tests (low).
- Unix shell commands in setup scripts and CI steps (`chmod +x`, `ln -s`, `rm -rf`, `export NAME=`, `source x.sh`, `/bin/sh`).
- The honesty checks: a README that mentions Windows while no GitHub Actions workflow runs on a Windows runner, a Windows claim with no CI at all, `continue-on-error` that may hide Windows breakage, and a shell-only install path with no `.ps1`, `.bat` or `.cmd` equivalent.

Every report ends with a plain Roman Urdu summary, so a small business owner can read the verdict without developer English.

## Quick start

```bash
python rastagate.py path/to/repo
python rastagate.py path/to/repo --fail-on high
python rastagate.py path/to/repo --json
python rastagate.py examples/demo-repo
```

Exit code is 1 when `--fail-on` is set and a finding at or above that severity exists, so it can gate CI before a release claims Windows support. Exit code 2 means the path is not a folder.

The demo repo in `examples/demo-repo` is intentionally broken: it claims Windows support, ships a bash-only installer with Unix commands, hardcodes a `/tmp` cache path, and its CI runs on Ubuntu only. Scanning it should report all four problems. This repository itself passes its own gate, and CI proves it on Ubuntu and Windows.

## Honest limits

RastaGate is a static scan. It cannot run your agent on Windows, catch runtime-only failures such as console encoding, file locking or antivirus interference, or tell whether a POSIX path sits behind a correct platform check. Treat a clean report as "no obvious blockers", then still run real tests on a Windows runner. A non-blocking Windows CI job is a warning sign, not coverage.

## Why this exists

Built after studying trending agent frameworks, including [future-agi/omega](https://github.com/future-agi/omega) (Apache-2.0), whose README is honest that Windows support is partial: CI runs only the subagent tests there and that job does not block merges, and macOS has no CI job yet. That honesty is rare and welcome. The gap RastaGate fills is a small preflight any agent repo can run to find the Windows blockers hiding in paths, filenames, installers and CI matrices, before users do. Original TechAura code, no copied implementation.

## Development

```bash
python -m unittest -v
python rastagate.py . --fail-on high
```

Python 3.10 or newer, no dependencies. CI runs Ubuntu and Windows on Python 3.10 and 3.12.

## License

MIT. See LICENSE.
