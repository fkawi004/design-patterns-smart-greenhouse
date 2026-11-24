from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ReadingCreated:
    device_id: UUID | None
    location_id: UUID | None
    zone_id: UUID | None
    value: float
    unit: str
    source: str
    recorded_at: datetime
    event_type: ClassVar[str] = "reading.created"


@dataclass(frozen=True, slots=True)
class ThresholdCrossed:
    device_id: UUID | None
    location_id: UUID | None
    zone_id: UUID | None
    moisture: float
    threshold: float
    event_type: ClassVar[str] = "threshold.crossed"


@dataclass(frozen=True, slots=True)
class CommandFailed:
    device_id: UUID | None
    location_id: UUID | None
    zone_id: UUID | None
    message: str
    event_type: ClassVar[str] = "command.failed"


@dataclass(frozen=True, slots=True)
class ActuatorStateChanged:
    device_id: UUID | None
    location_id: UUID | None
    zone_id: UUID | None
    state: str
    event_type: ClassVar[str] = "state.changed"
