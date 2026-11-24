from src.application.alerts.subscribers import (
    AlertPersistenceSubscriber,
    MoistureThresholdSubscriber,
)
from src.domain.events.bus import EventBus
from src.domain.events.events import (
    ActuatorStateChanged,
    CommandFailed,
    ReadingCreated,
    ThresholdCrossed,
)
from src.infrastructure.db import SessionLocal
from src.infrastructure.persistence.alert_repository import SqlAlchemyAlertRepository

event_bus = EventBus()
alert_repository = SqlAlchemyAlertRepository(SessionLocal)

moisture_threshold_subscriber = MoistureThresholdSubscriber(
    event_bus,
    alert_repository,
)
alert_persistence_subscriber = AlertPersistenceSubscriber(alert_repository)

event_bus.subscribe(ReadingCreated, moisture_threshold_subscriber.on_reading)
event_bus.subscribe(ThresholdCrossed, alert_persistence_subscriber.on_threshold)
event_bus.subscribe(CommandFailed, alert_persistence_subscriber.on_command)
event_bus.subscribe(ActuatorStateChanged, alert_persistence_subscriber.on_state)
