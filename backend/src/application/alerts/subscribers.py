from typing import Protocol
from uuid import UUID

from src.domain.events.alerts import Alert, AlertSeverity
from src.domain.events.bus import EventBus
from src.domain.events.events import (
    ActuatorStateChanged,
    AlertCreated,
    CommandFailed,
    ReadingCreated,
    ThresholdCrossed,
)


class ZoneThresholdReader(Protocol):
    def get_moisture_threshold_low(self, zone_id: UUID) -> float | None: ...


class AlertWriter(Protocol):
    def insert(
        self,
        *,
        location_id: UUID | None,
        zone_id: UUID | None,
        device_id: UUID | None,
        severity: AlertSeverity,
        message: str,
        event_type: str,
    ) -> Alert: ...


class MoistureThresholdSubscriber:
    def __init__(self, bus: EventBus, threshold_reader: ZoneThresholdReader) -> None:
        self.bus = bus
        self.threshold_reader = threshold_reader

    def on_reading(self, event: ReadingCreated) -> None:
        if event.unit != "vwc" or event.zone_id is None:
            return
        threshold = self.threshold_reader.get_moisture_threshold_low(event.zone_id)
        if threshold is None or event.value >= threshold:
            return
        self.bus.publish(
            ThresholdCrossed(
                device_id=event.device_id,
                location_id=event.location_id,
                zone_id=event.zone_id,
                moisture=event.value,
                threshold=threshold,
            )
        )


class AlertPersistenceSubscriber:
    def __init__(self, repository: AlertWriter, bus: EventBus | None = None) -> None:
        self.repository = repository
        self.bus = bus or EventBus()

    def _insert(
        self,
        *,
        location_id: UUID | None,
        zone_id: UUID | None,
        device_id: UUID | None,
        severity: AlertSeverity,
        message: str,
        event_type: str,
    ) -> None:
        alert = self.repository.insert(
            location_id=location_id,
            zone_id=zone_id,
            device_id=device_id,
            severity=severity,
            message=message,
            event_type=event_type,
        )
        self.bus.publish(
            AlertCreated(
                id=alert.id,
                location_id=alert.location_id,
                zone_id=alert.zone_id,
                device_id=alert.device_id,
                severity=alert.severity,
                message=alert.message,
                source_event_type=alert.event_type,
                status=alert.status,
                created_at=alert.created_at,
            )
        )

    def on_threshold(self, event: ThresholdCrossed) -> None:
        self._insert(
            location_id=event.location_id,
            zone_id=event.zone_id,
            device_id=event.device_id,
            severity="warning",
            message="Moisture below zone low",
            event_type=event.event_type,
        )

    def on_command(self, event: CommandFailed) -> None:
        self._insert(
            location_id=event.location_id,
            zone_id=event.zone_id,
            device_id=event.device_id,
            severity="warning",
            message=event.message,
            event_type=event.event_type,
        )

    def on_state(self, event: ActuatorStateChanged) -> None:
        if event.state != "error":
            return
        self._insert(
            location_id=event.location_id,
            zone_id=event.zone_id,
            device_id=event.device_id,
            severity="critical",
            message="Actuator entered error",
            event_type=event.event_type,
        )
