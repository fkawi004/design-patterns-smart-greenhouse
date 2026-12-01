import { useEffect, useMemo, useState } from "react";
import {
  fetchAlerts,
  fetchLocationConfig,
  fetchLocations,
  type AlertDto,
  type LocationConfigDto,
} from "../../services/api";
import {
  subscribeRealtime,
  subscribeRealtimeStatus,
  type RealtimeStatus,
} from "../../services/realtime";

const severityClasses: Record<string, string> = {
  info: "bg-cyan-300/10 text-cyan-200",
  warning: "bg-amber-300/10 text-amber-200",
  critical: "bg-rose-400/10 text-rose-300",
};

function shortId(value: string | null) {
  return value ? `${value.slice(0, 8)}…` : "Unassigned";
}

function messageFrom(error: unknown) {
  return error instanceof Error ? error.message : "Alerts could not be loaded.";
}

function alertFromPayload(payload: unknown): AlertDto | null {
  if (!payload || typeof payload !== "object") return null;
  const alert = payload as Partial<AlertDto>;
  if (
    typeof alert.id !== "string"
    || typeof alert.message !== "string"
    || typeof alert.severity !== "string"
    || typeof alert.event_type !== "string"
    || typeof alert.status !== "string"
    || typeof alert.created_at !== "string"
  ) {
    return null;
  }
  return alert as AlertDto;
}

export default function EventFeed() {
  const [alerts, setAlerts] = useState<AlertDto[]>([]);
  const [locationConfigs, setLocationConfigs] = useState<LocationConfigDto[]>([]);
  const [locationId, setLocationId] = useState("");
  const [zoneId, setZoneId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [realtimeStatus, setRealtimeStatus] = useState<RealtimeStatus>("connecting");

  useEffect(() => subscribeRealtimeStatus(setRealtimeStatus), []);

  useEffect(
    () => subscribeRealtime((event) => {
      if (event.type !== "alert.created") return;
      const alert = alertFromPayload(event.payload);
      if (!alert || alert.status !== "active") return;
      if (locationId && alert.location_id !== locationId) return;
      if (zoneId && alert.zone_id !== zoneId) return;
      setAlerts((current) => [alert, ...current.filter((item) => item.id !== alert.id)].slice(0, 50));
    }),
    [locationId, zoneId],
  );

  const selectedLocation = useMemo(
    () => locationConfigs.find((config) => config.location.id === locationId),
    [locationConfigs, locationId],
  );

  useEffect(() => {
    let active = true;
    async function loadFilters() {
      try {
        const locations = await fetchLocations();
        const configs = await Promise.all(
          locations.map((location) => fetchLocationConfig(location.id)),
        );
        if (active) setLocationConfigs(configs);
      } catch (problem) {
        if (active) setError(messageFrom(problem));
      }
    }
    void loadFilters();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function refresh() {
      try {
        const nextAlerts = await fetchAlerts(
          {
            locationId: locationId || undefined,
            zoneId: zoneId || undefined,
            limit: 50,
          },
          controller.signal,
        );
        if (active) {
          setAlerts(nextAlerts);
          setError(null);
        }
      } catch (problem) {
        if (problem instanceof DOMException && problem.name === "AbortError") return;
        if (active) setError(messageFrom(problem));
      } finally {
        if (active) setLoading(false);
      }
    }

    setLoading(true);
    void refresh();
    const pollId = realtimeStatus === "connected"
      ? null
      : window.setInterval(() => void refresh(), 5_000);
    return () => {
      active = false;
      controller.abort();
      if (pollId !== null) window.clearInterval(pollId);
    };
  }, [locationId, realtimeStatus, zoneId]);

  return (
    <article
      id="events"
      className="rounded-2xl border border-amber-300/20 bg-slate-900/70 p-6 shadow-xl shadow-black/10 sm:col-span-2 xl:col-span-3"
    >
      <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-amber-200">
            Observer
          </p>
          <h3 className="mt-2 text-xl font-semibold text-slate-100">Event feed</h3>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-400">
            Persisted alerts arrive live while WebSocket is connected, with polling as a fallback.
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-xs text-slate-400">
            Location
            <select
              value={locationId}
              onChange={(event) => {
                setLocationId(event.target.value);
                setZoneId("");
              }}
              className="mt-1 w-full min-w-48 rounded-lg border border-white/10 bg-slate-950 px-3 py-2 text-sm text-white"
            >
              <option value="">All locations</option>
              {locationConfigs.map((config) => (
                <option key={config.location.id} value={config.location.id}>
                  {config.location.name}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-slate-400">
            Zone
            <select
              value={zoneId}
              disabled={!selectedLocation}
              onChange={(event) => setZoneId(event.target.value)}
              className="mt-1 w-full min-w-48 rounded-lg border border-white/10 bg-slate-950 px-3 py-2 text-sm text-white disabled:opacity-50"
            >
              <option value="">All zones</option>
              {selectedLocation?.zones.map((zone) => (
                <option key={zone.id} value={zone.id}>
                  {zone.name}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {error && <p className="mt-5 text-sm text-rose-300">{error}</p>}
      {loading && <p className="mt-6 text-sm text-slate-400">Loading alerts...</p>}
      {!loading && !error && alerts.length === 0 && (
        <p className="mt-6 text-sm text-slate-500">No active alerts match these filters.</p>
      )}
      {!loading && alerts.length > 0 && (
        <ul className="mt-6 grid gap-3 lg:grid-cols-2">
          {alerts.map((alert) => (
            <li key={alert.id} className="rounded-xl border border-white/10 bg-slate-950/60 p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-medium text-slate-100">{alert.message}</p>
                  <p className="mt-1 text-xs text-slate-500">{alert.event_type}</p>
                </div>
                <span
                  className={`rounded-full px-2 py-1 text-xs font-medium ${severityClasses[alert.severity]}`}
                >
                  {alert.severity}
                </span>
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-2 text-xs text-slate-400">
                <div>
                  <dt>Device</dt>
                  <dd className="mt-1 font-mono text-slate-200">{shortId(alert.device_id)}</dd>
                </div>
                <div>
                  <dt>Location / zone</dt>
                  <dd className="mt-1 font-mono text-slate-200">
                    {shortId(alert.location_id)} / {shortId(alert.zone_id)}
                  </dd>
                </div>
              </dl>
              <p className="mt-3 text-xs text-slate-500">
                {new Date(alert.created_at).toLocaleString()}
              </p>
            </li>
          ))}
        </ul>
      )}
    </article>
  );
}
