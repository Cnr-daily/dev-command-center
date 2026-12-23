import ipaddress
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path


CONFIG_PATH = Path("/etc/squid/squid.conf")
FILTER_PATH = Path("/etc/squid/conf.d/dev-command-center-filter.conf")
BACKUP_PATH = Path("/var/backups/dev-command-center/squid-filter.conf")
DOMAIN_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def _domains(values):
    if not isinstance(values, list) or len(values) > 100:
        raise ValueError("Invalid domain list.")
    result = set()
    for value in values:
        if not isinstance(value, str):
            raise ValueError("Invalid domain value.")
        raw = value.strip().lower().lstrip(".").rstrip(".")
        if not raw or len(raw) > 253 or any(c in raw for c in "/\\:@*\n\r\t "):
            raise ValueError("Invalid domain value.")
        try:
            name = raw.encode("idna").decode("ascii")
        except UnicodeError as error:
            raise ValueError("Invalid domain value.") from error
        try:
            ipaddress.ip_address(name)
        except ValueError:
            pass
        else:
            raise ValueError("IP addresses are not accepted as domain rules.")
        if len(name.split(".")) < 2 or any(not DOMAIN_LABEL.fullmatch(label) for label in name.split(".")):
            raise ValueError("Invalid DNS hostname.")
        result.add(name)
    return sorted(result)


def _include_is_managed(config_path):
    config_root = config_path.parent.resolve()
    managed_dir = config_root / "conf.d"
    if managed_dir.is_symlink() or not managed_dir.resolve().is_relative_to(config_root):
        return False
    expected = managed_dir.resolve()
    try:
        lines = config_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    for line in lines:
        try:
            parts = shlex.split(line, comments=True)
        except ValueError:
            continue
        if len(parts) < 2 or parts[0].lower() != "include":
            continue
        pattern = Path(parts[1])
        if not pattern.is_absolute():
            pattern = config_path.parent / pattern
        if pattern.name == "*.conf" and pattern.parent.resolve() == expected:
            return True
    return False


def _render_include(domains):
    lines = [
        "# Managed by Dev Command Center. Changes are reviewed before reload.",
        "# This file contains only outbound destination-domain denies.",
    ]
    if domains:
        patterns = " ".join(f".{domain}" for domain in domains)
        lines.extend([
            "",
            f"acl dev_command_center_blocked_domains dstdomain {patterns}",
            "http_access deny dev_command_center_blocked_domains",
        ])
    return ("\n".join(lines) + "\n").encode("utf-8")


def _atomic_write(path, data, mode):
    path.parent.mkdir(mode=0o700 if "backups" in path.parts else 0o755, parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(prefix=".dcc-squid-", dir=path.parent)
    try:
        os.fchmod(descriptor, mode)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _restore(path, previous):
    if previous is None:
        path.unlink(missing_ok=True)
    else:
        _atomic_write(path, previous, 0o644)


def apply_filter_transaction(domains, config_path=CONFIG_PATH, filter_path=FILTER_PATH, backup_path=BACKUP_PATH, runner=subprocess.run):
    config_path = Path(config_path)
    filter_path = Path(filter_path)
    backup_path = Path(backup_path)
    expected_filter = config_path.parent.resolve() / "conf.d" / "dev-command-center-filter.conf"
    if filter_path.resolve(strict=False) != expected_filter:
        return {"ok": False, "code": "invalid_target"}
    if not _include_is_managed(config_path):
        return {"ok": False, "code": "include_missing"}
    try:
        normalized = _domains(domains)
    except ValueError:
        return {"ok": False, "code": "invalid_domains"}
    previous = filter_path.read_bytes() if filter_path.is_file() else None
    if previous is not None:
        _atomic_write(backup_path, previous, 0o600)
    else:
        backup_path.unlink(missing_ok=True)
    _atomic_write(filter_path, _render_include(normalized), 0o644)

    parsed = runner(["/usr/sbin/squid", "-k", "parse", "-f", str(config_path)], capture_output=True, text=True, timeout=12, check=False)
    if parsed.returncode != 0:
        _restore(filter_path, previous)
        return {"ok": False, "code": "parse_failed"}

    service = runner(["/usr/bin/systemctl", "show", "squid.service", "--no-pager", "-p", "ActiveState", "-p", "CanReload"], capture_output=True, text=True, timeout=5, check=False)
    if service.returncode != 0:
        _restore(filter_path, previous)
        return {"ok": False, "code": "service_status_unavailable"}
    state = dict(line.split("=", 1) for line in service.stdout.splitlines() if "=" in line)
    active_state = state.get("ActiveState")
    if active_state not in {"active", "inactive", "failed"}:
        _restore(filter_path, previous)
        return {"ok": False, "code": "service_state_unknown"}
    reloaded = False
    if active_state == "active":
        if state.get("CanReload") != "yes":
            _restore(filter_path, previous)
            return {"ok": False, "code": "reload_unsupported"}
        result = runner(["/usr/bin/systemctl", "reload", "squid.service"], capture_output=True, text=True, timeout=20, check=False)
        if result.returncode != 0:
            _restore(filter_path, previous)
            runner(["/usr/bin/systemctl", "reload", "squid.service"], capture_output=True, text=True, timeout=20, check=False)
            return {"ok": False, "code": "reload_failed"}
        reloaded = True
    return {"ok": True, "domain_count": len(normalized), "reloaded": reloaded}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if os.geteuid() != 0 or len(argv) != 2 or argv[0] != "apply-filter":
        print(json.dumps({"ok": False, "code": "not_authorized"}))
        return 2
    try:
        domains = json.loads(argv[1])
    except ValueError:
        print(json.dumps({"ok": False, "code": "invalid_packet"}))
        return 2
    try:
        result = apply_filter_transaction(domains)
    except (OSError, subprocess.TimeoutExpired):
        result = {"ok": False, "code": "operation_failed"}
    print(json.dumps(result))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
