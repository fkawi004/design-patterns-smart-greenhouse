import { useEffect, useState } from "react";
import {
  subscribeRealtimeStatus,
  type RealtimeStatus as Status,
} from "../services/realtime";

const styles: Record<Status, string> = {
  connected: "bg-emerald-400/10 text-emerald-300",
  connecting: "bg-amber-300/10 text-amber-200",
  down: "bg-rose-400/10 text-rose-300",
};

export default function RealtimeStatus() {
  const [status, setStatus] = useState<Status>("connecting");

  useEffect(() => subscribeRealtimeStatus(setStatus), []);

  return (
    <span className={`rounded-full px-3 py-1 text-xs font-medium ${styles[status]}`}>
      Live updates: {status}
    </span>
  );
}
