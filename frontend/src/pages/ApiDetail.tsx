import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Download,
  RefreshCw,
  Play,
  Pause,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import AppLayout from "../components/AppLayout";
import { CardSkeleton } from "../components/SkeletonLoader";
import {
  getMonitoredApi,
  getMetrics,
  getChecks,
  getStatus,
  checkNow,
  toggleMonitoredApi,
  exportChecksCsv,
} from "../api/monitoredApis";

export default function ApiDetail() {
  const { id } = useParams<{ id: string }>();
  const apiId = Number(id);
  const [checking, setChecking] = useState(false);

  const queryClient = useQueryClient();

  const { data: monitor } = useQuery({
    queryKey: ["monitor", apiId],
    queryFn: () => getMonitoredApi(apiId),
    enabled: !!apiId,
  });

  const { data: metrics, isLoading: loadingMetrics } = useQuery({
    queryKey: ["metrics", apiId],
    queryFn: () => getMetrics(apiId),
    enabled: !!apiId,
    refetchInterval: 15000,
  });

  const { data: checks = [] } = useQuery({
    queryKey: ["checks", apiId],
    queryFn: () => getChecks(apiId, 100),
    enabled: !!apiId,
    refetchInterval: 15000,
  });

  const { data: statusObj } = useQuery({
    queryKey: ["status", apiId],
    queryFn: () => getStatus(apiId),
    enabled: !!apiId,
  });

  const handleCheckNow = async () => {
    setChecking(true);
    try {
      await checkNow(apiId);
      queryClient.invalidateQueries({ queryKey: ["checks", apiId] });
      queryClient.invalidateQueries({ queryKey: ["metrics", apiId] });
      queryClient.invalidateQueries({ queryKey: ["status", apiId] });
    } catch (err: any) {
      alert(err.response?.data?.detail || "Manual probe rate limit reached. Please wait a moment.");
    } finally {
      setChecking(false);
    }
  };

  const handleToggle = async () => {
    if (!monitor) return;
    await toggleMonitoredApi(apiId, !monitor.active);
    queryClient.invalidateQueries({ queryKey: ["monitor", apiId] });
  };

  const chartData = checks
    .slice()
    .reverse()
    .map((c) => ({
      time: new Date(c.checked_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      responseTime: c.response_time ?? 0,
      status: c.status_code || 0,
      success: c.success,
    }));

  return (
    <AppLayout>
      {/* Back button & Monitor Header */}
      <div className="mb-6 space-y-4">
        <Link
          to="/monitors"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 transition"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Back to All Monitors</span>
        </Link>

        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-xs">
          <div className="space-y-1">
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                {monitor?.method || "GET"}
              </span>
              <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                {monitor?.name || `Monitor #${apiId}`}
              </h2>
              {statusObj && (
                <span
                  className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${
                    statusObj.current_status === "HEALTHY"
                      ? "bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-400"
                      : statusObj.current_status === "DOWN"
                      ? "bg-rose-100 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400"
                      : "bg-slate-100 dark:bg-slate-800 text-slate-500"
                  }`}
                >
                  {statusObj.current_status}
                </span>
              )}
            </div>

            <div className="flex items-center gap-3 text-xs text-slate-500 dark:text-slate-400 font-mono">
              <span className="truncate max-w-md">{monitor?.url}</span>
              <span>•</span>
              <span>Every {monitor?.monitoring_interval}s</span>
              <span>•</span>
              <span>Timeout {monitor?.timeout}s</span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleCheckNow}
              disabled={checking}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-100 transition disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${checking ? "animate-spin text-indigo-500" : ""}`} />
              <span>{checking ? "Probing..." : "Probe Now"}</span>
            </button>

            <button
              onClick={handleToggle}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
            >
              {monitor?.active ? (
                <>
                  <Pause className="w-3.5 h-3.5 text-slate-500" />
                  <span>Pause</span>
                </>
              ) : (
                <>
                  <Play className="w-3.5 h-3.5 text-emerald-500" />
                  <span>Resume</span>
                </>
              )}
            </button>

            <button
              onClick={() => exportChecksCsv(apiId)}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
              title="Download CSV report"
            >
              <Download className="w-3.5 h-3.5 text-slate-500" />
              <span>Export CSV</span>
            </button>
          </div>
        </div>
      </div>

      {/* KPI Cards */}
      {loadingMetrics ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <CardSkeleton />
          <CardSkeleton />
          <CardSkeleton />
          <CardSkeleton />
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 shadow-xs">
            <span className="text-xs text-slate-500 dark:text-slate-400">Uptime</span>
            <p className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 mt-1">
              {metrics?.uptime_percentage ?? 100}%
            </p>
            <span className="text-[10px] text-slate-400">
              {metrics?.successful_checks || 0} passed / {metrics?.total_checks || 0} total
            </span>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 shadow-xs">
            <span className="text-xs text-slate-500 dark:text-slate-400">Average Latency</span>
            <p className="text-2xl font-bold text-indigo-600 dark:text-indigo-400 mt-1">
              {metrics?.average_response_time ? `${metrics.average_response_time} ms` : "-"}
            </p>
            <span className="text-[10px] text-slate-400">
              Min: {metrics?.min_response_time || 0}ms • Max: {metrics?.max_response_time || 0}ms
            </span>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 shadow-xs">
            <span className="text-xs text-slate-500 dark:text-slate-400">P95 / P99 Latency</span>
            <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">
              {metrics?.p95_response_time ? `${metrics.p95_response_time} ms` : "-"}
            </p>
            <span className="text-[10px] text-slate-400">
              P50: {metrics?.p50_response_time || 0}ms • P99: {metrics?.p99_response_time || 0}ms
            </span>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 shadow-xs">
            <span className="text-xs text-slate-500 dark:text-slate-400">Failure Rate</span>
            <p className="text-2xl font-bold text-rose-600 dark:text-rose-400 mt-1">
              {metrics?.error_rate ?? 0}%
            </p>
            <span className="text-[10px] text-slate-400">
              {metrics?.failed_checks || 0} failed probes
            </span>
          </div>
        </div>
      )}

      {/* Latency History Chart */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-xs mb-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Response Time Telemetry</h3>
            <p className="text-xs text-slate-400">Latency in milliseconds for recent health check probes</p>
          </div>
        </div>

        <div className="h-72 w-full">
          {chartData.length === 0 ? (
            <div className="h-full flex items-center justify-center text-xs text-slate-400">
              No check data collected for this monitor yet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.2} />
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
                  dataKey="responseTime"
                  stroke="#6366f1"
                  strokeWidth={2}
                  dot={{ r: 2.5, fill: "#6366f1" }}
                  activeDot={{ r: 5 }}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Recent Probe History Table */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-xs">
        <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">Probe History Log</h3>
          <span className="text-xs text-slate-400">{checks.length} recent checks recorded</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/75 dark:bg-slate-800/40 border-b border-slate-200 dark:border-slate-800 text-slate-500 font-semibold uppercase tracking-wider text-[10px]">
              <tr>
                <th className="py-3 px-4">Probe Time</th>
                <th className="py-3 px-4">Status Code</th>
                <th className="py-3 px-4">Latency</th>
                <th className="py-3 px-4">Result</th>
                <th className="py-3 px-4">Diagnostic Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {checks.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-slate-400 text-xs">
                    No probe records available.
                  </td>
                </tr>
              ) : (
                checks.slice(0, 25).map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/20 transition">
                    <td className="py-2.5 px-4 font-mono text-slate-500">
                      {new Date(c.checked_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 px-4 font-mono font-bold">
                      {c.status_code || "N/A"}
                    </td>
                    <td className="py-2.5 px-4 font-mono">
                      {c.response_time ? `${c.response_time} ms` : "-"}
                    </td>
                    <td className="py-2.5 px-4">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold ${
                          c.success
                            ? "bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-400"
                            : "bg-rose-100 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400"
                        }`}
                      >
                        {c.success ? "SUCCESS" : "FAILED"}
                      </span>
                    </td>
                    <td className="py-2.5 px-4 text-slate-500 font-mono text-[11px] truncate max-w-sm">
                      {c.error_message || "—"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </AppLayout>
  );
}
