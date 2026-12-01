# Phase 12 implementation notes

Phase 12 completes the required course track. It is an API and realtime hardening phase rather than a new GoF pattern.

The dashboard uses `WS /api/ws` as a browser-only channel. A subscriber on the existing Phase 11 `EventBus` forwards `reading.created`, `alert.created`, and `actuator.state_changed`. Sensor cards and the location overview update from reading frames, while the alert feed updates from alert frames. REST polling remains available only as a fallback while the socket is down.

External device readings still enter through the Phase 5 translator and `ReadingIngest`. HTTP devices use `GET /api/devices/{id}/sampling` and `POST /api/devices/{id}/readings`. MQTT devices optionally publish to `greenhouse/devices/{id}/reading`, and retained sampling configuration uses `greenhouse/devices/{id}/config`. Mosquitto is a Compose profile and is not required for the simulation demo.

The hardening migration adds indexes for tracked-device selection and time-ordered alert queries. It also creates idempotent demo data with a tracked simulation sensor on a five-second interval. Existing foreign keys keep their documented `CASCADE` or `SET NULL` delete policies.

The official Phase 12 folder did not provide a `questions.md` template, so no replacement question file was created.
