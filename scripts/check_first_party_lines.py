#!/usr/bin/env python3
"""Enforce the 300-line limit for first-party text files.

Vendored assets under trading-brain/skills/ are third-party and exempt, as are
virtual environments and caches. See agents.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

LIMIT = 300
ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
}
EXCLUDED_PREFIXES = ("trading-brain/skills/",)
TEXT_SUFFIXES = {
    ".py",
    ".mjs",
    ".js",
    ".css",
    ".html",
    ".md",
    ".toml",
    ".yml",
    ".yaml",
    ".sh",
    ".txt",
    ".json",
    ".cfg",
    ".ini",
    ".example",
}


def is_excluded(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    if rel.as_posix().startswith(EXCLUDED_PREFIXES):
        return True
    return any(part in EXCLUDED_DIRS for part in rel.parts[:-1])


def main() -> int:
    violations = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if is_excluded(path):
            continue
        lines = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
        if lines > LIMIT:
            violations.append((lines, path.relative_to(ROOT)))
    if not violations:
        print(f"OK: all first-party text files are at or under {LIMIT} lines.")
        return 0
    for lines, rel in violations:
        print(f"TOO LONG ({lines}): {rel}")
    print(f"FAIL: {len(violations)} first-party file(s) exceed {LIMIT} lines.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())