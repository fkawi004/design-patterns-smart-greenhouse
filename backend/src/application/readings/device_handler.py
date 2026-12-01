from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from src.application.readings.dto import ReadingDto
from src.application.readings.errors import (
    ReadingDeviceNotFoundError,
    ReadingValidationError,
)
from src.application.readings.service import ReadingIngest, ReadingRepository
from src.domain.devices.entity import Device
from src.domain.sensors.reading import Reading


class PayloadTranslator(Protocol):
    def translate(
        self,
        device: Device,
        payload: dict[str, Any],
        recorded_at: datetime | None = None,
        source: str = "mqtt",
    ) -> Reading: ...


class DeviceReadingHandler:
    """Translate an external payload, then use the shared Phase 5 ingest path."""

    def __init__(
        self,
        repository: ReadingRepository,
        translator: PayloadTranslator,
        ingest: ReadingIngest,
    ) -> None:
        self.repository = repository
        self.translator = translator
        self.ingest = ingest

    def receive(
        self,
        device_id: UUID,
        payload: dict[str, Any],
        *,
        source: str,
        recorded_at: datetime | None = None,
    ) -> ReadingDto:
        device = self.repository.get_device(device_id)
        if device is None:
            raise ReadingDeviceNotFoundError("Device was not found.")
        if device.role != "sensor":
            raise ReadingValidationError("Readings can only be stored for sensor devices.")
        protocol = device.default_config.get("protocol")
        if protocol != source:
            raise ReadingValidationError(
                f"Device protocol '{protocol}' does not accept '{source}' readings."
            )
        reading = self.translator.translate(
            device,
            payload,
            recorded_at,
            source=source,
        )
        return self.ingest.record(device_id, reading)
