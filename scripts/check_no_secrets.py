#!/usr/bin/env python3
"""Fail if tracked text files contain obvious credential material."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = {
    "GitHub token": re.compile(
        r"ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    ),
    "AWS access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "Private key": re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "Slack token": re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
}


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"],
        check=True,
        capture_output=True,
    )
    return [Path(part.decode()) for part in result.stdout.split(b"\0") if part]


def main() -> int:
    findings = []
    for rel in tracked_files():
        path = ROOT / rel
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, pattern in PATTERNS.items():
            if pattern.search(text):
                findings.append((label, rel))
    if not findings:
        print("OK: no obvious credential patterns in tracked files.")
        return 0
    for label, rel in findings:
        print(f"possible {label}: {rel}")
    print(f"FAIL: {len(findings)} possible credential finding(s).")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())