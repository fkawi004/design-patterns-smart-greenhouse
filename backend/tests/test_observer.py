from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from src.application.alerts.subscribers import (
    AlertPersistenceSubscriber,
    MoistureThresholdSubscriber,
)
from src.application.readings.service import ReadingIngest
from src.domain.devices.entity import Device
from src.domain.events.alerts import Alert
from src.domain.events.bus import EventBus
from src.domain.events.events import AlertCreated, ReadingCreated, ThresholdCrossed
from src.domain.sensors.reading import Reading
from src.infrastructure.adapters.sensors.selector import SensorAdapterSelector


class RecordingReadingRepository:
    def __init__(self, devices: list[Device]) -> None:
        self.devices = {device.id: device for device in devices}
        self.readings: list[Reading] = []

    def get_device(self, device_id: UUID) -> Device | None:
        return self.devices.get(device_id)

    def insert(self, reading: Reading) -> Reading:
        self.readings.append(reading)
        return reading


class FixedThresholdReader:
    def get_moisture_threshold_low(self, _zone_id: UUID) -> float:
        return 0.2


class RecordingAlertWriter:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def insert(self, **values: Any) -> Alert:
        self.rows.append(values)
        return Alert(
            id=uuid4(),
            status="active",
            created_at=datetime.now(UTC),
            **values,
        )


def test_bus_keeps_subscription_order_and_isolates_handler_failure() -> None:
    bus = EventBus()
    calls: list[str] = []

    def first(_event: ReadingCreated) -> None:
        calls.append("first")

    def broken(_event: ReadingCreated) -> None:
        calls.append("broken")
        raise RuntimeError("subscriber failed")

    def last(_event: ReadingCreated) -> None:
        calls.append("last")

    bus.subscribe(ReadingCreated, first)
    bus.subscribe(ReadingCreated, broken)
    bus.subscribe(ReadingCreated, last)
    bus.publish(
        ReadingCreated(
            device_id=uuid4(),
            location_id=None,
            zone_id=None,
            value=0.5,
            unit="vwc",
            source="simulation",
            recorded_at=datetime.now(UTC),
        )
    )

    assert calls == ["first", "broken", "last"]


def test_ingest_publishes_only_for_tracking_enabled_device() -> None:
    tracked_id = uuid4()
    disabled_id = uuid4()
    location_id = uuid4()
    zone_id = uuid4()
    repository = RecordingReadingRepository(
        [
            Device(
                id=tracked_id,
                device_type="moisture_sensor",
                role="sensor",
                device_family="simulation",
                display_name="tracked",
                location_id=location_id,
                zone_id=zone_id,
                tracking_enabled=True,
            ),
            Device(
                id=disabled_id,
                device_type="moisture_sensor",
                role="sensor",
                device_family="simulation",
                display_name="disabled",
                tracking_enabled=False,
            ),
        ]
    )
    bus = EventBus()
    published: list[ReadingCreated] = []
    bus.subscribe(ReadingCreated, published.append)
    ingest = ReadingIngest(repository, SensorAdapterSelector(), bus)
    now = datetime.now(UTC)

    ingest.record(tracked_id, Reading(tracked_id, 0.3, "vwc", "mqtt", now))
    ingest.record(disabled_id, Reading(disabled_id, 0.4, "vwc", "mqtt", now))

    assert len(repository.readings) == 2
    assert len(published) == 1
    assert published[0].device_id == tracked_id
    assert published[0].location_id == location_id
    assert published[0].zone_id == zone_id


def test_threshold_event_is_persisted_by_subscriber() -> None:
    bus = EventBus()
    writer = RecordingAlertWriter()
    threshold = MoistureThresholdSubscriber(bus, FixedThresholdReader())
    persistence = AlertPersistenceSubscriber(writer, bus)
    created: list[AlertCreated] = []
    bus.subscribe(ReadingCreated, threshold.on_reading)
    bus.subscribe(ThresholdCrossed, persistence.on_threshold)
    bus.subscribe(AlertCreated, created.append)
    zone_id = uuid4()

    bus.publish(
        ReadingCreated(
            device_id=uuid4(),
            location_id=uuid4(),
            zone_id=zone_id,
            value=0.1,
            unit="vwc",
            source="simulation",
            recorded_at=datetime.now(UTC),
        )
    )

    assert writer.rows[0]["event_type"] == "threshold.crossed"
    assert writer.rows[0]["severity"] == "warning"
    assert writer.rows[0]["message"] == "Moisture below zone low"
    assert writer.rows[0]["zone_id"] == zone_id
    assert len(created) == 1
    assert created[0].zone_id == zone_id
    assert created[0].source_event_type == "threshold.crossed"
