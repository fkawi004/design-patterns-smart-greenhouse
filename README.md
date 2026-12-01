# Design Patterns Smart Greenhouse

A runnable three-tier course project with a FastAPI backend, PostgreSQL migrations, and a React + TypeScript dashboard. Phase 12 keeps the production REST surface under `/api`, fans Observer events out over WebSocket, and adds optional HTTP and MQTT device inputs through the existing reading pipeline.

## Prerequisites

- Docker Desktop with Docker Compose
- Git

## First-time setup

Copy the example environment file, build the containers, apply the migrations, and start the application:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose exec backend alembic upgrade head
```

The migrations create the complete schema, useful live-traffic indexes, and idempotent demo data. The seed includes `Live Demo Moisture`, a tracked simulation sensor assigned to `Demo Bench` with a five-second interval. The database data remains in a Docker volume after containers restart.

## Daily start

Start or stop the complete development stack from the repository root:

```powershell
docker compose up -d
docker compose down
```

The backend and frontend source directories are mounted into their development containers, so both servers reload when code changes.

## Phase 12 live dashboard

The required demo needs no hardware and no broker. Open the dashboard and the seeded simulation sensor changes by itself about every five seconds. The header shows `Live updates: connected` when `WS /api/ws` is up. Sensor cards and the location overview apply `reading.created` frames immediately. The alert feed applies `alert.created` frames, and both readings and alerts fall back to REST polling when the socket is down.

The WebSocket is only for dashboard browsers. Devices do not connect to it.

## Development URLs

- Dashboard: http://localhost:5173/dashboard
- API discovery: http://localhost:8000/
- Health: http://localhost:8000/health
- Scalar API reference: http://localhost:8000/scalar
- OpenAPI JSON: http://localhost:8000/openapi.json
- Sensors API: http://localhost:8000/api/sensors
- Sensor reading API: `POST /api/sensors/{id}/read` and `GET /api/sensors/{id}/readings`
- Devices API: http://localhost:8000/api/devices
- Actuator transition API: `POST /api/devices/{id}/transition`
- Actuator execution API: `GET /api/actuators/executions?limit=20`
- Command API: `POST /api/commands` and `GET /api/commands?limit=50`
- Alerts API: `GET /api/alerts?status=active&limit=50`
- Dashboard WebSocket: `ws://localhost:8000/api/ws`
- Device sampling API: `GET /api/devices/{id}/sampling`
- Device reading API: `POST /api/devices/{id}/readings`
- Locations API: http://localhost:8000/api/locations
- Automation API: `PUT /api/locations/{id}/automation` and `POST /api/locations/{id}/automation/evaluate`
- Overview API: `GET /api/locations/{id}/overview`

Swagger at `/docs` and ReDoc at `/redoc` are intentionally disabled.

## Device HTTP smoke test

The idempotent seed includes an HTTP demo sensor with ID `12000000-0000-4000-8000-000000000005`. It reads its stored settings and posts on its own clock; the backend does not poll it or push configuration to it.

```powershell
Invoke-RestMethod http://localhost:8000/api/devices/12000000-0000-4000-8000-000000000005/sampling
Invoke-RestMethod -Method Post `
  -Uri http://localhost:8000/api/devices/12000000-0000-4000-8000-000000000005/readings `
  -ContentType application/json `
  -Body '{"value":0.41,"unit":"vwc"}'
```

The POST uses the Phase 5 payload translator and `ReadingIngest`, stores `source: http`, and publishes a live frame only while tracking is enabled.

## Optional MQTT profile

Normal `docker compose up` leaves Mosquitto stopped. To test MQTT, set `MQTT_BROKER_URL=mqtt://mosquitto:1883` in `.env`, provision the edge family, then start the optional profile and backend:

```powershell
docker compose --profile mqtt up --build -d
Invoke-RestMethod -Method Post http://localhost:8000/api/devices/provision?family=edge
```

Copy the ID of an edge sensor from the response and publish a reading:

```powershell
docker compose --profile mqtt exec mosquitto mosquitto_pub `
  -h localhost `
  -t greenhouse/devices/EDGE_SENSOR_ID/reading `
  -m '{"value":0.39,"unit":"vwc"}'
```

The subscriber translates the message and calls the same `ReadingIngest` used by HTTP and simulation. The reading topic is `greenhouse/devices/{device_id}/reading`, and a tracked message appears as a `reading.created` frame on the dashboard socket. Updating sampling for an MQTT device publishes retained configuration to `greenhouse/devices/{device_id}/config` only when the broker URL is configured. Simulation remains the normal course demo.

## Checks

```powershell
docker compose exec backend ruff check .
docker compose exec backend pytest
docker compose exec backend alembic current
docker compose exec backend alembic check
docker compose exec frontend npm run lint
docker compose exec frontend npm run build
```

See [the phase order](docs/phases/README.md), [the Phase 12 implementation notes](docs/phases/phase-12/README.md), and [the Observer notes](docs/patterns/observer.md).
