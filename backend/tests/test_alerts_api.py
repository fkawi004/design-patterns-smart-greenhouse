from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from urllib.parse import quote
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, or_, select

from src.domain.sensors.reading import Reading
from src.infrastructure.db import SessionLocal
from src.infrastructure.persistence.models import (
    ActuatorStateRow,
    AlertRow,
    DeviceRow,
    LocationRow,
    ZoneRow,
)
from src.interfaces.api.reading_dependencies import build_reading_ingest
from src.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_phase_11_test_data() -> Generator[None, None, None]:
    _clean_rows()
    yield
    _clean_rows()


def _clean_rows() -> None:
    with SessionLocal() as session:
        device_ids = select(DeviceRow.id).where(
            DeviceRow.display_name.like("Phase 11 test%")
        )
        location_ids = select(LocationRow.id).where(
            LocationRow.name.like("Phase 11 test%")
        )
        session.execute(
            delete(AlertRow).where(
                or_(
                    AlertRow.device_id.in_(device_ids),
                    AlertRow.location_id.in_(location_ids),
                )
            )
        )
        session.execute(delete(DeviceRow).where(DeviceRow.id.in_(device_ids)))
        session.execute(delete(LocationRow).where(LocationRow.id.in_(location_ids)))
        session.commit()


def _seed_location_and_sensor() -> tuple[LocationRow, ZoneRow, ZoneRow, DeviceRow]:
    with SessionLocal() as session:
        location = LocationRow(name=f"Phase 11 test location {uuid4()}")
        session.add(location)
        session.flush()
        bench = ZoneRow(
            location_id=location.id,
            name="Bench 1",
            moisture_threshold_low=0.2,
            moisture_threshold_high=0.5,
            schedule={},
        )
        other = ZoneRow(
            location_id=location.id,
            name="Bench 2",
            moisture_threshold_low=0.2,
            moisture_threshold_high=0.5,
            schedule={},
        )
        session.add_all([bench, other])
        session.flush()
        sensor = DeviceRow(
            device_type="moisture_sensor",
            role="sensor",
            device_family="simulation",
            display_name=f"Phase 11 test sensor {uuid4()}",
            default_config={"protocol": "simulation"},
            location_id=location.id,
            zone_id=bench.id,
            sampling_interval_seconds=60,
            tracking_enabled=True,
        )
        session.add(sensor)
        session.commit()
        for row in (location, bench, other, sensor):
            session.refresh(row)
            session.expunge(row)
        return location, bench, other, sensor


def _seed_actuator(*, state: str, updated_at: datetime | None = None) -> DeviceRow:
    with SessionLocal() as session:
        actuator = DeviceRow(
            device_type="water_pump",
            role="actuator",
            device_family="simulation",
            display_name=f"Phase 11 test pump {uuid4()}",
            default_config={"protocol": "simulation"},
            sampling_interval_seconds=300,
            tracking_enabled=True,
        )
        session.add(actuator)
        session.flush()
        session.add(
            ActuatorStateRow(
                device_id=actuator.id,
                state=state,
                updated_at=updated_at or datetime.now(UTC),
            )
        )
        session.commit()
        session.refresh(actuator)
        session.expunge(actuator)
        return actuator


def _alerts_for_device(device_id: UUID) -> list[dict]:
    response = client.get("/api/alerts?status=all&limit=200")
    assert response.status_code == 200
    return [row for row in response.json() if row["device_id"] == str(device_id)]


def test_low_moisture_alert_is_persisted_and_filterable_by_zone() -> None:
    location, bench, other, sensor = _seed_location_and_sensor()
    with SessionLocal() as session:
        ingest = build_reading_ingest(session)
        ingest.record(
            sensor.id,
            Reading(
                device_id=sensor.id,
                value=0.1,
                unit="vwc",
                source="simulation",
                recorded_at=datetime.now(UTC),
            ),
        )

    bench_response = client.get(f"/api/alerts?zone_id={bench.id}")
    other_response = client.get(f"/api/alerts?zone_id={other.id}")

    assert bench_response.status_code == 200
    assert other_response.status_code == 200
    assert len(bench_response.json()) == 1
    alert = bench_response.json()[0]
    assert alert["event_type"] == "threshold.crossed"
    assert alert["severity"] == "warning"
    assert alert["message"] == "Moisture below zone low"
    assert alert["location_id"] == str(location.id)
    assert alert["zone_id"] == str(bench.id)
    assert other_response.json() == []


def test_failed_command_on_unassigned_pump_creates_alert_with_null_scope() -> None:
    actuator = _seed_actuator(
        state="running",
        updated_at=datetime.now(UTC) - timedelta(minutes=31),
    )

    command = client.post(
        "/api/commands",
        json={
            "command_type": "stop_pump",
            "device_id": str(actuator.id),
            "payload": {},
        },
    )

    assert command.status_code == 200
    assert command.json()["status"] == "failed"
    alerts = _alerts_for_device(actuator.id)
    assert len(alerts) == 1
    assert alerts[0]["event_type"] == "command.failed"
    assert alerts[0]["message"] == "Max run time exceeded"
    assert alerts[0]["location_id"] is None
    assert alerts[0]["zone_id"] is None


def test_transition_to_error_creates_critical_state_alert() -> None:
    actuator = _seed_actuator(state="idle")

    transition = client.post(
        f"/api/devices/{actuator.id}/transition",
        json={"target": "error"},
    )

    assert transition.status_code == 200
    alerts = _alerts_for_device(actuator.id)
    assert len(alerts) == 1
    assert alerts[0]["event_type"] == "state.changed"
    assert alerts[0]["severity"] == "critical"
    assert alerts[0]["message"] == "Actuator entered error"


def test_alert_filters_validate_status_and_since() -> None:
    _location, bench, _other, sensor = _seed_location_and_sensor()
    with SessionLocal() as session:
        ingest = build_reading_ingest(session)
        ingest.record(
            sensor.id,
            Reading(sensor.id, 0.1, "vwc", "simulation", datetime.now(UTC)),
        )

    invalid = client.get("/api/alerts?status=pending")
    future_since = quote(
        (datetime.now(UTC) + timedelta(minutes=1)).isoformat(),
        safe="",
    )
    future = client.get(f"/api/alerts?zone_id={bench.id}&since={future_since}")

    assert invalid.status_code == 400
    assert future.status_code == 200
    assert future.json() == []
