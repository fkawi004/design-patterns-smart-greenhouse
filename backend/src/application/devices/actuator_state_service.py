from typing import Protocol
from uuid import UUID

from src.application.devices.dto import ActuatorStateDto
from src.application.devices.errors import ActuatorNotFoundError
from src.domain.actuators.context import ActuatorContext
from src.domain.actuators.state import ActuatorStateSnapshot
from src.domain.events.bus import EventBus
from src.domain.events.events import ActuatorStateChanged


class ActuatorStateRepository(Protocol):
    def get_snapshot(self, device_id: UUID) -> ActuatorStateSnapshot | None: ...

    def save_state(self, device_id: UUID, state: str) -> None: ...


class ActuatorStateService:
    def __init__(
        self,
        repository: ActuatorStateRepository,
        event_bus: EventBus | None = None,
    ) -> None:
        self.repository = repository
        self.event_bus = event_bus or EventBus()

    def transition(self, device_id: UUID, target: str) -> ActuatorStateDto:
        snapshot = self.repository.get_snapshot(device_id)
        if snapshot is None:
            raise ActuatorNotFoundError("Actuator was not found.")

        context = ActuatorContext(snapshot.state)
        context.transition(target)
        self.repository.save_state(device_id, context.state)
        self.event_bus.publish(
            ActuatorStateChanged(
                device_id=device_id,
                location_id=snapshot.location_id,
                zone_id=snapshot.zone_id,
                state=context.state,
            )
        )
        return ActuatorStateDto(
            device_id=device_id,
            state=context.state,
            allowed_commands=context.allowed_commands,
        )
