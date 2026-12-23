#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this installer with sudo: sudo ./scripts/install-squid-helper.sh" >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="${REPO_ROOT}/backend/command_center/modules/squid_proxy/privileged_helper.py"
TARGET="/usr/local/libexec/dcc-squid-helper.py"

install -d -m 0755 /usr/local/libexec
install -m 0755 -o root -g root "${SOURCE}" "${TARGET}"
echo "Installed ${TARGET}"
echo "The Squid filter controls will become available after the local Squid configuration includes /etc/squid/conf.d/*.conf."
