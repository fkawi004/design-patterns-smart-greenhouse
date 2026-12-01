import logging
from typing import Any
from uuid import UUID

from src.application.readings.errors import ReadingDeviceNotFoundError
from src.infrastructure.adapters.sensors.errors import SensorAdapterError
from src.infrastructure.db import SessionLocal
from src.infrastructure.mqtt.transport import MqttTransport
from src.infrastructure.settings import get_settings
from src.interfaces.api.reading_dependencies import build_device_reading_handler

logger = logging.getLogger(__name__)


def _handle_mqtt_reading(device_id: UUID, payload: dict[str, Any]) -> None:
    try:
        with SessionLocal() as session:
            build_device_reading_handler(session).receive(device_id, payload, source="mqtt")
    except ReadingDeviceNotFoundError:
        logger.warning("Dropping MQTT reading for unknown device %s", device_id)
    except (ValueError, SensorAdapterError):
        logger.exception("Dropping invalid MQTT reading for device %s", device_id)


def _build_transport() -> MqttTransport | None:
    broker_url = get_settings().mqtt_broker_url.strip()
    if not broker_url:
        return None
    return MqttTransport(broker_url, _handle_mqtt_reading)


mqtt_transport = _build_transport()


def publish_mqtt_sampling_config(
    device_id: UUID,
    sampling_interval_seconds: int,
    tracking_enabled: bool,
) -> None:
    if mqtt_transport is None:
        return
    mqtt_transport.publish_sampling_config(
        device_id,
        sampling_interval_seconds,
        tracking_enabled,
    )
