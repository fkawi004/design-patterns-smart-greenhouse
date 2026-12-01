import asyncio
import json
from collections.abc import Generator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from src.application.readings.device_handler import DeviceReadingHandler
from src.application.readings.service import ReadingIngest
from src.application.realtime.ws_subscriber import DashboardEventSubscriber
from src.domain.events.bus import EventBus
from src.domain.events.events import AlertCreated, ReadingCreated
from src.infrastructure.adapters.sensors.mqtt import MqttSensorAdapter
from src.infrastructure.adapters.sensors.selector import SensorAdapterSelector
from src.infrastructure.db import SessionLocal
from src.infrastructure.mqtt.transport import MqttTransport
from src.infrastructure.persistence.models import DeviceRow, ReadingRow
from src.infrastructure.persistence.reading_repository import SqlAlchemyReadingRepository
from src.main import app


@pytest.fixture(autouse=True)
def clean_phase_12_test_data() -> Generator[None, None, None]:
    _clean_rows()
    yield
    _clean_rows()


def _clean_rows() -> None:
    with SessionLocal() as session:
        session.execute(delete(DeviceRow).where(DeviceRow.display_name.like("Phase 12 test%")))
        session.commit()


def _create_http_sensor(*, tracking_enabled: bool = True) -> DeviceRow:
    with SessionLocal() as session:
        row = DeviceRow(
            device_type="moisture_sensor",
            role="sensor",
            device_family="edge",
            display_name=f"Phase 12 test HTTP {uuid4()}",
            default_config={"protocol": "http", "unit": "vwc"},
            sampling_interval_seconds=30,
            tracking_enabled=tracking_enabled,
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        session.expunge(row)
        return row


def test_device_http_get_post_and_websocket_frame() -> None:
    device = _create_http_sensor()

    with TestClient(app) as client:
        sampling = client.get(f"/api/devices/{device.id}/sampling")
        with client.websocket_connect("/api/ws") as websocket:
            response = client.post(
                f"/api/devices/{device.id}/readings",
                json={"value": 0.41, "unit": "vwc"},
            )
            frame = websocket.receive_json()

    assert sampling.status_code == 200
    assert sampling.json() == {
        "sampling_interval_seconds": 30,
        "tracking_enabled": True,
    }
    assert response.status_code == 201
    assert response.json()["source"] == "http"
    assert frame["type"] == "reading.created"
    assert frame["payload"]["device_id"] == str(device.id)
    assert frame["payload"]["source"] == "http"
    with SessionLocal() as session:
        stored = session.scalar(
            select(ReadingRow).where(
                ReadingRow.device_id == device.id,
                ReadingRow.source == "http",
            )
        )
        assert stored is not None


def test_http_tracking_off_stores_without_publishing() -> None:
    device = _create_http_sensor(tracking_enabled=False)
    bus = EventBus()
    published: list[ReadingCreated] = []
    bus.subscribe(ReadingCreated, published.append)

    with SessionLocal() as session:
        repository = SqlAlchemyReadingRepository(session)
        ingest = ReadingIngest(repository, SensorAdapterSelector(), bus)
        handler = DeviceReadingHandler(repository, MqttSensorAdapter(), ingest)
        reading = handler.receive(
            device.id,
            {"value": 0.44, "unit": "vwc"},
            source="http",
        )

    assert reading.source == "http"
    assert published == []


def test_device_http_unknown_device_returns_404() -> None:
    client = TestClient(app)
    missing_id = uuid4()

    assert client.get(f"/api/devices/{missing_id}/sampling").status_code == 404
    assert client.post(
        f"/api/devices/{missing_id}/readings",
        json={"value": 0.5, "unit": "vwc"},
    ).status_code == 404


class CapturingManager:
    def __init__(self) -> None:
        self.messages: list[dict[str, object]] = []

    async def broadcast(self, message: dict[str, object]) -> None:
        self.messages.append(message)


def test_dashboard_subscriber_serializes_reading_and_alert_events() -> None:
    async def scenario() -> list[dict[str, object]]:
        manager = CapturingManager()
        subscriber = DashboardEventSubscriber(manager)  # type: ignore[arg-type]
        subscriber.bind_loop(asyncio.get_running_loop())
        now = datetime.now(UTC)
        zone_id = uuid4()
        subscriber.on_reading(
            ReadingCreated(
                device_id=uuid4(),
                location_id=uuid4(),
                zone_id=zone_id,
                value=0.37,
                unit="vwc",
                source="simulation",
                recorded_at=now,
                tracking_enabled=True,
                sampling_interval_seconds=5,
            )
        )
        subscriber.on_alert(
            AlertCreated(
                id=uuid4(),
                location_id=uuid4(),
                zone_id=zone_id,
                device_id=uuid4(),
                severity="warning",
                message="Moisture below zone low",
                source_event_type="threshold.crossed",
                status="active",
                created_at=now,
            )
        )
        await asyncio.sleep(0.01)
        return manager.messages

    messages = asyncio.run(scenario())

    assert [message["type"] for message in messages] == ["reading.created", "alert.created"]
    assert messages[0]["payload"]["zone_id"] is not None  # type: ignore[index]
    assert messages[1]["payload"]["zone_id"] is not None  # type: ignore[index]


class FakeMqttClient:
    def __init__(self) -> None:
        self.on_connect: Any = None
        self.on_message: Any = None
        self.published: list[tuple[str, str, bool]] = []

    def publish(self, topic: str, payload: str, retain: bool) -> SimpleNamespace:
        self.published.append((topic, payload, retain))
        return SimpleNamespace(rc=0)


def test_mqtt_transport_routes_payload_and_retains_config() -> None:
    received: list[tuple[UUID, dict[str, Any]]] = []
    client = FakeMqttClient()
    transport = MqttTransport(
        "mqtt://broker:1883",
        lambda device_id, payload: received.append((device_id, payload)),
        client,
    )
    device_id = uuid4()

    handled = transport.handle_message(
        f"greenhouse/devices/{device_id}/reading",
        b'{"value": 0.39, "unit": "vwc"}',
    )
    transport.publish_sampling_config(device_id, 30, True)

    assert handled is True
    assert received == [(device_id, {"value": 0.39, "unit": "vwc"})]
    topic, payload, retain = client.published[0]
    assert topic == f"greenhouse/devices/{device_id}/config"
    assert json.loads(payload) == {
        "sampling_interval_seconds": 30,
        "tracking_enabled": True,
    }
    assert retain is True


def test_openapi_lists_only_production_resource_routes() -> None:
    paths = TestClient(app).get("/openapi.json").json()["paths"]

    assert "/api/devices/{device_id}/sampling" in paths
    assert "/api/devices/{device_id}/readings" in paths
    assert not any(path.startswith("/dev/") for path in paths)
