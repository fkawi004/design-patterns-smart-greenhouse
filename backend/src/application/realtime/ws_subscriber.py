import asyncio
import logging
from datetime import datetime
from uuid import UUID

from src.application.realtime.connection_manager import ConnectionManager
from src.domain.events.events import ActuatorStateChanged, AlertCreated, ReadingCreated

logger = logging.getLogger(__name__)


def _json_value(value: object) -> object:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


class DashboardEventSubscriber:
    def __init__(self, manager: ConnectionManager) -> None:
        self.manager = manager
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def on_reading(self, event: ReadingCreated) -> None:
        self._schedule(
            "reading.created",
            {
                "device_id": event.device_id,
                "location_id": event.location_id,
                "zone_id": event.zone_id,
                "value": event.value,
                "unit": event.unit,
                "source": event.source,
                "recorded_at": event.recorded_at,
                "tracking_enabled": event.tracking_enabled,
                "sampling_interval_seconds": event.sampling_interval_seconds,
            },
        )

    def on_alert(self, event: AlertCreated) -> None:
        self._schedule(
            "alert.created",
            {
                "id": event.id,
                "location_id": event.location_id,
                "zone_id": event.zone_id,
                "device_id": event.device_id,
                "severity": event.severity,
                "message": event.message,
                "event_type": event.source_event_type,
                "status": event.status,
                "created_at": event.created_at,
            },
        )

    def on_state(self, event: ActuatorStateChanged) -> None:
        self._schedule(
            "actuator.state_changed",
            {
                "device_id": event.device_id,
                "location_id": event.location_id,
                "zone_id": event.zone_id,
                "state": event.state,
            },
        )

    def _schedule(self, event_type: str, payload: dict[str, object]) -> None:
        if self._loop is None or self._loop.is_closed():
            return
        message = {
            "type": event_type,
            "payload": {key: _json_value(value) for key, value in payload.items()},
        }
        try:
            asyncio.run_coroutine_threadsafe(self.manager.broadcast(message), self._loop)
        except RuntimeError:
            logger.exception("Dashboard WebSocket broadcast could not be scheduled")
