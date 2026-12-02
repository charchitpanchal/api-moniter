import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Plus,
  RefreshCw,
  TrendingUp,
  Brain,
  ShieldAlert,
  ArrowUpRight,
  GitBranch,
  Radar,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  BarChart,
  Bar,
  Cell,
} from "recharts";
import AppLayout from "../components/AppLayout";
import AddMonitorModal from "../components/AddMonitorModal";
import OnboardingWizard from "../components/OnboardingWizard";
import { CardSkeleton } from "../components/SkeletonLoader";
import { getOverviewStats } from "../api/monitoredApis";
import { getDiscoveryStats } from "../api/discovery";
import { analyzeIncident, type AiAnalysis } from "../api/incidents";
import { formatTimeAgo } from "../lib/utils";

export default function Dashboard() {
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [isOnboardingOpen, setIsOnboardingOpen] = useState(() => {
    return !localStorage.getItem("onboarding_dismissed");
  });
  const [analyzingId, setAnalyzingId] = useState<number | null>(null);
  const [selectedAnalysis, setSelectedAnalysis] = useState<AiAnalysis | null>(null);

  const { data: stats, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ["overview-stats"],
    queryFn: getOverviewStats,
    refetchInterval: 30000,
  });

  const { data: discoveryStats } = useQuery({
    queryKey: ["discovery-stats"],
    queryFn: getDiscoveryStats,
    refetchInterval: 30000,
  });

  const handleAnalyze = async (incidentId: number) => {
    setAnalyzingId(incidentId);
    try {
      const data = await analyzeIncident(incidentId);
      setSelectedAnalysis(data);
    } catch {
      alert("AI analysis is currently unavailable. Please verify API key configuration.");
    } finally {
      setAnalyzingId(null);
    }
  };

  const chartData = (stats?.recent_activity || [])
    .slice()
    .reverse()
    .map((c) => ({
      name: `#${c.id}`,
      latency: c.response_time || 0,
      success: c.success ? 1 : 0,
      time: new Date(c.checked_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    }));

  const severityData = Object.entries(stats?.severity_distribution || {}).map(([key, val]) => ({
    name: key,
    count: val,
  }));

  const SEVERITY_COLORS: Record<string, string> = {
    LOW: "#94a3b8",
    MEDIUM: "#f59e0b",
    HIGH: "#f97316",
    CRITICAL: "#ef4444",
  };

  return (
    <AppLayout onOpenAddModal={() => setIsAddModalOpen(true)}>
      {/* Top Banner & Refresh */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            System Overview
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Real-time telemetry across all configured synthetic probes
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => refetch()}
            disabled={isRefetching}
            className="flex items-center gap-2 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isRefetching ? "animate-spin text-indigo-500" : ""}`} />
            <span>{isRefetching ? "Syncing..." : "Refresh"}</span>
          </button>
          <button
            onClick={() => setIsAddModalOpen(true)}
            className="flex items-center gap-2 px-3 py-1.5 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white transition shadow-xs"
          >
            <Plus className="w-4 h-4" />
            <span>Add Monitor</span>
          </button>
        </div>
      </div>

      {/* Primary KPI Grid */}
      {isLoading ? (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <CardSkeleton />
          <CardSkeleton />
          <CardSkeleton />
          <CardSkeleton />
        </div>
      ) : (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-xs">
            <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-medium mb-2">
              <span>Overall Uptime</span>
              <Activity className="w-4 h-4 text-emerald-500" />
            </div>
            <p className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white">
              {stats?.overall_uptime ?? 100}%
            </p>
            <div className="flex items-center gap-2 text-[11px] text-slate-500 dark:text-slate-400 mt-2">
              <span className="text-emerald-500 font-semibold">{stats?.healthy_monitors || 0} healthy</span>
              <span>•</span>
              <span className="text-rose-500 font-semibold">{stats?.down_monitors || 0} down</span>
            </div>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-xs">
            <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-medium mb-2">
              <span>Average Latency</span>
              <TrendingUp className="w-4 h-4 text-indigo-500" />
            </div>
            <p className="text-2xl sm:text-3xl font-extrabold text-indigo-600 dark:text-indigo-400">
              {stats?.average_response_time ? `${stats.average_response_time} ms` : "0 ms"}
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-2">
              Across recent active probes
            </p>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-xs">
            <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-medium mb-2">
              <span>Active Incidents</span>
              <AlertTriangle className="w-4 h-4 text-amber-500" />
            </div>
            <p className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white">
              {stats?.active_incidents || 0}
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-2">
              {stats?.total_incidents || 0} total logged lifetime
            </p>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-xs">
            <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-medium mb-2">
              <span>Configured Monitors</span>
              <CheckCircle2 className="w-4 h-4 text-slate-400" />
            </div>
            <p className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white">
              {stats?.total_monitors || 0}
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-2">
              {stats?.paused_monitors || 0} paused • {stats?.pending_monitors || 0} pending
            </p>
          </div>
        </div>
      )}

      {/* Visual Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        {/* Latency Trend Line Chart */}
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Recent Latency Trend</h3>
              <p className="text-xs text-slate-400">Response time (ms) across consecutive checks</p>
            </div>
            <span className="text-xs font-mono text-indigo-500 bg-indigo-50 dark:bg-indigo-950/60 px-2.5 py-1 rounded-md font-semibold">
              Real-time
            </span>
          </div>

          <div className="h-64 w-full">
            {chartData.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-400">
                No telemetry checks recorded yet. Add a monitor to view latency.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <XAxis dataKey="time" stroke="#94a3b8" fontSize={10} tickLine={false} />
                  <YAxis stroke="#94a3b8" fontSize={10} tickLine={false} unit="ms" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      border: "1px solid #1e293b",
                      borderRadius: "8px",
                      fontSize: "12px",
                      color: "#f8fafc",
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="latency"
                    stroke="#6366f1"
                    strokeWidth={2}
                    dot={{ r: 3, fill: "#6366f1" }}
                    activeDot={{ r: 5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Severity Distribution */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-xs flex flex-col">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white mb-1">Incident Severity</h3>
          <p className="text-xs text-slate-400 mb-4">Distribution by failure severity level</p>

          <div className="h-56 w-full flex-1">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={severityData}>
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} tickLine={false} />
                <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    border: "1px solid #1e293b",
                    borderRadius: "8px",
                    fontSize: "12px",
                    color: "#f8fafc",
                  }}
                />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {severityData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={SEVERITY_COLORS[entry.name] || "#6366f1"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Incidents & Activity Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Incidents Card */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-rose-500" />
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Recent Incidents</h3>
            </div>
            <Link
              to="/incidents"
              className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1"
            >
              <span>View All</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="space-y-3">
            {(!stats?.recent_incidents || stats.recent_incidents.length === 0) ? (
              <div className="py-8 text-center text-xs text-slate-400">
                No active or past incidents recorded. All systems operational.
              </div>
            ) : (
              stats.recent_incidents.map((inc) => (
                <div
                  key={inc.id}
                  className="p-3.5 rounded-lg border border-slate-100 dark:border-slate-800/80 bg-slate-50/50 dark:bg-slate-800/30 flex items-center justify-between gap-3 text-xs"
                >
                  <div className="flex flex-col gap-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-2 py-0.5 rounded font-semibold text-[10px] ${
                          inc.severity === "CRITICAL"
                            ? "bg-rose-100 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400"
                            : "bg-amber-100 dark:bg-amber-950/60 text-amber-700 dark:text-amber-400"
                        }`}
                      >
                        {inc.severity}
                      </span>
                      <span className="font-semibold text-slate-800 dark:text-slate-200">
                        API #{inc.api_id}
                      </span>
                      <span className="text-slate-400 text-[10px]">
                        {inc.started_at ? formatTimeAgo(inc.started_at) : ""}
                      </span>
                    </div>
                    <p className="text-slate-500 dark:text-slate-400 truncate max-w-xs">
                      {inc.last_error || "Connection failure detected"}
                    </p>
                  </div>

                  <button
                    onClick={() => handleAnalyze(inc.id)}
                    disabled={analyzingId === inc.id}
                    className="shrink-0 flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-100 text-xs font-semibold transition disabled:opacity-50"
                  >
                    <Brain className="w-3.5 h-3.5" />
                    <span>{analyzingId === inc.id ? "Analyzing..." : "AI Triage"}</span>
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Recent Probe Activity */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4 text-indigo-500" />
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Recent Probes Activity</h3>
            </div>
            <Link
              to="/monitors"
              className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1"
            >
              <span>Manage Monitors</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="space-y-2">
            {(!stats?.recent_activity || stats.recent_activity.length === 0) ? (
              <div className="py-8 text-center text-xs text-slate-400">
                No health check activity recorded yet.
              </div>
            ) : (
              stats.recent_activity.slice(0, 5).map((act) => (
                <div
                  key={act.id}
                  className="flex items-center justify-between p-2.5 rounded-lg border border-slate-100 dark:border-slate-800/80 text-xs"
                >
                  <div className="flex items-center gap-2.5">
                    <span
                      className={`w-2 h-2 rounded-full ${
                        act.success ? "bg-emerald-500" : "bg-rose-500"
                      }`}
                    />
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      Monitor #{act.api_id}
                    </span>
                    <span className="font-mono text-slate-400">
                      HTTP {act.status_code || "FAIL"}
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono font-semibold text-slate-700 dark:text-slate-300">
                      {act.response_time ? `${act.response_time}ms` : "-"}
                    </span>
                    <span className="text-slate-400 text-[10px]">
                      {formatTimeAgo(act.checked_at)}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Repository Discovery & Coverage Summary */}
      <div className="mt-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-xs">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
          <div className="flex items-center gap-2">
            <GitBranch className="w-4 h-4 text-indigo-500" />
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">GitHub API Discovery & Coverage</h3>
          </div>
          <div className="flex items-center gap-3 text-xs font-semibold">
            <Link to="/repositories" className="text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1">
              <span>Repositories</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
            <Link to="/discovery" className="text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1">
              <span>API Inventory</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-100 dark:border-slate-800">
            <p className="text-[11px] text-slate-500">Connected Repositories</p>
            <p className="text-lg font-bold text-slate-900 dark:text-white mt-0.5">
              {discoveryStats?.total_repositories ?? 0}
            </p>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-100 dark:border-slate-800">
            <p className="text-[11px] text-slate-500">Discovered Endpoints</p>
            <p className="text-lg font-bold text-indigo-600 dark:text-indigo-400 mt-0.5">
              {discoveryStats?.total_discovered_endpoints ?? 0}
            </p>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-100 dark:border-slate-800">
            <p className="text-[11px] text-slate-500">Monitoring Coverage</p>
            <p className="text-lg font-bold text-emerald-600 dark:text-emerald-400 mt-0.5">
              {discoveryStats?.monitoring_coverage_percent ?? 0}%
            </p>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-100 dark:border-slate-800">
            <p className="text-[11px] text-slate-500">Needs Config / Review</p>
            <p className="text-lg font-bold text-amber-500 mt-0.5">
              {(discoveryStats?.requires_configuration_count ?? 0) + (discoveryStats?.pending_review_count ?? 0)}
            </p>
          </div>
        </div>

        {discoveryStats?.recent_changes && discoveryStats.recent_changes.length > 0 && (
          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
              <Radar className="w-3.5 h-3.5" /> Recent Endpoint Changes
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {discoveryStats.recent_changes.slice(0, 4).map((chg) => (
                <Link
                  key={chg.id}
                  to={`/discovery/${chg.endpoint_id}`}
                  className="flex items-center justify-between p-2.5 rounded-lg border border-slate-100 dark:border-slate-800 text-xs hover:bg-slate-50 dark:hover:bg-slate-800/50 transition"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-mono font-bold text-indigo-600 dark:text-indigo-400">{chg.http_method}</span>
                    <span className="font-mono text-slate-800 dark:text-slate-200 truncate">{chg.path}</span>
                  </div>
                  <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 shrink-0">
                    {chg.change_type}
                  </span>
                </Link>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* AI Analysis Modal */}
      {selectedAnalysis && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs">
          <div className="w-full max-w-xl bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
              <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
                <Brain className="w-5 h-5" />
                <h3 className="font-bold text-base text-slate-900 dark:text-white">
                  AI Root-Cause Diagnosis
                </h3>
              </div>
              <button
                onClick={() => setSelectedAnalysis(null)}
                className="text-slate-400 hover:text-slate-600 text-xs font-semibold px-2 py-1 rounded"
              >
                Close
              </button>
            </div>

            <div className="space-y-3 text-xs leading-relaxed">
              <div>
                <span className="font-bold text-slate-700 dark:text-slate-300 block mb-1">
                  Probable Cause:
                </span>
                <p className="text-slate-600 dark:text-slate-300 p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-medium">
                  {selectedAnalysis.probable_cause}
                </p>
              </div>

              <div>
                <span className="font-bold text-slate-700 dark:text-slate-300 block mb-1">
                  Summary:
                </span>
                <p className="text-slate-600 dark:text-slate-400">{selectedAnalysis.summary}</p>
              </div>

              {selectedAnalysis.evidence?.length > 0 && (
                <div>
                  <span className="font-bold text-slate-700 dark:text-slate-300 block mb-1">
                    Telemetry Evidence:
                  </span>
                  <ul className="list-disc list-inside space-y-0.5 text-slate-600 dark:text-slate-400">
                    {selectedAnalysis.evidence.map((ev, i) => (
                      <li key={i}>{ev}</li>
                    ))}
                  </ul>
                </div>
              )}

              {selectedAnalysis.recommendation?.length > 0 && (
                <div>
                  <span className="font-bold text-slate-700 dark:text-slate-300 block mb-1">
                    Recommended Remediation:
                  </span>
                  <ul className="list-decimal list-inside space-y-1 text-slate-600 dark:text-slate-300">
                    {selectedAnalysis.recommendation.map((rec, i) => (
                      <li key={i}>{rec}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Add Monitor Modal */}
      <AddMonitorModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        onSuccess={() => refetch()}
      />

      {/* 5-step Guided Onboarding Wizard for new accounts */}
      <OnboardingWizard
        isOpen={isOnboardingOpen && (stats?.total_monitors === 0)}
        onClose={() => {
          setIsOnboardingOpen(false);
          localStorage.setItem("onboarding_dismissed", "true");
        }}
        onOpenAddModal={() => setIsAddModalOpen(true)}
      />
    </AppLayout>
  );
}
