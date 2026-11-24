export interface RealtimeEvent {
  type: string;
  payload: unknown;
}

export function subscribeRealtime(
  listener: (event: RealtimeEvent) => void,
): () => void {
  // Phase 12 replaces this no-op with the dashboard WebSocket subscription.
  void listener;
  return () => undefined;
}
