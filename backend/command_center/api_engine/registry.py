from dataclasses import dataclass
from typing import Callable, Any


Handler = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True, slots=True)
class RouteSpec:
    index: int
    source: str
    destination: str
    handler: Handler


class RouteRegistry:
    def __init__(self):
        self._routes: dict[int, RouteSpec] = {}

    def register(self, route: RouteSpec) -> None:
        if route.index <= 0 or route.index in self._routes:
            raise ValueError("Route indexes must be unique positive integers.")
        if not route.source or not route.destination or not callable(route.handler):
            raise ValueError("Route source, destination, and handler are required.")
        self._routes[route.index] = route

    def get(self, index: int) -> RouteSpec | None:
        return self._routes.get(index)

    def __len__(self) -> int:
        return len(self._routes)
