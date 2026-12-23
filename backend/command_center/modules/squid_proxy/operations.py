import json
import shutil
import subprocess
from pathlib import Path

from backend.command_center.api_engine.errors import ApiDispatchError
from .policy import SQUID_HELPER_PATH, build_filter_include, normalize_domains, service_command


_CONFIRMATION_PHRASES = {
    "start": "START SQUID",
    "stop": "STOP SQUID",
    "pause": "PAUSE SQUID",
    "resume": "RESUME SQUID",
    "reload": "RELOAD SQUID",
}
_FILTER_CONFIRMATION = "APPLY SQUID FILTER"


def _pkexec_path(explicit=None):
    path = explicit or shutil.which("pkexec")
    if not path:
        raise ApiDispatchError("admin_helper_unavailable", "Local administrator authorization is unavailable.", 503)
    return path


def run_service_action(action, confirmation, runner=subprocess.run, pkexec_path=None):
    if action not in _CONFIRMATION_PHRASES:
        raise ApiDispatchError("unsupported_action", "Squid action is not allowed.", 400)
    if confirmation != _CONFIRMATION_PHRASES[action]:
        raise ApiDispatchError("operator_confirmation_required", "Confirm this service action first.", 403)
    command = service_command(action)
    argv = [_pkexec_path(pkexec_path), "/usr/bin/systemctl", *command[1:]]
    try:
        result = runner(argv, capture_output=True, text=True, timeout=40, check=False)
    except subprocess.TimeoutExpired as error:
        raise ApiDispatchError("service_action_timeout", "Squid service action timed out.", 504) from error
    except OSError as error:
        raise ApiDispatchError("service_action_unavailable", "Squid service action could not be started.", 503) from error
    if result.returncode != 0:
        raise ApiDispatchError(
            "service_action_not_completed",
            "The action was not completed; approve the local authorization prompt and recheck status.",
            403,
        )
    return {"service": "squid.service", "action": action, "state": "completed"}


def _resolve_helper(helper_path=None):
    if helper_path is not None:
        return Path(helper_path)
    helper = SQUID_HELPER_PATH
    try:
        info = helper.stat()
    except OSError as error:
        raise ApiDispatchError("admin_helper_unavailable", "The installed Squid helper is missing.", 503) from error
    if info.st_uid != 0 or info.st_mode & 0o022:
        raise ApiDispatchError("admin_helper_unavailable", "The Squid helper is not root-owned and writable only by root.", 503)
    return helper


def apply_filter(domains, confirmation, include_supported, runner=subprocess.run, pkexec_path=None, helper_path=None):
    normalized = normalize_domains(domains)
    if confirmation != _FILTER_CONFIRMATION:
        raise ApiDispatchError("operator_confirmation_required", "Confirm the filter change first.", 403)
    if not include_supported:
        raise ApiDispatchError("managed_include_unavailable", "This Squid config does not include the managed filter location.", 409)
    executable = _pkexec_path(pkexec_path)
    helper = _resolve_helper(helper_path)
    argv = [
        executable,
        "/usr/bin/python3",
        "-I",
        str(helper),
        "apply-filter",
        json.dumps(normalized, separators=(",", ":")),
    ]
    try:
        result = runner(argv, capture_output=True, text=True, timeout=75, check=False)
    except subprocess.TimeoutExpired as error:
        raise ApiDispatchError("filter_apply_timeout", "Filter validation or reload timed out.", 504) from error
    except OSError as error:
        raise ApiDispatchError("filter_apply_unavailable", "Filter application could not be started.", 503) from error
    if result.returncode != 0:
        raise ApiDispatchError(
            "filter_apply_not_completed",
            "The filter was not applied; approve the local authorization prompt and check Squid status.",
            403,
        )
    try:
        response = json.loads(result.stdout)
    except (ValueError, TypeError) as error:
        raise ApiDispatchError("invalid_admin_response", "The local helper returned an invalid response.", 502) from error
    if response.get("ok") is not True:
        raise ApiDispatchError("filter_apply_failed", "Squid rejected the filter change; the previous config was restored.", 422)
    return {"state": "applied", "domain_count": response.get("domain_count", len(normalized)), "reloaded": bool(response.get("reloaded"))}


def preview_filter(domains, current_domains, include_supported):
    normalized = normalize_domains(domains)
    current = normalize_domains(current_domains)
    return {
        "current_domains": current,
        "proposed_domains": normalized,
        "config_preview": build_filter_include(normalized),
        "changed": current != normalized,
        "apply_supported": bool(include_supported),
        "requires_operator_confirmation": True,
    }
