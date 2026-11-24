from collections.abc import Callable
from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.domain.events.alerts import Alert, AlertSeverity, AlertStatus
from src.infrastructure.persistence.models import AlertRow, ZoneRow


class SqlAlchemyAlertRepository:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self.session_factory = session_factory

    def insert(
        self,
        *,
        location_id: UUID | None,
        zone_id: UUID | None,
        device_id: UUID | None,
        severity: AlertSeverity,
        message: str,
        event_type: str,
    ) -> Alert:
        with self.session_factory() as session:
            row = AlertRow(
                location_id=location_id,
                zone_id=zone_id,
                device_id=device_id,
                severity=severity,
                message=message,
                event_type=event_type,
                status="active",
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return self._to_domain(row)

    def get_moisture_threshold_low(self, zone_id: UUID) -> float | None:
        with self.session_factory() as session:
            value = session.scalar(
                select(ZoneRow.moisture_threshold_low).where(ZoneRow.id == zone_id)
            )
            return float(value) if value is not None else None

    def list_alerts(
        self,
        *,
        status: str,
        location_id: UUID | None,
        zone_id: UUID | None,
        since: datetime | None,
        limit: int,
    ) -> list[Alert]:
        statement = select(AlertRow)
        if status != "all":
            statement = statement.where(AlertRow.status == status)
        if location_id is not None:
            statement = statement.where(AlertRow.location_id == location_id)
        if zone_id is not None:
            statement = statement.where(AlertRow.zone_id == zone_id)
        if since is not None:
            statement = statement.where(AlertRow.created_at >= since)
        statement = statement.order_by(AlertRow.created_at.desc(), AlertRow.id.desc()).limit(
            limit
        )
        with self.session_factory() as session:
            rows = session.scalars(statement).all()
            return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(row: AlertRow) -> Alert:
        return Alert(
            id=row.id,
            location_id=row.location_id,
            zone_id=row.zone_id,
            device_id=row.device_id,
            severity=cast(AlertSeverity, row.severity),
            message=row.message,
            event_type=row.event_type,
            status=cast(AlertStatus, row.status),
            created_at=row.created_at,
        )
