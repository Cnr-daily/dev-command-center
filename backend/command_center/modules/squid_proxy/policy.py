import ipaddress
import re
from pathlib import Path


_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_SERVICE_COMMANDS = {
    "start": ["systemctl", "start", "squid.service"],
    "stop": ["systemctl", "stop", "squid.service"],
    "reload": ["systemctl", "reload", "squid.service"],
    "pause": ["systemctl", "kill", "--signal=STOP", "squid.service"],
    "resume": ["systemctl", "kill", "--signal=CONT", "squid.service"],
}


SQUID_HELPER_PATH = Path("/usr/local/libexec/dcc-squid-helper.py")


def normalize_domains(values: object) -> list[str]:
    if not isinstance(values, (list, tuple)) or len(values) > 100:
        raise ValueError("Provide at most 100 domain names.")
    domains = set()
    for value in values:
        if not isinstance(value, str):
            raise ValueError("Domain names must be text.")
        raw = value.strip().lower().lstrip(".").rstrip(".")
        if not raw or len(raw) > 253 or any(char in raw for char in "/\\:@*\n\r\t "):
            raise ValueError("Enter a hostname only, without a URL, wildcard, or IP address.")
        try:
            ascii_name = raw.encode("idna").decode("ascii")
        except UnicodeError as error:
            raise ValueError("Enter a valid DNS hostname.") from error
        try:
            ipaddress.ip_address(ascii_name)
        except ValueError:
            pass
        else:
            raise ValueError("Enter a DNS hostname, not an IP address.")
        labels = ascii_name.split(".")
        if len(labels) < 2 or any(not _LABEL.fullmatch(label) for label in labels):
            raise ValueError("Enter a fully qualified DNS hostname.")
        domains.add(ascii_name)
    return sorted(domains)


def build_filter_include(values: object) -> str:
    domains = normalize_domains(values)
    lines = [
        "# Managed by Dev Command Center. Changes are reviewed before reload.",
        "# This file contains only outbound destination-domain denies.",
    ]
    if domains:
        patterns = " ".join(f".{domain}" for domain in domains)
        lines.extend(
            [
                "",
                f"acl dev_command_center_blocked_domains dstdomain {patterns}",
                "http_access deny dev_command_center_blocked_domains",
            ]
        )
    return "\n".join(lines) + "\n"


def service_command(action: str) -> list[str]:
    try:
        return list(_SERVICE_COMMANDS[action])
    except (KeyError, TypeError) as error:
        raise ValueError("Unsupported Squid service action.") from error
