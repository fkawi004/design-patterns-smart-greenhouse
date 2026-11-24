import DeviceList from "../components/devices/DeviceList";
import CommandPanel from "../components/commands/CommandPanel";
import EventFeed from "../components/alerts/EventFeed";
import LocationConfigWizard from "../components/config/LocationConfigWizard";
import OverviewPanel from "../components/overview/OverviewPanel";
import SensorList from "../features/sensors/SensorList";
import StrategyPanel from "../features/automation/StrategyPanel";
import ExecutionLog from "../features/actuators/ExecutionLog";

export default function DashboardPage() {
  return (
    <section aria-labelledby="dashboard-title">
      <p className="text-sm font-medium text-cyan-300">Phase 11 · Observer</p>
      <h2 id="dashboard-title" className="mt-2 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
        Greenhouse dashboard
      </h2>
      <p className="mt-3 max-w-2xl text-slate-400">
        The three-tier foundation is running. Each section is ready for behaviour introduced in later design-pattern phases.
      </p>

      <div className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <OverviewPanel />
        <DeviceList />
        <CommandPanel />
        <ExecutionLog />
        <LocationConfigWizard />
        <SensorList />
        <StrategyPanel />
        <EventFeed />
      </div>
    </section>
  );
}
