import logging
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.application.devices.actuator_state_service import ActuatorStateService
from src.application.devices.dto import (
    ActuatorStateDto,
    ActuatorTransitionRequestDto,
    DeviceDto,
)
from src.application.devices.errors import ActuatorNotFoundError
from src.application.devices.family_service import DeviceFamilyService
from src.application.devices.mappers import device_to_dto
from src.application.locations.dto import ZoneAssignmentRequestDto
from src.application.locations.errors import DeviceNotFoundError, ZoneNotFoundError
from src.application.locations.zone_assignment_service import ZoneAssignmentService
from src.application.readings.device_handler import DeviceReadingHandler
from src.application.readings.dto import (
    DeviceReadingRequestDto,
    DeviceSamplingDto,
    ReadingDto,
    SamplingSettingsDto,
    SamplingSettingsRequestDto,
)
from src.application.readings.errors import (
    ReadingDeviceNotFoundError,
    ReadingValidationError,
)
from src.application.readings.service import ReadingIngest
from src.domain.actuators.state import IllegalTransitionError
from src.domain.devices.family_factory import UnknownDeviceFamilyError
from src.infrastructure.adapters.sensors.errors import SensorAdapterError
from src.infrastructure.db import get_session
from src.infrastructure.persistence.actuator_state_repository import (
    SqlAlchemyActuatorStateRepository,
)
from src.infrastructure.persistence.device_repository import SqlAlchemyDeviceRepository
from src.infrastructure.persistence.location_repository import SqlAlchemyZoneAssignmentRepository
from src.interfaces.api.event_dependencies import event_bus
from src.interfaces.api.mqtt_dependencies import publish_mqtt_sampling_config
from src.interfaces.api.reading_dependencies import (
    build_device_reading_handler,
    build_reading_ingest,
)

router = APIRouter(prefix="/api/devices", tags=["devices"])
logger = logging.getLogger(__name__)


def get_device_service(session: Session = Depends(get_session)) -> DeviceFamilyService:
    return DeviceFamilyService(SqlAlchemyDeviceRepository(session))


def get_assignment_service(session: Session = Depends(get_session)) -> ZoneAssignmentService:
    return ZoneAssignmentService(SqlAlchemyZoneAssignmentRepository(session))


def get_reading_ingest(session: Session = Depends(get_session)) -> ReadingIngest:
    return build_reading_ingest(session)


def get_device_reading_handler(
    session: Session = Depends(get_session),
) -> DeviceReadingHandler:
    return build_device_reading_handler(session)


def get_actuator_state_service(
    session: Session = Depends(get_session),
) -> ActuatorStateService:
    return ActuatorStateService(
        SqlAlchemyActuatorStateRepository(session),
        event_bus,
    )


@router.get("", response_model=list[DeviceDto])
def list_devices(
    family: str | None = None,
    role: Literal["sensor", "actuator"] | None = None,
    service: DeviceFamilyService = Depends(get_device_service),
) -> list[DeviceDto]:
    return [device_to_dto(device) for device in service.list_devices(family, role)]


@router.post(
    "/provision",
    response_model=list[DeviceDto],
    status_code=status.HTTP_201_CREATED,
)
def provision_device_family(
    family: str = Query(min_length=1, examples=["simulation"]),
    service: DeviceFamilyService = Depends(get_device_service),
) -> list[DeviceDto]:
    try:
        devices = service.provision_family(family)
    except UnknownDeviceFamilyError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return [device_to_dto(device) for device in devices]


@router.get("/{device_id}/sampling", response_model=DeviceSamplingDto)
def get_device_sampling(
    device_id: UUID,
    ingest: ReadingIngest = Depends(get_reading_ingest),
) -> DeviceSamplingDto:
    try:
        settings = ingest.get_sampling(device_id)
    except ReadingDeviceNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return DeviceSamplingDto(
        sampling_interval_seconds=settings.sampling_interval_seconds,
        tracking_enabled=settings.tracking_enabled,
    )


@router.post(
    "/{device_id}/readings",
    response_model=ReadingDto,
    status_code=status.HTTP_201_CREATED,
)
def receive_device_reading(
    device_id: UUID,
    request: DeviceReadingRequestDto,
    handler: DeviceReadingHandler = Depends(get_device_reading_handler),
) -> ReadingDto:
    try:
        return handler.receive(device_id, request.model_dump(), source="http")
    except ReadingDeviceNotFoundError as error:
        logger.warning("Dropping HTTP reading for unknown device %s", device_id)
        raise HTTPException(status_code=404, detail=str(error)) from error
    except (ReadingValidationError, SensorAdapterError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/{device_id}/transition", response_model=ActuatorStateDto)
def transition_actuator(
    device_id: UUID,
    request: ActuatorTransitionRequestDto,
    service: ActuatorStateService = Depends(get_actuator_state_service),
) -> ActuatorStateDto:
    try:
        return service.transition(device_id, request.target)
    except ActuatorNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except IllegalTransitionError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.patch("/{device_id}/zone", response_model=DeviceDto)
def assign_device_to_zone(
    device_id: UUID,
    request: ZoneAssignmentRequestDto,
    service: ZoneAssignmentService = Depends(get_assignment_service),
) -> DeviceDto:
    try:
        return service.assign(device_id, request.zone_id)
    except (DeviceNotFoundError, ZoneNotFoundError) as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.patch("/{device_id}/sampling", response_model=SamplingSettingsDto)
def update_device_sampling(
    device_id: UUID,
    request: SamplingSettingsRequestDto,
    ingest: ReadingIngest = Depends(get_reading_ingest),
) -> SamplingSettingsDto:
    try:
        device = ingest.get_device(device_id)
        settings = ingest.update_sampling(
            device_id,
            request.sampling_interval_seconds,
            request.tracking_enabled,
        )
        if device.default_config.get("protocol") == "mqtt":
            publish_mqtt_sampling_config(
                device_id,
                settings.sampling_interval_seconds,
                settings.tracking_enabled,
            )
        return settings
    except ReadingDeviceNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ReadingValidationError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
