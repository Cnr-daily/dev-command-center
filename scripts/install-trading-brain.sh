#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${HERMES_HOME:-$HOME/.hermes}/skills"
mkdir -p "$DEST"

count=0
for skill_dir in "$ROOT"/trading-brain/skills/*/; do
  name="$(basename "$skill_dir")"
  source_file="$skill_dir/SKILL.md"
  if [[ ! -f "$source_file" ]]; then
    echo "Missing SKILL.md for $name" >&2
    exit 1
  fi
  rm -rf "$DEST/$name"
  mkdir -p "$DEST/$name"
  cp "$source_file" "$DEST/$name/SKILL.md"
  count=$((count + 1))
done

echo "Installed $count trading-brain skills into $DEST"
echo "Rerun this script after editing trading-brain/."