#!/usr/bin/env python3
"""RastaGate: Windows readiness gate for AI agent repositories.

Rasta means path or route in Urdu and Hindi. Many agent frameworks are
built and tested on macOS or Linux first, then claim Windows support that
breaks on the first real machine: hardcoded POSIX paths, Unix shell
commands in setup scripts, reserved Windows filenames, case-insensitive
filename collisions, and CI that never runs on Windows at all.

RastaGate scans a repository folder read-only, with the standard library
only and no network calls, and reports those blockers before a Windows
user finds them. It never modifies the scanned tree.
"""

import argparse
import json
import os
import re
import sys

SEVERITY_ORDER = {"low": 1, "medium": 2, "high": 3}

RESERVED_NAMES = {
    "con", "prn", "aux", "nul",
    "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
    "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9",
}

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next"}
TEXT_SUFFIXES = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".sh", ".bash",
    ".json", ".yml", ".yaml", ".toml", ".md", ".txt", ".cfg", ".ini",
}
MAX_FILE_BYTES = 512 * 1024
MAX_PATH_CHARS = 240

POSIX_PATH = re.compile(r"""['"](/tmp/|/home/|/usr/local/|/etc/|/var/|~/\.)""")
UNIX_COMMAND = re.compile(
    r"(?<![\w-])(chmod\s+\+x|ln\s+-s|rm\s+-rf|mkdir\s+-p|export\s+[A-Z_]+=|source\s+\S+\.sh|/bin/(?:ba)?sh\b)"
)
ENV_DOLLAR = re.compile(r"\$\{?[A-Z][A-Z0-9_]{2,}\}?")
SHEBANG = re.compile(r"^#!\s*/usr/bin/env\s+(?:ba)?sh", re.MULTILINE)


def finding(severity, code, path, message):
    return {"severity": severity, "code": code, "path": path, "message": message}


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            yield os.path.join(dirpath, name)


def rel(root, path):
    return os.path.relpath(path, root).replace(os.sep, "/")


def scan(root):
    findings = []
    seen_lower = {}
    ci_files = []
    has_powershell = False
    has_shell_script = False
    readme_text = ""

    for path in iter_files(root):
        r = rel(root, path)
        if r.startswith("examples/"):
            continue  # demo fixtures may be intentionally broken; scan them directly to check them
        name = os.path.basename(path)
        stem = name.split(".")[0].lower()

        if stem in RESERVED_NAMES:
            findings.append(finding("high", "reserved-name", r,
                f"'{name}' is a reserved Windows device name and cannot be checked out on Windows."))
        if name != name.strip() or name.endswith("."):
            findings.append(finding("high", "trailing-dot-space", r,
                "Filename ends with a dot or space, which Windows strips silently."))
        if len(r) > MAX_PATH_CHARS:
            findings.append(finding("medium", "long-path", r,
                f"Relative path is {len(r)} characters; deep Windows checkouts can exceed the 260 character limit."))
        lower = r.lower()
        if lower in seen_lower and seen_lower[lower] != r:
            findings.append(finding("high", "case-collision", r,
                f"Collides with '{seen_lower[lower]}' on case-insensitive Windows filesystems."))
        seen_lower[lower] = r
        if os.path.islink(path):
            findings.append(finding("medium", "symlink", r,
                "Symlink in repo; Windows checkout needs Developer Mode or admin rights for symlinks."))

        suffix = os.path.splitext(name)[1].lower()
        if suffix in (".ps1", ".bat", ".cmd"):
            has_powershell = True
        if suffix in (".sh", ".bash"):
            has_shell_script = True
        if r.startswith(".github/workflows/") and suffix in (".yml", ".yaml"):
            ci_files.append(path)
        if name.lower() == "readme.md" and "/" not in r:
            try:
                with open(path, encoding="utf-8", errors="ignore") as fh:
                    readme_text = fh.read(MAX_FILE_BYTES)
            except OSError:
                pass

        if suffix not in TEXT_SUFFIXES:
            continue
        try:
            if os.path.getsize(path) > MAX_FILE_BYTES:
                continue
            with open(path, encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        except OSError:
            continue

        is_doc = suffix == ".md"
        is_test = name.startswith("test_") or "/tests/" in r or r.startswith("tests/")
        if name == "rastagate.py":
            continue
        if POSIX_PATH.search(text):
            findings.append(finding("low" if is_test else "medium" if is_doc else "high", "posix-path", r,
                "Hardcoded POSIX path (/tmp, /home, /usr/local, ~/.); use a platform path API or temp dir helper."))
        if suffix in (".sh", ".bash") or SHEBANG.search(text):
            if UNIX_COMMAND.search(text):
                findings.append(finding("medium", "unix-commands", r,
                    "Setup relies on Unix shell commands (chmod, ln -s, rm -rf, export); Windows users need a PowerShell or cross-platform equivalent."))
        elif suffix in (".json", ".yml", ".yaml", ".toml") and UNIX_COMMAND.search(text):
            findings.append(finding("medium", "unix-commands", r,
                "Script or CI step uses Unix shell commands; confirm the step is gated to non-Windows runners."))
        if suffix in (".json", ".yml", ".yaml") and ENV_DOLLAR.search(text) and "windows" in text.lower():
            findings.append(finding("low", "env-syntax", r,
                "Mixes $VAR shell syntax with Windows references; cmd.exe and PowerShell expand variables differently."))

    claims_windows = bool(re.search(r"(?i)\bwindows\b", readme_text))
    ci_text = ""
    for path in ci_files:
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                ci_text += fh.read(MAX_FILE_BYTES)
        except OSError:
            pass
    ci_has_windows = "windows" in ci_text.lower()
    ci_blocking_note = bool(re.search(r"(?i)continue-on-error:\s*true", ci_text)) and ci_has_windows

    if claims_windows and ci_files and not ci_has_windows:
        findings.append(finding("high", "no-windows-ci", "README.md",
            "README mentions Windows but no GitHub Actions workflow runs on a Windows runner, so the claim is untested."))
    if claims_windows and not ci_files:
        findings.append(finding("medium", "no-ci", "README.md",
            "README mentions Windows but there is no CI workflow to verify any platform."))
    if ci_blocking_note:
        findings.append(finding("low", "windows-ci-nonblocking", ".github/workflows",
            "A workflow sets continue-on-error; check the Windows job is not the non-blocking one, or Windows breakage stays invisible."))
    if has_shell_script and claims_windows and not has_powershell:
        findings.append(finding("medium", "no-windows-installer", "README.md",
            "Install path is shell scripts only, with no .ps1, .bat or .cmd equivalent for Windows users."))

    findings.sort(key=lambda f: (-SEVERITY_ORDER[f["severity"]], f["path"], f["code"]))
    return findings


def roman_urdu_summary(findings):
    high = sum(1 for f in findings if f["severity"] == "high")
    medium = sum(1 for f in findings if f["severity"] == "medium")
    low = sum(1 for f in findings if f["severity"] == "low")
    if not findings:
        return "Roman Urdu summary: koi Windows blocker nahi mila. Phir bhi asal Windows machine par test zaroor karein."
    return (
        f"Roman Urdu summary: kul {len(findings)} maslay milay, {high} baray, {medium} darmiyanay, {low} chhotay. "
        "Baray maslay pehle theek karein, warna Windows par repo checkout ya install fail ho sakta hai."
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Windows readiness gate for AI agent repositories.")
    parser.add_argument("path", nargs="?", default=".", help="Repository folder to scan (default: current folder)")
    parser.add_argument("--json", action="store_true", help="Print findings as JSON")
    parser.add_argument("--fail-on", choices=["low", "medium", "high"], default=None,
                        help="Exit 1 when a finding at or above this severity exists")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.path):
        print(f"Not a folder: {args.path}", file=sys.stderr)
        return 2

    findings = scan(args.path)
    if args.json:
        print(json.dumps({"findings": findings, "summary_roman_urdu": roman_urdu_summary(findings)}, indent=2))
    else:
        if not findings:
            print("RastaGate: no Windows blockers found.")
        for f in findings:
            print(f"[{f['severity'].upper()}] {f['code']} {f['path']}: {f['message']}")
        print(roman_urdu_summary(findings))

    if args.fail_on:
        threshold = SEVERITY_ORDER[args.fail_on]
        if any(SEVERITY_ORDER[f["severity"]] >= threshold for f in findings):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
