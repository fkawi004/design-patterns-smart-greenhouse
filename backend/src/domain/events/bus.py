import logging
from collections import defaultdict
from collections.abc import Callable
from typing import TypeVar, cast

EventT = TypeVar("EventT")
EventHandler = Callable[[object], None]

logger = logging.getLogger(__name__)


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type[object], list[EventHandler]] = defaultdict(list)

    def subscribe(
        self,
        event_type: type[EventT],
        handler: Callable[[EventT], None],
    ) -> None:
        self._handlers[event_type].append(cast(EventHandler, handler))

    def publish(self, event: object) -> None:
        for handler in tuple(self._handlers.get(type(event), ())):
            try:
                handler(event)
            except Exception:
                logger.exception(
                    "Event subscriber failed for %s",
                    type(event).__name__,
                )
