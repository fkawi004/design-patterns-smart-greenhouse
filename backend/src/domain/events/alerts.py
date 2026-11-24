from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

AlertSeverity = Literal["info", "warning", "critical"]
AlertStatus = Literal["active", "resolved"]


@dataclass(frozen=True, slots=True)
class Alert:
    id: UUID
    location_id: UUID | None
    zone_id: UUID | None
    device_id: UUID | None
    severity: AlertSeverity
    message: str
    event_type: str
    status: AlertStatus
    created_at: datetime
