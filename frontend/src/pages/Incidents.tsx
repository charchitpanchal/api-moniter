import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Sparkles,
  Search,
  Filter,
  Check,
  RefreshCw,
  ShieldAlert,
  Flame,
  Info,
} from "lucide-react";
import AppLayout from "../components/AppLayout";
import AddMonitorModal from "../components/AddMonitorModal";
import {
  listIncidents,
  acknowledgeIncident,
  resolveIncident,
  analyzeIncident,
  getIncidentSummary,
  type Incident,
  type AiAnalysis,
} from "../api/incidents";
import { formatTimeAgo, formatDuration } from "../lib/utils";

const SEVERITY_BADGES: Record<string, { bg: string; text: string; border: string; icon: any }> = {
  LOW: {
    bg: "bg-slate-50 dark:bg-slate-800/60",
    text: "text-slate-700 dark:text-slate-300",
    border: "border-slate-200 dark:border-slate-700",
    icon: Info,
  },
  MEDIUM: {
    bg: "bg-amber-50 dark:bg-amber-950/40",
    text: "text-amber-700 dark:text-amber-400",
    border: "border-amber-200 dark:border-amber-800",
    icon: AlertTriangle,
  },
  HIGH: {
    bg: "bg-orange-50 dark:bg-orange-950/40",
    text: "text-orange-700 dark:text-orange-400",
    border: "border-orange-200 dark:border-orange-800",
    icon: Flame,
  },
  CRITICAL: {
    bg: "bg-rose-50 dark:bg-rose-950/40",
    text: "text-rose-700 dark:text-rose-400",
    border: "border-rose-200 dark:border-rose-800",
    icon: ShieldAlert,
  },
};

const STATUS_BADGES: Record<string, { bg: string; text: string; label: string }> = {
  OPEN: { bg: "bg-rose-100 dark:bg-rose-900/40", text: "text-rose-800 dark:text-rose-300", label: "Open" },
  INVESTIGATING: { bg: "bg-amber-100 dark:bg-amber-900/40", text: "text-amber-800 dark:text-amber-300", label: "Investigating" },
  RESOLVED: { bg: "bg-emerald-100 dark:bg-emerald-900/40", text: "text-emerald-800 dark:text-emerald-300", label: "Resolved" },
};

export default function Incidents() {
  const queryClient = useQueryClient();
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [severityFilter, setSeverityFilter] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [activeAnalysis, setActiveAnalysis] = useState<{
    incident: Incident;
    analysis: AiAnalysis | null;
    summary: string | null;
    loading: boolean;
    error: string | null;
  } | null>(null);

  const { data: incidents = [], isLoading, refetch, isFetching } = useQuery({
    queryKey: ["incidents"],
    queryFn: () => listIncidents(),
    refetchInterval: 15000,
  });

  const ackMutation = useMutation({
    mutationFn: (id: number) => acknowledgeIncident(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["incidents"] });
      queryClient.invalidateQueries({ queryKey: ["overview-stats"] });
    },
  });

  const resolveMutation = useMutation({
    mutationFn: (id: number) => resolveIncident(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["incidents"] });
      queryClient.invalidateQueries({ queryKey: ["overview-stats"] });
    },
  });

  const handleOpenAiAnalysis = async (incident: Incident) => {
    setActiveAnalysis({
      incident,
      analysis: null,
      summary: null,
      loading: true,
      error: null,
    });

    try {
      const [analysisResult, summaryResult] = await Promise.allSettled([
        analyzeIncident(incident.id),
        getIncidentSummary(incident.id),
      ]);

      const analysis = analysisResult.status === "fulfilled" ? analysisResult.value : null;
      const summary = summaryResult.status === "fulfilled" ? summaryResult.value.summary : null;

      if (!analysis && !summary) {
        throw new Error("Unable to contact AI analysis service. Please verify your AI API key is configured.");
      }

      setActiveAnalysis({
        incident,
        analysis,
        summary,
        loading: false,
        error: null,
      });
    } catch (err: any) {
      setActiveAnalysis((prev) =>
        prev
          ? {
              ...prev,
              loading: false,
              error: err?.response?.data?.detail || err?.message || "Failed to analyze incident",
            }
          : null
      );
    }
  };

  const filteredIncidents = incidents.filter((inc) => {
    if (statusFilter !== "ALL" && inc.status !== statusFilter) return false;
    if (severityFilter !== "ALL" && inc.severity !== severityFilter) return false;
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchErr = (inc.last_error || "").toLowerCase().includes(q);
      const matchId = inc.id.toString().includes(q) || inc.api_id.toString().includes(q);
      if (!matchErr && !matchId) return false;
    }
    return true;
  });

  const openCount = incidents.filter((i) => i.status === "OPEN").length;
  const investigatingCount = incidents.filter((i) => i.status === "INVESTIGATING").length;
  const resolvedCount = incidents.filter((i) => i.status === "RESOLVED").length;

  return (
    <AppLayout onOpenAddModal={() => setIsAddModalOpen(true)}>
      <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">Incidents & Triage</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Real-time incident response lifecycle with automated AI root-cause analysis
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => refetch()}
            disabled={isFetching}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition shadow-sm"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Metric Counters */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <button
          onClick={() => setStatusFilter(statusFilter === "OPEN" ? "ALL" : "OPEN")}
          className={`p-4 rounded-xl border text-left transition ${
            statusFilter === "OPEN"
              ? "ring-2 ring-rose-500 border-transparent bg-rose-50/50 dark:bg-rose-950/20"
              : "bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wider">
              Active Outages
            </span>
            <span className="p-1.5 rounded-lg bg-rose-100 dark:bg-rose-900/40 text-rose-600 dark:text-rose-400">
              <ShieldAlert className="w-4 h-4" />
            </span>
          </div>
          <div className="mt-2 text-2xl font-bold text-rose-600 dark:text-rose-400">{openCount}</div>
        </button>

        <button
          onClick={() => setStatusFilter(statusFilter === "INVESTIGATING" ? "ALL" : "INVESTIGATING")}
          className={`p-4 rounded-xl border text-left transition ${
            statusFilter === "INVESTIGATING"
              ? "ring-2 ring-amber-500 border-transparent bg-amber-50/50 dark:bg-amber-950/20"
              : "bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wider">
              Investigating
            </span>
            <span className="p-1.5 rounded-lg bg-amber-100 dark:bg-amber-900/40 text-amber-600 dark:text-amber-400">
              <Clock className="w-4 h-4" />
            </span>
          </div>
          <div className="mt-2 text-2xl font-bold text-amber-600 dark:text-amber-400">{investigatingCount}</div>
        </button>

        <button
          onClick={() => setStatusFilter(statusFilter === "RESOLVED" ? "ALL" : "RESOLVED")}
          className={`p-4 rounded-xl border text-left transition ${
            statusFilter === "RESOLVED"
              ? "ring-2 ring-emerald-500 border-transparent bg-emerald-50/50 dark:bg-emerald-950/20"
              : "bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wider">
              Resolved
            </span>
            <span className="p-1.5 rounded-lg bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600 dark:text-emerald-400">
              <CheckCircle2 className="w-4 h-4" />
            </span>
          </div>
          <div className="mt-2 text-2xl font-bold text-emerald-600 dark:text-emerald-400">{resolvedCount}</div>
        </button>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800 flex flex-col md:flex-row gap-3 items-stretch md:items-center justify-between shadow-sm">
        <div className="relative flex-1">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by error message, incident ID or API ID..."
            className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/50 text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-violet-500"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400 mr-1">
            <Filter className="w-3.5 h-3.5" /> Filter:
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-slate-700 dark:text-slate-300 focus:outline-none focus:ring-2 focus:ring-violet-500"
          >
            <option value="ALL">All Statuses</option>
            <option value="OPEN">Open Only</option>
            <option value="INVESTIGATING">Investigating Only</option>
            <option value="RESOLVED">Resolved Only</option>
          </select>

          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-slate-700 dark:text-slate-300 focus:outline-none focus:ring-2 focus:ring-violet-500"
          >
            <option value="ALL">All Severities</option>
            <option value="CRITICAL">Critical</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </select>

          {(statusFilter !== "ALL" || severityFilter !== "ALL" || searchQuery) && (
            <button
              onClick={() => {
                setStatusFilter("ALL");
                setSeverityFilter("ALL");
                setSearchQuery("");
              }}
              className="text-xs text-violet-600 dark:text-violet-400 hover:underline px-2 py-1"
            >
              Reset
            </button>
          )}
        </div>
      </div>

      {/* Incidents List */}
      {isLoading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-28 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 animate-pulse p-4" />
          ))}
        </div>
      ) : filteredIncidents.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-12 text-center">
          <div className="w-12 h-12 rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 mx-auto flex items-center justify-center mb-3">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">All systems operational</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto mt-1">
            {searchQuery || statusFilter !== "ALL" || severityFilter !== "ALL"
              ? "No incidents matched your selected filter criteria."
              : "No active incidents detected. All monitored APIs are responding normally within healthy thresholds."}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {filteredIncidents.map((incident) => {
            const sev = SEVERITY_BADGES[incident.severity] || SEVERITY_BADGES.LOW;
            const SevIcon = sev.icon;
            const statusConfig = STATUS_BADGES[incident.status] || STATUS_BADGES.OPEN;

            return (
              <div
                key={incident.id}
                className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm hover:border-slate-300 dark:hover:border-slate-700 transition"
              >
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  {/* Left: Metadata */}
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${sev.bg} ${sev.text} ${sev.border}`}>
                        <SevIcon className="w-3 h-3" />
                        {incident.severity}
                      </span>

                      <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${statusConfig.bg}`}>
                        {statusConfig.label}
                      </span>

                      <span className="text-xs font-mono font-medium text-slate-700 dark:text-slate-300 bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded">
                        API #{incident.api_id}
                      </span>

                      <span className="text-xs text-slate-400 dark:text-slate-500">
                        Incident #{incident.id} • Started {formatTimeAgo(incident.started_at)}
                      </span>
                    </div>

                    <div className="text-sm font-medium text-slate-900 dark:text-white">
                      {incident.last_error || "API health check failed threshold"}
                    </div>

                    <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500 dark:text-slate-400">
                      <span>
                        Consecutive Failures: <strong className="text-slate-700 dark:text-slate-200">{incident.failure_count}</strong>
                      </span>
                      {incident.resolved_at && (
                        <span>
                          Resolved in: <strong className="text-emerald-600 dark:text-emerald-400">{formatDuration(incident.resolution_time || 0)}</strong>
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Right: Actions */}
                  <div className="flex flex-wrap items-center gap-2 self-start lg:self-center">
                    {incident.status === "OPEN" && (
                      <button
                        onClick={() => ackMutation.mutate(incident.id)}
                        disabled={ackMutation.isPending}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-amber-300 dark:border-amber-700 bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 hover:bg-amber-100 dark:hover:bg-amber-900/60 transition"
                      >
                        <Clock className="w-3.5 h-3.5" />
                        Acknowledge
                      </button>
                    )}

                    {incident.status !== "RESOLVED" && (
                      <button
                        onClick={() => resolveMutation.mutate(incident.id)}
                        disabled={resolveMutation.isPending}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-emerald-300 dark:border-emerald-700 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-100 dark:hover:bg-emerald-900/60 transition"
                      >
                        <Check className="w-3.5 h-3.5" />
                        Mark Resolved
                      </button>
                    )}

                    <button
                      onClick={() => handleOpenAiAnalysis(incident)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white shadow-sm transition"
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      AI Root Cause
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* AI Root-Cause Analysis Modal */}
      {activeAnalysis && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 w-full max-w-2xl max-h-[90vh] overflow-y-auto shadow-2xl p-6 space-y-5 animate-in fade-in zoom-in-95 duration-150">
            {/* Modal Header */}
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-violet-100 dark:bg-violet-950/60 text-violet-600 dark:text-violet-400">
                  <Sparkles className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-slate-900 dark:text-white">AI Root Cause & Remediation</h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Incident #{activeAnalysis.incident.id} (API #{activeAnalysis.incident.api_id})
                  </p>
                </div>
              </div>
              <button
                onClick={() => setActiveAnalysis(null)}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 text-sm font-semibold p-1"
              >
                ✕
              </button>
            </div>

            {/* Modal Content */}
            {activeAnalysis.loading ? (
              <div className="py-12 text-center space-y-3">
                <RefreshCw className="w-8 h-8 text-violet-600 animate-spin mx-auto" />
                <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
                  Synthesizing incident context & running LLM diagnostics...
                </p>
                <p className="text-xs text-slate-400">Analyzing telemetry, headers, status codes, and latency patterns</p>
              </div>
            ) : activeAnalysis.error ? (
              <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-sm">
                <p className="font-semibold mb-1">Analysis Notice</p>
                <p>{activeAnalysis.error}</p>
                <p className="text-xs mt-2 text-rose-600 dark:text-rose-400">
                  Make sure `GROQ_API_KEY` or `OPENAI_API_KEY` is set in your backend `.env` file.
                </p>
              </div>
            ) : (
              <div className="space-y-4 text-sm">
                {/* Plain-English Summary */}
                {activeAnalysis.summary && (
                  <div className="p-4 rounded-xl bg-violet-50/70 dark:bg-violet-950/30 border border-violet-100 dark:border-violet-900/50">
                    <h4 className="text-xs font-bold text-violet-900 dark:text-violet-300 uppercase tracking-wider mb-1">
                      Incident Summary
                    </h4>
                    <p className="text-slate-700 dark:text-slate-300 leading-relaxed">{activeAnalysis.summary}</p>
                  </div>
                )}

                {/* Probable Cause */}
                {activeAnalysis.analysis && (
                  <>
                    <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700/60">
                      <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">
                        Probable Cause
                      </h4>
                      <p className="text-slate-800 dark:text-slate-200 font-medium">
                        {activeAnalysis.analysis.probable_cause}
                      </p>
                    </div>

                    {/* Evidence */}
                    {activeAnalysis.analysis.evidence?.length > 0 && (
                      <div>
                        <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">
                          Supporting Telemetry & Evidence
                        </h4>
                        <ul className="space-y-1.5">
                          {activeAnalysis.analysis.evidence.map((item, idx) => (
                            <li key={idx} className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-400">
                              <span className="w-1.5 h-1.5 rounded-full bg-violet-500 mt-1.5 flex-shrink-0" />
                              <span>{item}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Recommendations */}
                    {activeAnalysis.analysis.recommendation?.length > 0 && (
                      <div>
                        <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">
                          Recommended Remediation Actions
                        </h4>
                        <div className="space-y-2">
                          {activeAnalysis.analysis.recommendation.map((rec, idx) => (
                            <div
                              key={idx}
                              className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex items-start gap-2.5 text-xs text-slate-700 dark:text-slate-300"
                            >
                              <span className="w-5 h-5 rounded-full bg-violet-100 dark:bg-violet-950 text-violet-600 dark:text-violet-400 font-bold flex items-center justify-center flex-shrink-0 text-[10px]">
                                {idx + 1}
                              </span>
                              <span className="mt-0.5">{rec}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>
            )}

            {/* Footer */}
            <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex justify-end">
              <button
                onClick={() => setActiveAnalysis(null)}
                className="px-4 py-2 text-xs font-medium rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700 transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
      </div>
      <AddMonitorModal isOpen={isAddModalOpen} onClose={() => setIsAddModalOpen(false)} />
    </AppLayout>
  );
}
