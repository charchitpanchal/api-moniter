import { useState, useEffect } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Search,
  Radar,
  ExternalLink,
  CheckCircle2,
  AlertTriangle,
  ShieldAlert,
  Play,
  ChevronRight,
} from "lucide-react";
import AppLayout from "../components/AppLayout";
import {
  listDiscoveredEndpoints,
  bulkCreateMonitors,
  type DiscoveredEndpoint,
} from "../api/discovery";
import { listRepositories, listEnvironments, type DeploymentEnvironment } from "../api/repositories";

const METHOD_COLORS: Record<string, string> = {
  GET: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border-emerald-500/30",
  HEAD: "bg-teal-500/15 text-teal-700 dark:text-teal-400 border-teal-500/30",
  POST: "bg-indigo-500/15 text-indigo-700 dark:text-indigo-400 border-indigo-500/30",
  PUT: "bg-amber-500/15 text-amber-700 dark:text-amber-400 border-amber-500/30",
  PATCH: "bg-orange-500/15 text-orange-700 dark:text-orange-400 border-orange-500/30",
  DELETE: "bg-rose-500/15 text-rose-700 dark:text-rose-400 border-rose-500/30",
  OPTIONS: "bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30",
};

export default function ApiDiscovery() {
  const [searchParams] = useSearchParams();
  const queryClient = useQueryClient();

  const [repoId, setRepoId] = useState<string>(searchParams.get("repository_id") || "");
  const [method, setMethod] = useState("");
  const [confidence, setConfidence] = useState("");
  const [monitoringStatus, setMonitoringStatus] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [selectedEnvId, setSelectedEnvId] = useState<string>("");
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);
  const [bulkLoading, setBulkLoading] = useState(false);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(searchInput), 300);
    return () => clearTimeout(t);
  }, [searchInput]);

  const { data: repos = [] } = useQuery({
    queryKey: ["repositories"],
    queryFn: listRepositories,
  });

  const { data, isLoading } = useQuery({
    queryKey: ["discovered-endpoints", repoId, method, confidence, monitoringStatus, debouncedSearch],
    queryFn: () =>
      listDiscoveredEndpoints({
        repository_id: repoId ? Number(repoId) : undefined,
        http_method: method || undefined,
        confidence: confidence || undefined,
        monitoring_status: monitoringStatus || undefined,
        search: debouncedSearch || undefined,
        page_size: 100,
      }),
  });

  const activeRepoId = repoId ? Number(repoId) : repos[0]?.id;
  const { data: envs = [] } = useQuery<DeploymentEnvironment[]>({
    queryKey: ["repository-envs", activeRepoId],
    queryFn: () => listEnvironments(activeRepoId!),
    enabled: !!activeRepoId,
  });

  useEffect(() => {
    if (envs.length > 0 && !selectedEnvId) {
      setSelectedEnvId(String(envs[0].id));
    }
  }, [envs, selectedEnvId]);

  const endpoints: DiscoveredEndpoint[] = data?.items || [];

  const handleBulkMonitor = async () => {
    if (!selectedEnvId || selectedIds.length === 0) return;
    setBulkLoading(true);
    setBulkMessage(null);
    try {
      const res = await bulkCreateMonitors({
        environment_id: Number(selectedEnvId),
        endpoint_ids: selectedIds,
      });
      setBulkMessage(
        `Created ${res.created_count} monitors (${res.already_monitored_count} existing, ${res.failed_count} skipped/failed).`
      );
      setSelectedIds([]);
      queryClient.invalidateQueries({ queryKey: ["discovered-endpoints"] });
      queryClient.invalidateQueries({ queryKey: ["monitored-apis"] });
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
    } catch (err: any) {
      setBulkMessage(err.response?.data?.detail || "Bulk monitor creation failed.");
    } finally {
      setBulkLoading(false);
    }
  };

  return (
    <AppLayout>
      <div className="space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-bold text-slate-900 dark:text-white">Discovered API Inventory</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {data?.total ?? 0} normalized endpoints discovered across connected repositories
            </p>
          </div>
          <Link
            to="/repositories"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            Manage Repositories
          </Link>
        </div>

        {/* Filters */}
        <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="relative lg:col-span-2">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search path, summary, or operation..."
              className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
            />
          </div>

          <select
            value={repoId}
            onChange={(e) => setRepoId(e.target.value)}
            className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
          >
            <option value="">All Repositories</option>
            {repos.map((r) => (
              <option key={r.id} value={r.id}>
                {r.full_name}
              </option>
            ))}
          </select>

          <select
            value={method}
            onChange={(e) => setMethod(e.target.value)}
            className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
          >
            <option value="">All HTTP Methods</option>
            {["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"].map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>

          <select
            value={confidence}
            onChange={(e) => setConfidence(e.target.value)}
            className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
          >
            <option value="">All Confidence</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>

          <select
            value={monitoringStatus}
            onChange={(e) => setMonitoringStatus(e.target.value)}
            className="px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
          >
            <option value="">All Statuses</option>
            <option value="ELIGIBLE">Eligible & Unmonitored</option>
            <option value="MONITORED">Monitored</option>
            <option value="UNMONITORED">Unmonitored</option>
          </select>
        </div>

        {/* Bulk Action Bar */}
        {selectedIds.length > 0 && (
          <div className="p-3.5 rounded-xl bg-indigo-50 dark:bg-indigo-950/50 border border-indigo-200 dark:border-indigo-800 flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs font-semibold text-indigo-700 dark:text-indigo-300">
              {selectedIds.length} endpoint(s) selected
            </span>
            <div className="flex items-center gap-2">
              <select
                value={selectedEnvId}
                onChange={(e) => setSelectedEnvId(e.target.value)}
                className="px-3 py-1.5 text-xs rounded-lg border border-indigo-200 dark:border-indigo-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white"
              >
                {envs.length === 0 && <option value="">No environment configured</option>}
                {envs.map((env) => (
                  <option key={env.id} value={env.id}>
                    {env.name}: {env.base_url}
                  </option>
                ))}
              </select>
              <button
                onClick={handleBulkMonitor}
                disabled={bulkLoading || !selectedEnvId}
                className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5" />
                <span>{bulkLoading ? "Creating..." : "Create Monitors"}</span>
              </button>
            </div>
          </div>
        )}

        {bulkMessage && (
          <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-700 dark:text-emerald-300">
            {bulkMessage}
          </div>
        )}

        {/* Inventory Table */}
        <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-[11px] uppercase tracking-wider text-slate-500">
                <th className="py-3 px-4 w-10">
                  <input
                    type="checkbox"
                    checked={endpoints.length > 0 && selectedIds.length === endpoints.length}
                    onChange={(e) => {
                      if (e.target.checked) setSelectedIds(endpoints.map((ep) => ep.id));
                      else setSelectedIds([]);
                    }}
                    className="rounded border-slate-300 text-indigo-600"
                  />
                </th>
                <th className="py-3 px-3">Method</th>
                <th className="py-3 px-3">Endpoint Path</th>
                <th className="py-3 px-3">Repository / Framework</th>
                <th className="py-3 px-3">Confidence</th>
                <th className="py-3 px-3">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
              {isLoading ? (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-slate-500">
                    Loading discovered endpoints...
                  </td>
                </tr>
              ) : endpoints.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-slate-500">
                    <Radar className="w-6 h-6 mx-auto mb-2 text-slate-400" />
                    No endpoints match your current filters.
                  </td>
                </tr>
              ) : (
                endpoints.map((ep) => (
                  <tr key={ep.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition">
                    <td className="py-3 px-4">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(ep.id)}
                        onChange={(e) => {
                          if (e.target.checked) setSelectedIds([...selectedIds, ep.id]);
                          else setSelectedIds(selectedIds.filter((x) => x !== ep.id));
                        }}
                        className="rounded border-slate-300 text-indigo-600"
                      />
                    </td>
                    <td className="py-3 px-3">
                      <span
                        className={`px-2 py-0.5 rounded-md border font-mono text-[11px] font-bold ${
                          METHOD_COLORS[ep.http_method] || METHOD_COLORS.OPTIONS
                        }`}
                      >
                        {ep.http_method}
                      </span>
                    </td>
                    <td className="py-3 px-3">
                      <Link
                        to={`/discovery/${ep.id}`}
                        className="font-mono font-semibold text-slate-900 dark:text-white hover:text-indigo-600 dark:hover:text-indigo-400"
                      >
                        {ep.path}
                      </Link>
                      {ep.summary && <p className="text-[11px] text-slate-500 truncate max-w-xs">{ep.summary}</p>}
                    </td>
                    <td className="py-3 px-3">
                      <p className="font-medium text-slate-800 dark:text-slate-200">{ep.repository_name}</p>
                      <p className="text-[11px] text-slate-500">
                        {ep.framework} • {ep.discovery_method}
                      </p>
                    </td>
                    <td className="py-3 px-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                          ep.confidence === "HIGH"
                            ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                            : ep.confidence === "MEDIUM"
                            ? "bg-amber-500/10 text-amber-600 dark:text-amber-400"
                            : "bg-rose-500/10 text-rose-500"
                        }`}
                      >
                        {ep.confidence}
                      </span>
                    </td>
                    <td className="py-3 px-3">
                      {ep.is_monitored ? (
                        <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-semibold">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Monitored
                        </span>
                      ) : ep.is_sensitive ? (
                        <span className="inline-flex items-center gap-1 text-rose-500 font-semibold">
                          <ShieldAlert className="w-3.5 h-3.5" /> Review
                        </span>
                      ) : ep.requires_configuration ? (
                        <span className="inline-flex items-center gap-1 text-amber-500 font-semibold">
                          <AlertTriangle className="w-3.5 h-3.5" /> Needs Config
                        </span>
                      ) : (
                        <span className="text-slate-500">Ready</span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex items-center gap-2">
                        {ep.repository_url && ep.source_file && (
                          <a
                            href={`${ep.repository_url}/blob/${ep.branch || "main"}/${ep.source_file}${
                              ep.source_line ? `#L${ep.source_line}` : ""
                            }`}
                            target="_blank"
                            rel="noopener noreferrer"
                            title="Open source file on GitHub"
                            className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-500"
                          >
                            <ExternalLink className="w-3.5 h-3.5" />
                          </a>
                        )}
                        <Link
                          to={`/discovery/${ep.id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-indigo-600 hover:text-white transition font-semibold"
                        >
                          <span>Inspect</span>
                          <ChevronRight className="w-3 h-3" />
                        </Link>
                      </div>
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
