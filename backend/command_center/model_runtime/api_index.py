"""Backend-owned index for the model console API calls and frontend hooks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

from .handler import poll as poll_handler, start as start_handler, status as status_handler


@dataclass(frozen=True, slots=True)
class ModelApiSpec:
    key: str
    index: int
    handler: str
    hooks: Tuple[str, ...]
    purpose: str


MODEL_API_INDEX = {
    "status": ModelApiSpec(
        "status",
        6001,
        "status",
        ("model-dashboard",),
        "Model, reasoning, runtime state, queue depth, and recent jobs",
    ),
    "start": ModelApiSpec(
        "start",
        6002,
        "start",
        ("model-dashboard",),
        "Enqueue a standalone model console job",
    ),
    "poll": ModelApiSpec(
        "poll",
        6003,
        "poll",
        ("model-dashboard",),
        "Poll a standalone model console job",
    ),
}

MODEL_HANDLERS = {
    "status": status_handler,
    "start": start_handler,
    "poll": poll_handler,
}

MODEL_ROUTE_SPECS = tuple(
    (spec.index, "model_dashboard", MODEL_HANDLERS[spec.handler], spec.hooks)
    for spec in MODEL_API_INDEX.values()
)