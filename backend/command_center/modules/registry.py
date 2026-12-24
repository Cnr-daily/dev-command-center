from functools import partial

from ..api_engine.registry import RouteRegistry, RouteSpec
from .cloudflare_workers.handler import status as cloudflare_status
from .github.handler import status as github_status
from ..model_runtime.api_index import MODEL_ROUTE_SPECS
from .overview.handler import status as overview_status
from .repositories.handler import status as repositories_status
from .squid_proxy.handler import filter_apply, filter_preview, service_action, status as squid_status
from .trading_terminal.api_index import TERMINAL_ROUTE_SPECS


ROUTE_TABLE = (
    (1001, "overview", overview_status, ()),
    (2001, "repositories", repositories_status, ()),
    (2002, "github", github_status, ()),
    (3001, "cloudflare_workers", cloudflare_status, ()),
    (4001, "squid_proxy", squid_status, ()),
    (4002, "squid_proxy", filter_preview, ()),
    (4003, "squid_proxy", filter_apply, ()),
    (4004, "squid_proxy", service_action, ()),
    *TERMINAL_ROUTE_SPECS,
    *MODEL_ROUTE_SPECS,
)


def build_route_registry(squid_inspector=None) -> RouteRegistry:
    registry = RouteRegistry()
    for index, destination, handler, _hooks in ROUTE_TABLE:
        if squid_inspector is not None and index in {4001, 4002, 4003}:
            handler = partial(handler, inspector=squid_inspector)
        registry.register(RouteSpec(index, "frontend", destination, handler))
    return registry
