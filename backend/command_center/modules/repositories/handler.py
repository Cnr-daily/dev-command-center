"""Read-only repository module hook; no Git commands run yet."""


def status(_payload: dict) -> dict:
    return {
        "module": "repositories",
        "state": "not_configured",
        "state_label": "Not configured",
        "repositories": [],
    }
