from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ReadingDto(BaseModel):
    device_id: UUID
    value: float
    unit: str
    source: str
    recorded_at: datetime


class SamplingSettingsRequestDto(BaseModel):
    sampling_interval_seconds: int
    tracking_enabled: bool


class SamplingSettingsDto(BaseModel):
    device_id: UUID
    sampling_interval_seconds: int
    tracking_enabled: bool


class DeviceSamplingDto(BaseModel):
    sampling_interval_seconds: int
    tracking_enabled: bool


class DeviceReadingRequestDto(BaseModel):
    value: float
    unit: str
