from datetime import datetime
from typing import Protocol
from uuid import UUID

from src.application.alerts.dto import AlertDto
from src.application.alerts.errors import InvalidAlertStatusError
from src.domain.events.alerts import Alert


class AlertReader(Protocol):
    def list_alerts(
        self,
        *,
        status: str,
        location_id: UUID | None,
        zone_id: UUID | None,
        since: datetime | None,
        limit: int,
    ) -> list[Alert]: ...


class AlertService:
    def __init__(self, repository: AlertReader) -> None:
        self.repository = repository

    def list_alerts(
        self,
        *,
        status: str,
        location_id: UUID | None,
        zone_id: UUID | None,
        since: datetime | None,
        limit: int,
    ) -> list[AlertDto]:
        if status not in {"active", "resolved", "all"}:
            raise InvalidAlertStatusError(
                "Alert status must be 'active', 'resolved', or 'all'."
            )
        return [
            self._to_dto(alert)
            for alert in self.repository.list_alerts(
                status=status,
                location_id=location_id,
                zone_id=zone_id,
                since=since,
                limit=limit,
            )
        ]

    @staticmethod
    def _to_dto(alert: Alert) -> AlertDto:
        return AlertDto(
            id=alert.id,
            location_id=alert.location_id,
            zone_id=alert.zone_id,
            device_id=alert.device_id,
            severity=alert.severity,
            message=alert.message,
            event_type=alert.event_type,
            status=alert.status,
            created_at=alert.created_at,
        )
