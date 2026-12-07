#!/usr/bin/env python3
"""Pre-commit guard: block secrets, env files, large files and third-party PDFs.

Called by .githooks/pre-commit on the staged files. Standard library only.
Run manually: python scripts/check_secrets.py [--all]  (--all scans every tracked file)
"""

import re
import subprocess
import sys
from pathlib import Path

MAX_BYTES = 10 * 1024 * 1024
PATTERNS = {
    "Anthropic API key": re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"),
    "OpenAI-style API key": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}"),
    "GitHub token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})"),
    "AWS access key id": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "Private key block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "Groq API key": re.compile(r"\bgsk_[A-Za-z0-9]{40,}"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
}
BLOCKED_NAMES = {".env", ".env.local", ".env.production"}
BLOCKED_PREFIXES = ("data/raw/", "var/")
ALLOWED_FILES = {"scripts/check_secrets.py"}  # contains the patterns themselves


def git_files(all_files: bool) -> list[str]:
    cmd = (
        ["git", "ls-files", "-z"]
        if all_files
        else ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"]
    )
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8", "replace").split("\0") if p]


def problems_for(path_str: str) -> list[str]:
    path = Path(path_str)
    found: list[str] = []
    if path.name in BLOCKED_NAMES:
        found.append("environment file must never be committed")
    if path_str.startswith(BLOCKED_PREFIXES):
        found.append("third-party data and local state stay outside git (data/raw/, var/)")
    if not path.exists() or path_str in ALLOWED_FILES:
        return found
    size = path.stat().st_size
    if size > MAX_BYTES:
        found.append(f"file is {size / 1_048_576:.1f} MB (limit 10 MB)")
        return found
    try:
        text = path.read_text("utf-8")
    except (UnicodeDecodeError, OSError):
        return found  # binary file: name/size checks only
    for label, pattern in PATTERNS.items():
        if pattern.search(text):
            found.append(f"looks like: {label}")
    return found


def main(argv: list[str]) -> int:
    files = git_files(all_files="--all" in argv)
    failures = {f: p for f in files if (p := problems_for(f))}
    if not failures:
        return 0
    print("Commit blocked by scripts/check_secrets.py:", file=sys.stderr)
    for f, probs in failures.items():
        for p in probs:
            print(f"  {f}: {p}", file=sys.stderr)
    print("Unstage the file (git restore --staged <file>) or remove the secret.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
