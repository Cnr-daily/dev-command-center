from typing import Any

from .errors import ApiDispatchError
from .packet import ApiPacket
from .registry import RouteRegistry
from .route_guard import RouteGuard


class ApiDispatcher:
    def __init__(self, routes: RouteRegistry):
        self._routes = routes
        self._guard = RouteGuard()

    @property
    def route_count(self) -> int:
        return len(self._routes)

    def dispatch(self, packet: ApiPacket) -> dict[str, Any]:
        route = self._routes.get(packet.index)
        if route is None:
            raise ApiDispatchError("unknown_index", "No route is registered for this index.", 404)
        self._guard.validate(packet, route)
        result = route.handler(packet.payload)
        if not isinstance(result, dict):
            raise ApiDispatchError("invalid_handler_result", "Route handler returned an invalid result.", 500)
        return {
            "index": route.index,
            "source": route.source,
            "destination": route.destination,
            "status": "ok",
            "data": result,
        }
