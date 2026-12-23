from .errors import ApiDispatchError
from .packet import ApiPacket
from .registry import RouteSpec


class RouteGuard:
    """Validate packet routing claims against the indexed route."""

    def validate(self, packet: ApiPacket, route: RouteSpec) -> None:
        if packet.source != route.source:
            raise ApiDispatchError("source_mismatch", "Packet source is not allowed.", 403)
        if packet.destination != route.destination:
            raise ApiDispatchError(
                "destination_mismatch",
                "Packet destination does not match its index.",
                409,
            )
