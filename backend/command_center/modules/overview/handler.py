"""Readiness status for the main workspace."""


def status(_payload: dict) -> dict:
    return {
        "module": "overview",
        "state": "ready",
        "state_label": "Local API ready",
    }
