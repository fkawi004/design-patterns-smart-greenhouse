import { API_BASE_URL } from "./api";

export interface RealtimeEvent {
  type: string;
  payload: unknown;
}

export type RealtimeStatus = "connected" | "connecting" | "down";

const eventListeners = new Set<(event: RealtimeEvent) => void>();
const statusListeners = new Set<(status: RealtimeStatus) => void>();

let socket: WebSocket | null = null;
let reconnectTimer: number | null = null;
let reconnectDelay = 1_000;
let currentStatus: RealtimeStatus = "down";

function websocketUrl(): string {
  const url = new URL(API_BASE_URL);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  const basePath = url.pathname.replace(/\/$/, "");
  url.pathname = basePath.endsWith("/api") ? `${basePath}/ws` : `${basePath}/api/ws`;
  url.search = "";
  url.hash = "";
  return url.toString();
}

function hasSubscribers(): boolean {
  return eventListeners.size > 0 || statusListeners.size > 0;
}

function updateStatus(status: RealtimeStatus): void {
  currentStatus = status;
  statusListeners.forEach((listener) => listener(status));
}

function scheduleReconnect(): void {
  if (!hasSubscribers() || reconnectTimer !== null) return;
  reconnectTimer = window.setTimeout(() => {
    reconnectTimer = null;
    connect();
  }, reconnectDelay);
  reconnectDelay = Math.min(reconnectDelay * 2, 5_000);
}

function connect(): void {
  if (
    !hasSubscribers()
    || socket?.readyState === WebSocket.OPEN
    || socket?.readyState === WebSocket.CONNECTING
  ) {
    return;
  }
  updateStatus("connecting");
  socket = new WebSocket(websocketUrl());
  socket.onopen = () => {
    reconnectDelay = 1_000;
    updateStatus("connected");
  };
  socket.onmessage = (message) => {
    try {
      const event = JSON.parse(String(message.data)) as RealtimeEvent;
      if (typeof event.type === "string" && "payload" in event) {
        eventListeners.forEach((listener) => listener(event));
      }
    } catch {
      // Ignore malformed dashboard frames and keep the socket alive.
    }
  };
  socket.onerror = () => socket?.close();
  socket.onclose = () => {
    socket = null;
    updateStatus("down");
    scheduleReconnect();
  };
}

function stopWhenUnused(): void {
  if (hasSubscribers()) return;
  if (reconnectTimer !== null) {
    window.clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
  const activeSocket = socket;
  socket = null;
  activeSocket?.close(1000, "No dashboard subscribers");
  currentStatus = "down";
}

export function subscribeRealtime(
  listener: (event: RealtimeEvent) => void,
): () => void {
  eventListeners.add(listener);
  connect();
  return () => {
    eventListeners.delete(listener);
    stopWhenUnused();
  };
}

export function subscribeRealtimeStatus(
  listener: (status: RealtimeStatus) => void,
): () => void {
  statusListeners.add(listener);
  listener(currentStatus);
  connect();
  return () => {
    statusListeners.delete(listener);
    stopWhenUnused();
  };
}
