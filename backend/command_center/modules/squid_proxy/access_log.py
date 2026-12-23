import ipaddress
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


MAX_LOG_LINES = 500
MAX_LOG_ENTRIES = 50
METHODS = {"GET", "POST", "CONNECT", "HEAD", "PUT", "DELETE", "OPTIONS", "PATCH", "TRACE"}
TIMESTAMP = re.compile(r"^\d{10}\.\d+$")


def _tail_lines(path, max_lines):
    with path.open("rb") as stream:
        position = stream.seek(0, os.SEEK_END)
        block_size = 8192
        chunks = []
        newlines = 0
        while position > 0 and newlines <= max_lines:
            read_size = min(block_size, position)
            position -= read_size
            stream.seek(position)
            chunk = stream.read(read_size)
            chunks.append(chunk)
            newlines += chunk.count(b"\n")
        data = b"".join(reversed(chunks)).decode("utf-8", errors="replace")
        lines = data.splitlines()
        if position > 0 and lines:
            lines = lines[1:]
        return lines[-max_lines:]


def read_access_log(path):
    info = {
        "log_path": str(path),
        "log_exists": path.exists(),
        "log_readable": False,
        "log_state": "unavailable",
        "log_status": "unavailable",
        "entries": [],
    }
    if not info["log_exists"]:
        info["log_state"] = "missing"
        return info
    try:
        if not os.access(path, os.R_OK):
            info["log_state"] = "permission_denied"
            return info
        lines = _tail_lines(path, MAX_LOG_LINES)
        info["log_readable"] = True
        info["window_lines"] = len(lines)
        info["entries"] = [entry for entry in (parse_access_line(line) for line in lines) if entry]
        if info["entries"]:
            info["log_state"] = "available"
            info["log_status"] = "available"
        else:
            info["log_state"] = "empty"
            info["log_status"] = "empty"
    except OSError:
        info["log_state"] = "unavailable"
    return info


def summarize_connections(log_info, source_networks):
    entries = log_info.get("entries", [])
    log_info["recent_requests"] = entries[-MAX_LOG_ENTRIES:]
    counts = {}
    for entry in entries:
        host = entry.get("host")
        if host:
            counts[host] = counts.get(host, 0) + 1
    log_info["outbound_destination_counts"] = [
        {"host": host, "requests": counts[host]}
        for host in sorted(counts)
    ]
    log_info["outbound_destinations"] = sorted(counts)
    log_info["source_networks"] = source_networks
    return log_info


def _make_entry(timestamp_token, client, method, target, status, byte_count):
    host, destination, path = split_target(target)
    try:
        timestamp = datetime.fromtimestamp(float(timestamp_token), timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    except (ValueError, OverflowError, OSError):
        timestamp = timestamp_token
    return {
        "timestamp": timestamp,
        "client": client,
        "method": method,
        "host": host,
        "destination": destination,
        "path": path,
        "status": status,
        "bytes": byte_count,
    }


def _parse_native_line(parts):
    """Parse Squid's default native log layout.

    time elapsed client code/status bytes method URL user hierarchy type
    """
    code_status = parts[3]
    status_text = code_status.split("/", 1)[1] if "/" in code_status else code_status
    if not status_text.isdigit():
        return None
    method = parts[5].upper()
    if method not in METHODS:
        return None
    byte_count = int(parts[4]) if parts[4].isdigit() else None
    return _make_entry(parts[0], parts[2], method, parts[6], int(status_text), byte_count)


def parse_access_line(line):
    parts = line.split()
    if len(parts) < 2 or not TIMESTAMP.match(parts[0]):
        return None
    if len(parts) >= 10 and "/" in parts[3] and parts[5].upper() in METHODS:
        return _parse_native_line(parts)

    client = None
    method_index = None
    for index, part in enumerate(parts[1:], start=1):
        if client is None:
            try:
                ipaddress.ip_address(part)
            except ValueError:
                pass
            else:
                client = part
        if method_index is None and part.upper() in METHODS:
            method_index = index
    if client is None or method_index is None or method_index + 1 >= len(parts):
        return None
    method = parts[method_index].upper()
    target = parts[method_index + 1]
    status = None
    byte_count = None
    for token in parts[method_index + 2:]:
        if status is None and re.fullmatch(r"\d{3}", token):
            status = int(token)
        elif status is not None and byte_count is None and re.fullmatch(r"\d+|-", token):
            byte_count = None if token == "-" else int(token)
    if status is None:
        return None
    return _make_entry(parts[0], client, method, target, status, byte_count)


def split_target(target):
    if target.startswith(("http://", "https://")):
        parsed = urlsplit(target)
        host = parsed.hostname or ""
        port = parsed.port
        destination = f"{host}:{port}" if port else host
        return host, destination, parsed.path or "/"
    if ":" in target and target.rsplit(":", 1)[1].isdigit():
        host, port = target.rsplit(":", 1)
        return host, f"{host}:{port}", "/"
    return target, target, "/"
