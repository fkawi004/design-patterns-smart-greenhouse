# Observer in Phase 11

## Intent

Observer lets one publisher notify several interested subscribers without importing or calling their concrete classes. The greenhouse uses one in-process `EventBus`. Application services publish plain domain events, and the bus calls every handler registered for that event class in subscription order.

The bus catches and logs an exception from one handler before continuing. This keeps a broken alert subscriber from preventing later metrics or Phase 12 WebSocket subscribers from receiving the same event.

## Events and publishers

- `ReadingIngest` publishes `ReadingCreated` after a reading is stored only when the device has tracking enabled. It includes the device, location, zone, value, unit, source, and recorded time.
- `MoistureThresholdSubscriber` publishes `ThresholdCrossed` when a tracked VWC reading is strictly below the assigned zone's low threshold.
- `CommandService` publishes `CommandFailed` after a command is accepted but fails in the decorated actuator port.
- `CommandService` and `ActuatorStateService` publish `ActuatorStateChanged` after they save a new lifecycle state.

Manual reads, the simulation sampler, and translated MQTT values all call `ReadingIngest`, so there is one reading publication rule. An unassigned device keeps both `location_id` and `zone_id` null. Publishers only know the event bus and never import the alert repository, API, or UI.

## Subscribers

`MoistureThresholdSubscriber` handles `ReadingCreated`. It ignores non-VWC readings, unassigned devices, missing zones, and values equal to or above the low threshold. A matching reading produces `ThresholdCrossed` on the same bus.

`AlertPersistenceSubscriber` stores three active alert types:

| Event | Severity | Message |
| --- | --- | --- |
| `threshold.crossed` | warning | Moisture below zone low |
| `command.failed` | warning | The command failure message |
| `state.changed` with state `error` | critical | Actuator entered error |

The subscriber ignores other state changes. The `alerts` table keeps nullable location, zone, and device foreign keys with `ON DELETE SET NULL`, so the history survives refresh and remains readable if a related record is removed.

## API and dashboard

`GET /api/alerts` returns newest alerts first. It defaults to active rows and supports status, location, zone, time, and limit filters. The dashboard `#events` panel polls this endpoint every five seconds and can filter by location and zone.

Phase 12 connects `frontend/src/services/realtime.ts` to `WS /api/ws`. The dashboard broadcaster is another subscriber on this same bus, so socket code does not duplicate reading, alert, command, or state rules.

## Observer compared with direct calls

A direct repository call would couple reading, command, and state services to alert storage. Observer keeps those publishers focused on reporting what happened. Alert persistence, future metrics, and WebSocket delivery can change independently without editing the publishers.
