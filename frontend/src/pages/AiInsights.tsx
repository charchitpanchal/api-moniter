import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Sparkles,
  Cpu,
  Activity,
  CheckCircle2,
  TrendingUp,
  RefreshCw,
  ExternalLink,
  ShieldCheck,
  BrainCircuit,
  Zap,
} from "lucide-react";
import AppLayout from "../components/AppLayout";
import AddMonitorModal from "../components/AddMonitorModal";
import { getOverviewAnomalies, type AnomalyOverviewItem } from "../api/monitoredApis";
import { formatTimeAgo } from "../lib/utils";

export default function AiInsights() {
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [filterApi, setFilterApi] = useState<string>("ALL");

  const { data, isLoading, refetch, isFetching } = useQuery({
    queryKey: ["overview-anomalies"],
    queryFn: () => getOverviewAnomalies(50),
    refetchInterval: 30000,
  });

  const anomalies: AnomalyOverviewItem[] = data?.anomalies || [];
  const uniqueApis = Array.from(new Set(anomalies.map((a) => a.api_name)));

  const filteredAnomalies = anomalies.filter((a) => {
    if (filterApi !== "ALL" && a.api_name !== filterApi) return false;
    return true;
  });

  const highLatencyAnomalies = anomalies.filter((a) => a.response_time > 1500).length;

  return (
    <AppLayout onOpenAddModal={() => setIsAddModalOpen(true)}>
      <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              AI Insights & Anomalies
            </h1>
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-violet-100 dark:bg-violet-950/60 text-violet-700 dark:text-violet-300 border border-violet-200 dark:border-violet-800">
              <Sparkles className="w-3 h-3" />
              Machine Learning Active
            </span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Statistical anomaly detection powered by Scikit-Learn Isolation Forest & automated triage
          </p>
        </div>
        <button
          onClick={() => refetch()}
          disabled={isFetching}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition shadow-sm self-start sm:self-auto"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? "animate-spin" : ""}`} />
          Run Detection Pass
        </button>
      </div>

      {/* Model & System Overview Banner */}
      <div className="rounded-2xl border border-violet-200/80 dark:border-violet-900/40 bg-gradient-to-r from-violet-50/60 via-indigo-50/30 to-purple-50/60 dark:from-violet-950/20 dark:via-indigo-950/10 dark:to-purple-950/20 p-5 shadow-sm">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="space-y-1">
            <span className="text-xs font-semibold text-violet-800 dark:text-violet-300 uppercase tracking-wider flex items-center gap-1.5">
              <Cpu className="w-3.5 h-3.5" /> Core ML Algorithm
            </span>
            <p className="text-base font-bold text-slate-900 dark:text-white">Isolation Forest</p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Unsupervised multi-dimensional latency outlier isolation
            </p>
          </div>

          <div className="space-y-1">
            <span className="text-xs font-semibold text-violet-800 dark:text-violet-300 uppercase tracking-wider flex items-center gap-1.5">
              <BrainCircuit className="w-3.5 h-3.5" /> LLM Triage Engine
            </span>
            <p className="text-base font-bold text-slate-900 dark:text-white">Groq / OpenAI</p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Autonomous root cause inference & remediation generation
            </p>
          </div>

          <div className="space-y-1">
            <span className="text-xs font-semibold text-violet-800 dark:text-violet-300 uppercase tracking-wider flex items-center gap-1.5">
              <Activity className="w-3.5 h-3.5" /> Anomalies Identified
            </span>
            <p className="text-base font-bold text-slate-900 dark:text-white">
              {data?.total_anomalies ?? 0}
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Statistically significant response time deviations
            </p>
          </div>

          <div className="space-y-1">
            <span className="text-xs font-semibold text-violet-800 dark:text-violet-300 uppercase tracking-wider flex items-center gap-1.5">
              <Zap className="w-3.5 h-3.5" /> Latency Spikes (&gt;1.5s)
            </span>
            <p className="text-base font-bold text-amber-600 dark:text-amber-400">
              {highLatencyAnomalies}
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Checks exceeding normal degradation limits
            </p>
          </div>
        </div>
      </div>

      {/* Filter and Table Card */}
      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-sm">
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Recent Telemetry Outliers</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Detected by evaluating rolling window response distributions
            </p>
          </div>

          {uniqueApis.length > 0 && (
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-500 dark:text-slate-400">Filter API:</span>
              <select
                value={filterApi}
                onChange={(e) => setFilterApi(e.target.value)}
                className="px-2.5 py-1 text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-slate-700 dark:text-slate-300 focus:outline-none focus:ring-2 focus:ring-violet-500"
              >
                <option value="ALL">All APIs ({anomalies.length})</option>
                {uniqueApis.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        {isLoading ? (
          <div className="p-8 text-center space-y-2">
            <RefreshCw className="w-6 h-6 animate-spin text-violet-600 mx-auto" />
            <p className="text-xs text-slate-500 dark:text-slate-400">Running anomaly analysis across recent checks...</p>
          </div>
        ) : filteredAnomalies.length === 0 ? (
          <div className="p-12 text-center space-y-2">
            <ShieldCheck className="w-10 h-10 text-emerald-500 mx-auto" />
            <h4 className="text-sm font-semibold text-slate-900 dark:text-white">No Anomaly Deviations Detected</h4>
            <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
              Your response latencies are fitting normal distributions with no sudden spikes or degradation.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-950/50 border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 font-semibold uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3">Monitored API</th>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Observed Latency</th>
                  <th className="px-4 py-3">HTTP Status</th>
                  <th className="px-4 py-3">Detection Reason</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-300">
                {filteredAnomalies.map((item, idx) => (
                  <tr key={idx} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/40 transition">
                    <td className="px-4 py-3 font-medium text-slate-900 dark:text-white">
                      <div className="font-semibold">{item.api_name}</div>
                      <div className="text-[11px] font-mono text-slate-400 truncate max-w-xs">{item.api_url}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-500 dark:text-slate-400">
                      {item.checked_at ? formatTimeAgo(item.checked_at) : "Just now"}
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1 font-mono font-semibold text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/40 px-2 py-0.5 rounded">
                        <TrendingUp className="w-3 h-3" />
                        {Math.round(item.response_time)} ms
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-block px-2 py-0.5 rounded font-mono font-bold text-[11px] ${
                          item.status_code && item.status_code < 400
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                            : "bg-rose-100 text-rose-800 dark:bg-rose-950/40 dark:text-rose-300"
                        }`}
                      >
                        {item.status_code || "FAIL"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-500 dark:text-slate-400">
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-violet-700 dark:text-violet-300 bg-violet-50 dark:bg-violet-950/50 px-2 py-0.5 rounded-full border border-violet-200 dark:border-violet-800">
                        <Sparkles className="w-2.5 h-2.5" />
                        Isolation Forest Outlier
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/apis/${item.api_id}`}
                        className="inline-flex items-center gap-1 text-violet-600 dark:text-violet-400 hover:underline font-semibold"
                      >
                        View Telemetry
                        <ExternalLink className="w-3 h-3" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* AI Architectural Suggestions Card */}
      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 space-y-4 shadow-sm">
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-xl bg-violet-100 dark:bg-violet-950/50 text-violet-600 dark:text-violet-400">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Automated Resilience Best Practices</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Systematic insights derived from monitoring patterns and cloud availability best practices
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/40 space-y-1.5">
            <h4 className="font-semibold text-slate-900 dark:text-white flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" /> Exponential Backoff
            </h4>
            <p className="text-slate-500 dark:text-slate-400">
              When encountering 429 or 503 errors, ensure downstream callers use exponential backoff with jitter to prevent thunderous herd retries.
            </p>
          </div>

          <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/40 space-y-1.5">
            <h4 className="font-semibold text-slate-900 dark:text-white flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" /> Timeout Thresholds
            </h4>
            <p className="text-slate-500 dark:text-slate-400">
              Set aggressive connection timeouts (2–5s) and circuit breakers to fail fast before thread pools or database connection pools exhaust.
            </p>
          </div>

          <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/40 space-y-1.5">
            <h4 className="font-semibold text-slate-900 dark:text-white flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" /> Proactive Edge Caching
            </h4>
            <p className="text-slate-500 dark:text-slate-400">
              For idempotent GET endpoints with high latency variance, place a CDN or Redis cache layer to absorb read traffic spikes.
            </p>
          </div>
        </div>
      </div>
      </div>
      <AddMonitorModal isOpen={isAddModalOpen} onClose={() => setIsAddModalOpen(false)} />
    </AppLayout>
  );
}
