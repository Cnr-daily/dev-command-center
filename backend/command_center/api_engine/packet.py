from dataclasses import dataclass
from typing import Any

from .errors import ApiDispatchError


_REQUIRED_FIELDS = {"index", "source", "destination", "payload"}


@dataclass(frozen=True, slots=True)
class ApiPacket:
    index: int
    source: str
    destination: str
    payload: dict[str, Any]

    @classmethod
    def parse(cls, value: Any) -> "ApiPacket":
        if not isinstance(value, dict) or set(value) != _REQUIRED_FIELDS:
            raise ApiDispatchError("invalid_packet", "Packet fields are invalid.", 400)
        index = value["index"]
        if isinstance(index, bool) or not isinstance(index, int) or index <= 0:
            raise ApiDispatchError("invalid_index", "Index must be a positive integer.", 400)
        source = value["source"]
        destination = value["destination"]
        if not isinstance(source, str) or not 1 <= len(source) <= 64:
            raise ApiDispatchError("invalid_source", "Source is invalid.", 400)
        if not isinstance(destination, str) or not 1 <= len(destination) <= 64:
            raise ApiDispatchError("invalid_destination", "Destination is invalid.", 400)
        payload = value["payload"]
        if not isinstance(payload, dict):
            raise ApiDispatchError("invalid_payload", "Payload must be an object.", 400)
        return cls(index, source, destination, payload)
