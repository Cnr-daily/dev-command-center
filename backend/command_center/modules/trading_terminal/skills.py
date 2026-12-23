"""Load the repo-local trading skills as a fetchable guard database.

The handler reads these files on every decision, so editing a skill changes
the guard set without redeploying. The Hermes installer mirrors the same
files into ~/.hermes/skills; this module remains the source of truth.
"""

from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
SKILL_DIR = PROJECT_ROOT / "trading-brain" / "skills"

REQUIRED = {
    "trade": "trading-trade-brain",
    "risk": "trading-risk-audit",
}
REQUIRED_GUARDS = {
    "no_execution",
    "no_secrets",
    "explicit_data",
    "estimate_not_guarantee",
    "human_approval",
}


def _frontmatter(text):
    match = re.match(r"^---\n(.*?)\n---", text, flags=re.S)
    if not match:
        return {}
    fields = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip('"')
    return fields


def _guards(text):
    match = re.search(r"## Guardrails\s*(.*?)(?=\n## )", text, flags=re.S)
    if not match:
        return []
    guards = []
    for line in match.group(1).splitlines():
        candidate = line.strip().lstrip("-* ").strip()
        if re.fullmatch(r"[a-z][a-z0-9_]+", candidate):
            guards.append(candidate)
    return guards


def load_skills():
    skills = {}
    if not SKILL_DIR.is_dir():
        return skills
    for path in sorted(SKILL_DIR.glob("*/SKILL.md")):
        text = path.read_text(encoding="utf-8")
        fields = _frontmatter(text)
        name = fields.get("name") or path.parent.name
        skills[name] = {
            "name": name,
            "version": fields.get("version", "unknown"),
            "guards": _guards(text),
            "path": str(path.relative_to(PROJECT_ROOT)),
        }
    return skills


def guard_status():
    """Return the required skill/guard state without reading skill bodies."""
    skills = load_skills()
    missing_skills = [name for required in REQUIRED.values() if required not in skills]
    missing_guards = []
    for required in REQUIRED.values():
        skill = skills.get(required)
        if not skill:
            continue
        missing = sorted(REQUIRED_GUARDS - set(skill["guards"]))
        if missing:
            missing_guards.append({"skill": required, "missing": missing})
    ok = not missing_skills and not missing_guards
    return {
        "state": "ok" if ok else "blocked",
        "skills": {
            name: {"version": skills[name]["version"], "guards": skills[name]["guards"]}
            for name in REQUIRED
            if name in skills
        },
        "missing_skills": missing_skills,
        "missing_guards": missing_guards,
    }