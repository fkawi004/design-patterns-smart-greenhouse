from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.application.alerts.dto import AlertDto
from src.application.alerts.errors import InvalidAlertStatusError
from src.application.alerts.service import AlertService
from src.interfaces.api.event_dependencies import alert_repository

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


def get_alert_service() -> AlertService:
    return AlertService(alert_repository)


@router.get("", response_model=list[AlertDto])
def list_alerts(
    status: str = "active",
    location_id: UUID | None = None,
    zone_id: UUID | None = None,
    since: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    service: AlertService = Depends(get_alert_service),
) -> list[AlertDto]:
    try:
        return service.list_alerts(
            status=status,
            location_id=location_id,
            zone_id=zone_id,
            since=since,
            limit=limit,
        )
    except InvalidAlertStatusError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
