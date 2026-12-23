import glob
import ipaddress
import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

from .access_log import read_access_log, summarize_connections
from .policy import SQUID_HELPER_PATH


CONFIG_PATH = Path("/etc/squid/squid.conf")
ACCESS_LOG_PATH = Path("/var/log/squid/access.log")
MAX_CONFIG_BYTES = 1_500_000
MAX_CONFIG_FILES = 32
WILDCARDS = {"*", "0.0.0.0", "::", "[::]"}


class SquidInspector:
    def __init__(self, config_path=CONFIG_PATH, command_runner=None, access_log_path=ACCESS_LOG_PATH):
        self.config_path = Path(config_path)
        self.config_root = self.config_path.parent.resolve()
        self.access_log_path = Path(access_log_path)
        self.command_runner = command_runner or subprocess.run

    def inspect(self):
        service = self._service_status()
        directives, include_supported, config_state = self._read_config_tree()
        ports = self._ports(directives)
        listeners = self._listeners(set(ports)) if ports else []
        addresses = self._host_addresses()
        wildcard = any(item["bind"] in WILDCARDS for item in listeners)
        callable_addresses = addresses if wildcard else sorted({item["bind"] for item in listeners})
        config_valid = self._config_valid() if config_state == "readable" else False
        access_rules, acl_names, unused_acls, auth_configured, blocked = self._summarize(directives)
        source_networks = self._source_networks(directives)
        log_path = self._configured_access_log(directives)
        connections = self._connections(log_path, source_networks)
        managed_dir = self.config_root / "conf.d"
        active = service["active_state"] == "active"
        return {
            "module": "squid_proxy",
            "state": "active" if active else service["active_state"],
            "state_label": "Active" if active else service["state_label"],
            "service": service,
            "endpoint": {
                "port": ports[0] if ports else None,
                "ports": ports,
                "listeners": listeners,
                "wildcard_listener": wildcard,
                "callable_addresses": callable_addresses,
                "summary": self._endpoint_summary(callable_addresses, ports[0] if ports else None, wildcard),
            },
            "config": {
                "state": config_state,
                "path": str(self.config_path),
                "valid": config_valid,
                "writable": os.access(self.config_path, os.W_OK),
                "managed_directory_writable": os.access(managed_dir, os.W_OK),
                "managed_include_supported": include_supported,
                "managed_filter_path": str(managed_dir / "dev-command-center-filter.conf"),
                "access_rules": access_rules,
                "defined_acls": acl_names,
                "unused_acls": unused_acls,
                "auth_configured": auth_configured,
                "blocked_domains": blocked,
            },
            "connections": connections,
            "service_actions_enabled": bool(shutil.which("pkexec") and shutil.which("systemctl")),
            "filter_actions_enabled": bool(include_supported and shutil.which("pkexec") and self._helper_ready()),
        }

    def _helper_ready(self):
        try:
            info = SQUID_HELPER_PATH.stat()
        except OSError:
            return False
        return info.st_uid == 0 and (info.st_mode & 0o022) == 0 and os.access(SQUID_HELPER_PATH, os.X_OK)

    def _run(self, command, timeout=5):
        try:
            return self.command_runner(
                command, capture_output=True, text=True, timeout=timeout, check=False
            )
        except (OSError, subprocess.TimeoutExpired):
            return SimpleNamespace(returncode=127, stdout="", stderr="")

    def _service_status(self):
        result = self._run([
            "systemctl", "show", "squid.service", "--no-pager",
            "-p", "LoadState", "-p", "ActiveState", "-p", "SubState",
            "-p", "MainPID", "-p", "CanReload",
        ])
        values = {}
        for line in result.stdout.splitlines():
            key, _, value = line.partition("=")
            values[key] = value
        active = values.get("ActiveState", "unknown")
        return {
            "load_state": values.get("LoadState", "unknown"),
            "active_state": active,
            "sub_state": values.get("SubState", "unknown"),
            "main_pid": int(values["MainPID"]) if values.get("MainPID", "").isdigit() else None,
            "can_reload": values.get("CanReload") == "yes",
            "state_label": "Status unavailable" if result.returncode else active.title(),
        }

    def _read_config_tree(self):
        directives = []
        visited = set()
        include_supported = False
        state = "readable"

        def visit(path, depth=0):
            nonlocal include_supported, state
            try:
                resolved = path.resolve(strict=True)
                if not resolved.is_relative_to(self.config_root):
                    return
                if resolved in visited or depth > 4 or len(visited) >= MAX_CONFIG_FILES:
                    return
                if resolved.stat().st_size > MAX_CONFIG_BYTES:
                    state = "too_large"
                    return
                visited.add(resolved)
                lines = resolved.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                state = "unavailable"
                return
            for raw in lines:
                try:
                    parts = shlex.split(raw, comments=True, posix=True)
                except ValueError:
                    state = "invalid"
                    continue
                if not parts:
                    continue
                directive, args = parts[0].lower(), parts[1:]
                if directive == "include" and args:
                    include_pattern = Path(args[0])
                    if not include_pattern.is_absolute():
                        include_pattern = resolved.parent / include_pattern
                    managed_dir = self.config_root / "conf.d"
                    expected_directory = managed_dir.resolve()
                    if not managed_dir.is_symlink() and expected_directory.is_relative_to(self.config_root) and include_pattern.name == "*.conf" and include_pattern.parent.resolve() == expected_directory:
                        include_supported = True
                    for match in sorted(glob.glob(str(include_pattern))):
                        visit(Path(match), depth + 1)
                else:
                    directives.append((directive, args))

        visit(self.config_path)
        return directives, include_supported, state

    @staticmethod
    def _ports(directives):
        ports = set()
        for directive, args in directives:
            if directive not in {"http_port", "https_port"} or not args:
                continue
            spec = args[0]
            if spec.startswith("[") and "]:" in spec:
                port_text = spec.rsplit(":", 1)[1]
            elif ":" in spec:
                port_text = spec.rsplit(":", 1)[1]
            else:
                port_text = spec
            if port_text.isdigit() and 1 <= int(port_text) <= 65535:
                ports.add(int(port_text))
        return sorted(ports)

    def _listeners(self, ports):
        result = self._run(["ss", "-H", "-ltn"])
        listeners = []
        for line in result.stdout.splitlines():
            fields = line.split()
            if len(fields) < 4:
                continue
            local = fields[3]
            bind, separator, port_text = local.rpartition(":")
            if separator and port_text.isdigit() and int(port_text) in ports:
                listeners.append({"bind": bind or "*", "port": int(port_text)})
        return listeners

    def _host_addresses(self):
        result = self._run(["ip", "-j", "-4", "addr", "show", "scope", "global"])
        try:
            interfaces = json.loads(result.stdout)
        except (ValueError, TypeError):
            return []
        addresses = set()
        for interface in interfaces if isinstance(interfaces, list) else []:
            if "UP" not in interface.get("flags", []):
                continue
            for item in interface.get("addr_info", []):
                if item.get("family") == "inet" and item.get("scope") == "global":
                    address = item.get("local", "")
                    try:
                        parsed = ipaddress.ip_address(address)
                    except ValueError:
                        continue
                    if not parsed.is_loopback and not parsed.is_link_local:
                        addresses.add(str(parsed))
        return sorted(addresses)

    def _configured_access_log(self, directives):
        for directive, args in directives:
            if directive != "access_log" or not args:
                continue
            value = args[0]
            if value in {"none", "stderr", "stdout", "syslog"}:
                continue
            path = Path(value)
            if path.is_absolute():
                return path
        return self.access_log_path

    @staticmethod
    def _source_networks(directives):
        networks = set()
        for directive, args in directives:
            if directive == "acl" and len(args) >= 3 and args[1].lower() == "src":
                for value in args[2:]:
                    if value and not value.startswith("!") and "/" in value:
                        networks.add(value)
        return sorted(networks)

    def _connections(self, log_path, source_networks):
        return summarize_connections(read_access_log(log_path), source_networks)

    @staticmethod
    def _summarize(directives):
        acl_types = {}
        used = set()
        access_rules = []
        blocked = []
        auth_configured = False
        for directive, args in directives:
            if directive == "auth_param":
                auth_configured = True
            elif directive == "acl" and len(args) >= 2:
                name, acl_type = args[0], args[1]
                acl_types[name] = acl_type
                if name == "dev_command_center_blocked_domains" and acl_type == "dstdomain":
                    blocked.extend(value.lstrip(".") for value in args[2:] if not value.startswith("!"))
            elif directive == "http_access" and len(args) >= 1:
                action = args[0]
                acl_names = [name.lstrip("!") for name in args[1:]]
                used.update(acl_names)
                access_rules.append(" ".join([action, *acl_names]))
        return access_rules, sorted(acl_types), sorted(set(acl_types) - used), auth_configured, sorted(set(blocked))

    def _config_valid(self):
        result = self._run(["squid", "-k", "parse", "-f", str(self.config_path)], timeout=10)
        return result.returncode == 0

    @staticmethod
    def _endpoint_summary(addresses, port, wildcard):
        if port is None:
            return "No proxy listener configured"
        if not addresses:
            return f"Configured port {port}; listener not detected"
        rendered = ", ".join(f"{address}:{port}" for address in addresses)
        scope = " (all interfaces)" if wildcard else ""
        return rendered + scope
