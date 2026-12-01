export interface HealthResponse {
  status: string;
  db: "ok" | "fail";
}

export interface SensorDto {
  id: string;
  device_type: string;
  display_name: string;
  default_config: Record<string, unknown>;
  sampling_interval_seconds: number;
  tracking_enabled: boolean;
}

export interface ReadingDto {
  device_id: string;
  value: number;
  unit: string;
  source: "simulation" | "http" | "mqtt" | "vendor";
  recorded_at: string;
}

export interface SamplingSettingsDto {
  device_id: string;
  sampling_interval_seconds: number;
  tracking_enabled: boolean;
}

export interface DeviceSamplingDto {
  sampling_interval_seconds: number;
  tracking_enabled: boolean;
}

export interface DeviceReadingRequest {
  value: number;
  unit: string;
}

export interface CreateSensorRequest {
  type: "moisture" | "light";
  display_name: string | null;
}

export type DeviceFamily = "simulation" | "edge";
export type DeviceRole = "sensor" | "actuator";
export type ActuatorState = "off" | "idle" | "running" | "error" | "maintenance";

export interface DeviceDto {
  id: string;
  device_type: string;
  role: DeviceRole;
  device_family: DeviceFamily;
  display_name: string;
  default_config: Record<string, unknown>;
  zone_id: string | null;
  location_id: string | null;
  sampling_interval_seconds: number;
  tracking_enabled: boolean;
  state: ActuatorState | null;
  allowed_commands: string[];
}

export interface ActuatorStateDto {
  device_id: string;
  state: ActuatorState;
  allowed_commands: string[];
}

export interface ActuatorExecutionDto {
  id: string;
  device_id: string;
  success: boolean;
  policy_applied: string[];
  message: string | null;
  created_at: string;
}

export type CommandType = "start_pump" | "stop_pump" | "set_light_level";
export type CommandStatus = "success" | "failed" | "rejected";

export interface CommandLogDto {
  id: string;
  command_type: CommandType;
  device_id: string;
  payload: Record<string, unknown>;
  status: CommandStatus;
  error_message: string | null;
  created_at: string;
}

export type AlertSeverity = "info" | "warning" | "critical";
export type AlertStatus = "active" | "resolved";

export interface AlertDto {
  id: string;
  location_id: string | null;
  zone_id: string | null;
  device_id: string | null;
  severity: AlertSeverity;
  message: string;
  event_type: string;
  status: AlertStatus;
  created_at: string;
}

export interface AlertFilters {
  status?: AlertStatus | "all";
  locationId?: string;
  zoneId?: string;
  since?: string;
  limit?: number;
}

export interface ZoneWriteDto {
  name: string;
  moisture_threshold_low: number;
  moisture_threshold_high: number;
  schedule: Record<string, unknown>;
}

export interface ZoneDto extends ZoneWriteDto {
  id: string;
  location_id: string;
}

export interface LocationSummaryDto {
  id: string;
  name: string;
}

export interface LocationConfigDto {
  location: LocationSummaryDto;
  zones: ZoneDto[];
}

export type AutomationStrategyKey = "conservative" | "aggressive";

export interface StrategySelectionDto {
  location_id: string;
  strategy_key: AutomationStrategyKey;
}

export interface RecommendationDto extends StrategySelectionDto {
  action: "irrigate" | "wait";
  reason: string;
}

export interface OverviewDeviceDto {
  id: string;
  device_type: string;
  role: DeviceRole;
  display_name: string;
}

export interface LatestReadingSummaryDto {
  device_id: string;
  value: number;
  unit: string;
  recorded_at: string;
  tracking_enabled: boolean;
  sampling_interval_seconds: number;
}

export interface OverviewZoneDto {
  id: string;
  name: string;
  moisture_threshold_low: number;
  moisture_threshold_high: number;
  devices: OverviewDeviceDto[];
  latest_readings: LatestReadingSummaryDto[];
}

export interface LocationOverviewDto {
  location: LocationSummaryDto;
  device_counts: { sensor: number; actuator: number };
  zones: OverviewZoneDto[];
  strategy_key: string | null;
  last_recommendation: { action: string; reason: string } | null;
}

export interface BuildLocationConfigRequestDto {
  location_name: string;
  zones: ZoneWriteDto[];
}

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function errorDetail(response: Response, fallback: string): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: string };
    return body.detail ?? fallback;
  } catch {
    return fallback;
  }
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`, { signal });
  if (!response.ok) {
    throw new Error(`Health request failed with status ${response.status}`);
  }
  return response.json() as Promise<HealthResponse>;
}

export async function fetchSensors(signal?: AbortSignal): Promise<SensorDto[]> {
  const response = await fetch(`${API_BASE_URL}/api/sensors`, { signal });
  if (!response.ok) {
    throw new Error(`Sensor request failed with status ${response.status}`);
  }
  return response.json() as Promise<SensorDto[]>;
}

export async function createSensor(request: CreateSensorRequest): Promise<SensorDto> {
  const response = await fetch(`${API_BASE_URL}/api/sensors`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!response.ok) {
    throw new Error(`Sensor creation failed with status ${response.status}`);
  }
  return response.json() as Promise<SensorDto>;
}

export async function readSensor(sensorId: string): Promise<ReadingDto> {
  const response = await fetch(`${API_BASE_URL}/api/sensors/${sensorId}/read`, {
    method: "POST",
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Sensor could not be read."));
  return response.json() as Promise<ReadingDto>;
}

export async function fetchSensorReadings(
  sensorId: string,
  limit = 20,
  signal?: AbortSignal,
): Promise<ReadingDto[]> {
  const query = new URLSearchParams({ limit: String(limit) });
  const response = await fetch(`${API_BASE_URL}/api/sensors/${sensorId}/readings?${query}`, {
    signal,
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Readings could not be loaded."));
  return response.json() as Promise<ReadingDto[]>;
}

export async function updateDeviceSampling(
  deviceId: string,
  samplingIntervalSeconds: number,
  trackingEnabled: boolean,
): Promise<SamplingSettingsDto> {
  const response = await fetch(`${API_BASE_URL}/api/devices/${deviceId}/sampling`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sampling_interval_seconds: samplingIntervalSeconds,
      tracking_enabled: trackingEnabled,
    }),
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Sampling settings failed."));
  return response.json() as Promise<SamplingSettingsDto>;
}

export async function fetchDeviceSampling(
  deviceId: string,
  signal?: AbortSignal,
): Promise<DeviceSamplingDto> {
  const response = await fetch(`${API_BASE_URL}/api/devices/${deviceId}/sampling`, { signal });
  if (!response.ok) throw new Error(await errorDetail(response, "Sampling settings failed."));
  return response.json() as Promise<DeviceSamplingDto>;
}

export async function postDeviceReading(
  deviceId: string,
  reading: DeviceReadingRequest,
): Promise<ReadingDto> {
  const response = await fetch(`${API_BASE_URL}/api/devices/${deviceId}/readings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(reading),
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Reading could not be stored."));
  return response.json() as Promise<ReadingDto>;
}

export async function fetchDevices(
  family?: DeviceFamily,
  role?: DeviceRole,
  signal?: AbortSignal,
): Promise<DeviceDto[]> {
  const query = new URLSearchParams();
  if (family) query.set("family", family);
  if (role) query.set("role", role);
  const suffix = query.size > 0 ? `?${query.toString()}` : "";
  const response = await fetch(`${API_BASE_URL}/api/devices${suffix}`, { signal });
  if (!response.ok) {
    throw new Error(`Device request failed with status ${response.status}`);
  }
  return response.json() as Promise<DeviceDto[]>;
}

export async function provisionDeviceFamily(family: DeviceFamily): Promise<DeviceDto[]> {
  const query = new URLSearchParams({ family });
  const response = await fetch(`${API_BASE_URL}/api/devices/provision?${query.toString()}`, {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error(`Device provisioning failed with status ${response.status}`);
  }
  return response.json() as Promise<DeviceDto[]>;
}

export async function transitionActuator(
  deviceId: string,
  target: ActuatorState,
): Promise<ActuatorStateDto> {
  const response = await fetch(`${API_BASE_URL}/api/devices/${deviceId}/transition`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ target }),
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Transition was rejected."));
  return response.json() as Promise<ActuatorStateDto>;
}

export async function fetchActuatorExecutions(
  limit = 20,
  signal?: AbortSignal,
): Promise<ActuatorExecutionDto[]> {
  const query = new URLSearchParams({ limit: String(limit) });
  const response = await fetch(`${API_BASE_URL}/api/actuators/executions?${query}`, { signal });
  if (!response.ok) throw new Error(await errorDetail(response, "Executions could not be loaded."));
  return response.json() as Promise<ActuatorExecutionDto[]>;
}

export async function executeCommand(
  commandType: CommandType,
  deviceId: string,
  payload: Record<string, unknown> = {},
): Promise<CommandLogDto> {
  const response = await fetch(`${API_BASE_URL}/api/commands`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command_type: commandType, device_id: deviceId, payload }),
  });
  if (response.ok || response.status === 409) {
    return response.json() as Promise<CommandLogDto>;
  }
  throw new Error(await errorDetail(response, "Actuator command could not be executed."));
}

export async function fetchCommandHistory(
  limit = 50,
  signal?: AbortSignal,
): Promise<CommandLogDto[]> {
  const query = new URLSearchParams({ limit: String(limit) });
  const response = await fetch(`${API_BASE_URL}/api/commands?${query}`, { signal });
  if (!response.ok) throw new Error(await errorDetail(response, "Command history could not be loaded."));
  return response.json() as Promise<CommandLogDto[]>;
}

export async function fetchAlerts(
  filters: AlertFilters = {},
  signal?: AbortSignal,
): Promise<AlertDto[]> {
  const query = new URLSearchParams({
    status: filters.status ?? "active",
    limit: String(filters.limit ?? 50),
  });
  if (filters.locationId) query.set("location_id", filters.locationId);
  if (filters.zoneId) query.set("zone_id", filters.zoneId);
  if (filters.since) query.set("since", filters.since);
  const response = await fetch(`${API_BASE_URL}/api/alerts?${query}`, { signal });
  if (!response.ok) throw new Error(await errorDetail(response, "Alerts could not be loaded."));
  return response.json() as Promise<AlertDto[]>;
}

export async function fetchLocations(signal?: AbortSignal): Promise<LocationSummaryDto[]> {
  const response = await fetch(`${API_BASE_URL}/api/locations`, { signal });
  if (!response.ok) throw new Error(await errorDetail(response, "Locations could not be loaded."));
  return response.json() as Promise<LocationSummaryDto[]>;
}

export async function fetchLocationStrategy(
  locationId: string,
  signal?: AbortSignal,
): Promise<StrategySelectionDto> {
  const response = await fetch(`${API_BASE_URL}/api/locations/${locationId}/automation`, { signal });
  if (!response.ok) throw new Error(await errorDetail(response, "Strategy could not be loaded."));
  return response.json() as Promise<StrategySelectionDto>;
}

export async function fetchLocationOverview(
  locationId: string,
  signal?: AbortSignal,
): Promise<LocationOverviewDto> {
  const response = await fetch(`${API_BASE_URL}/api/locations/${locationId}/overview`, { signal });
  if (!response.ok) throw new Error(await errorDetail(response, "Overview could not be loaded."));
  return response.json() as Promise<LocationOverviewDto>;
}

export async function saveLocationStrategy(
  locationId: string,
  strategyKey: AutomationStrategyKey,
): Promise<StrategySelectionDto> {
  const response = await fetch(`${API_BASE_URL}/api/locations/${locationId}/automation`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ strategy_key: strategyKey }),
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Strategy could not be saved."));
  return response.json() as Promise<StrategySelectionDto>;
}

export async function evaluateLocationAutomation(
  locationId: string,
): Promise<RecommendationDto> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/automation/evaluate`,
    { method: "POST" },
  );
  if (!response.ok) throw new Error(await errorDetail(response, "Automation could not be evaluated."));
  return response.json() as Promise<RecommendationDto>;
}

export async function fetchLocationConfig(
  locationId: string,
  signal?: AbortSignal,
): Promise<LocationConfigDto> {
  const response = await fetch(`${API_BASE_URL}/api/locations/${locationId}/config`, { signal });
  if (!response.ok) throw new Error(await errorDetail(response, "Location could not be loaded."));
  return response.json() as Promise<LocationConfigDto>;
}

export async function createLocationConfig(
  request: BuildLocationConfigRequestDto,
): Promise<LocationConfigDto> {
  const response = await fetch(`${API_BASE_URL}/api/locations/config`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Location could not be created."));
  return response.json() as Promise<LocationConfigDto>;
}

export async function deleteLocation(locationId: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/locations/${locationId}`, {
    method: "DELETE",
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Location could not be deleted."));
}

export async function addZone(locationId: string, zone: ZoneWriteDto): Promise<ZoneDto> {
  const response = await fetch(`${API_BASE_URL}/api/locations/${locationId}/zones`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(zone),
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Zone could not be added."));
  return response.json() as Promise<ZoneDto>;
}

export async function updateZone(
  locationId: string,
  zoneId: string,
  zone: ZoneWriteDto,
): Promise<ZoneDto> {
  const response = await fetch(`${API_BASE_URL}/api/locations/${locationId}/zones/${zoneId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(zone),
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Zone could not be updated."));
  return response.json() as Promise<ZoneDto>;
}

export async function deleteZone(locationId: string, zoneId: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/locations/${locationId}/zones/${zoneId}`, {
    method: "DELETE",
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Zone could not be deleted."));
}

export async function assignDeviceToZone(
  deviceId: string,
  zoneId: string | null,
): Promise<DeviceDto> {
  const response = await fetch(`${API_BASE_URL}/api/devices/${deviceId}/zone`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ zone_id: zoneId }),
  });
  if (!response.ok) throw new Error(await errorDetail(response, "Device could not be assigned."));
  return response.json() as Promise<DeviceDto>;
}

export async function fetchZoneDevices(
  locationId: string,
  zoneId: string,
  signal?: AbortSignal,
): Promise<DeviceDto[]> {
  const response = await fetch(
    `${API_BASE_URL}/api/locations/${locationId}/zones/${zoneId}/devices`,
    { signal },
  );
  if (!response.ok) throw new Error(await errorDetail(response, "Zone devices could not be loaded."));
  return response.json() as Promise<DeviceDto[]>;
}
