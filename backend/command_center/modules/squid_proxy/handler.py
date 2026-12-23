from backend.command_center.api_engine.errors import ApiDispatchError
from .inspection import SquidInspector
from .operations import apply_filter, preview_filter, run_service_action


def status(_payload: dict, inspector=None) -> dict:
    return (inspector or SquidInspector()).inspect()


def filter_preview(payload: dict, inspector=None) -> dict:
    try:
        current = (inspector or SquidInspector()).inspect()
        return preview_filter(
            payload.get("domains", []),
            current["config"].get("blocked_domains", []),
            current["config"].get("managed_include_supported", False),
        )
    except ValueError as error:
        raise ApiDispatchError("invalid_filter", str(error), 400) from error


def filter_apply(payload: dict, inspector=None) -> dict:
    confirmation = payload.get("confirmation", "")
    if confirmation != "APPLY SQUID FILTER":
        raise ApiDispatchError("operator_confirmation_required", "Confirm the filter change first.", 403)
    try:
        current = (inspector or SquidInspector()).inspect()
        return apply_filter(
            payload.get("domains", []),
            confirmation,
            current["config"].get("managed_include_supported", False),
        )
    except ValueError as error:
        raise ApiDispatchError("invalid_filter", str(error), 400) from error


def service_action(payload: dict) -> dict:
    return run_service_action(payload.get("action", ""), payload.get("confirmation", ""))
