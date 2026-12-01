from sqlalchemy.orm import Session

from src.application.readings.device_handler import DeviceReadingHandler
from src.application.readings.service import ReadingIngest
from src.infrastructure.adapters.sensors.mqtt import MqttSensorAdapter
from src.infrastructure.adapters.sensors.selector import SensorAdapterSelector
from src.infrastructure.persistence.reading_repository import SqlAlchemyReadingRepository
from src.interfaces.api.event_dependencies import event_bus


def build_reading_ingest(session: Session) -> ReadingIngest:
    return ReadingIngest(
        SqlAlchemyReadingRepository(session),
        SensorAdapterSelector(),
        event_bus,
    )


def build_device_reading_handler(session: Session) -> DeviceReadingHandler:
    repository = SqlAlchemyReadingRepository(session)
    ingest = ReadingIngest(repository, SensorAdapterSelector(), event_bus)
    return DeviceReadingHandler(repository, MqttSensorAdapter(), ingest)
