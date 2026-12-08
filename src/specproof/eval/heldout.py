"""Held-out guard (BUILD_PLAN M7-T7): run once, only with --final, and log every run."""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from pathlib import Path

from specproof.errors import InvalidInputError

LOG = Path("eval/reports/HELDOUT_LOG.md")
HEADER = "# Held-out runs\n\nEvery held-out run is logged here, whatever the numbers.\n\n"


def previous_runs(log: Path = LOG) -> int:
    """Number of logged held-out runs."""
    if not log.exists():
        return 0
    return sum(1 for line in log.read_text(encoding="utf-8").splitlines() if line.startswith("## "))


def check_heldout(final: bool, force_rerun: str | None, log: Path = LOG) -> None:
    """Refuse a held-out run without --final, or a second one without --force-rerun."""
    if not final:
        raise InvalidInputError("the held-out set needs --final (and a human's go-ahead)")
    if previous_runs(log) and not (force_rerun and force_rerun.strip()):
        raise InvalidInputError(
            "held-out already run once; a rerun needs --force-rerun '<reason>' (it is logged)"
        )


def _git(*args: str) -> str:
    try:
        out = subprocess.run(["git", *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out.stdout.strip() or "unknown"


def log_heldout(results_md: str, force_rerun: str | None = None, log: Path = LOG) -> None:
    """Append who, when, commit and the numbers."""
    log.parent.mkdir(parents=True, exist_ok=True)
    text = log.read_text(encoding="utf-8") if log.exists() else HEADER
    when = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    entry = [
        f"## {when}: commit {_git('rev-parse', '--short', 'HEAD')}",
        f"- Operator: {_git('config', 'user.name')}",
    ]
    if force_rerun:
        entry.append(f"- Rerun reason: {force_rerun}")
    entry += ["", results_md.strip(), "", ""]
    log.write_text(text + "\n".join(entry), encoding="utf-8", newline="\n")
