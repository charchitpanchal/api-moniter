import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  GitBranch,
  Plus,
  RefreshCw,
  ExternalLink,
  Trash2,
  Radar,
  Globe,
  Lock,
  History,
  CheckCircle2,
  AlertTriangle,
  Loader2,
  Server,
  X,
} from "lucide-react";
import AppLayout from "../components/AppLayout";
import RepositoryWizardModal from "../components/RepositoryWizardModal";
import {
  listRepositories,
  triggerRepositoryScan,
  disconnectRepository,
  listRepositoryScans,
  updateRepository,
  listEnvironments,
  upsertEnvironment,
  type Repository,
} from "../api/repositories";
import { formatTimeAgo } from "../lib/utils";

export default function Repositories() {
  const queryClient = useQueryClient();
  const [isWizardOpen, setIsWizardOpen] = useState(false);
  const [historyRepo, setHistoryRepo] = useState<Repository | null>(null);
  const [envRepo, setEnvRepo] = useState<Repository | null>(null);
  const [envBaseUrl, setEnvBaseUrl] = useState("");
  const [envName, setEnvName] = useState<"production" | "staging" | "development">("production");

  const { data: repos = [], isLoading } = useQuery({
    queryKey: ["repositories"],
    queryFn: listRepositories,
    refetchInterval: 8000,
  });

  const { data: scans = [] } = useQuery({
    queryKey: ["repository-scans", historyRepo?.id],
    queryFn: () => listRepositoryScans(historyRepo!.id),
    enabled: !!historyRepo,
    refetchInterval: 4000,
  });

  const { data: environments = [] } = useQuery({
    queryKey: ["repository-envs", envRepo?.id],
    queryFn: () => listEnvironments(envRepo!.id),
    enabled: !!envRepo,
  });

  const scanMutation = useMutation({
    mutationFn: (id: number) => triggerRepositoryScan(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
    },
  });

  const disconnectMutation = useMutation({
    mutationFn: disconnectRepository,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
      queryClient.invalidateQueries({ queryKey: ["discovered-endpoints"] });
    },
  });

  const toggleSyncMutation = useMutation({
    mutationFn: ({ id, sync_enabled }: { id: number; sync_enabled: boolean }) =>
      updateRepository(id, { sync_enabled }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["repositories"] }),
  });

  const totalEndpoints = repos.reduce((acc, r) => acc + r.discovered_count, 0);
  const totalMonitored = repos.reduce((acc, r) => acc + r.monitored_count, 0);
  const totalPending = repos.reduce((acc, r) => acc + r.pending_review_count, 0);

  return (
    <AppLayout>
      <div className="space-y-6">
        {/* Top Action Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-bold text-slate-900 dark:text-white">Connected GitHub Repositories</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Connect public or private repositories to automatically discover APIs and track contract changes
            </p>
          </div>
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setIsWizardOpen(true)}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow-sm transition"
            >
              <Plus className="w-4 h-4" />
              <span>Import Repository</span>
            </button>
          </div>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <p className="text-xs text-slate-500 dark:text-slate-400">Repositories</p>
            <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">{repos.length}</p>
          </div>
          <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <p className="text-xs text-slate-500 dark:text-slate-400">Discovered APIs</p>
            <p className="text-2xl font-bold text-indigo-600 dark:text-indigo-400 mt-1">{totalEndpoints}</p>
          </div>
          <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <p className="text-xs text-slate-500 dark:text-slate-400">Active Monitors</p>
            <p className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 mt-1">{totalMonitored}</p>
          </div>
          <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <p className="text-xs text-slate-500 dark:text-slate-400">Pending Review</p>
            <p className="text-2xl font-bold text-amber-500 mt-1">{totalPending}</p>
          </div>
        </div>

        {/* Repository Cards */}
        {isLoading ? (
          <div className="p-12 text-center text-sm text-slate-500">Loading repositories...</div>
        ) : repos.length === 0 ? (
          <div className="p-12 rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-center space-y-3">
            <GitBranch className="w-10 h-10 text-indigo-500 mx-auto" />
            <h3 className="text-base font-bold text-slate-900 dark:text-white">No Repositories Connected Yet</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
              Import a public GitHub repository by URL or install the GitHub App to automatically discover FastAPI, Flask, Express, NestJS, Next.js, and Spring Boot endpoints.
            </p>
            <button
              onClick={() => setIsWizardOpen(true)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
            >
              <Plus className="w-4 h-4" /> Connect Your First Repository
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {repos.map((repo) => {
              const isScanning = repo.sync_status === "SCANNING" || repo.latest_scan_status === "RUNNING";
              return (
                <div
                  key={repo.id}
                  className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex flex-col justify-between gap-4 shadow-xs"
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          {repo.visibility === "private" ? (
                            <Lock className="w-4 h-4 text-amber-500 shrink-0" />
                          ) : (
                            <Globe className="w-4 h-4 text-indigo-500 shrink-0" />
                          )}
                          <h3 className="text-sm font-bold text-slate-900 dark:text-white truncate">{repo.full_name}</h3>
                        </div>
                        <a
                          href={repo.html_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-[11px] text-slate-500 hover:text-indigo-500 mt-0.5"
                        >
                          <span>{repo.html_url}</span>
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      </div>

                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-semibold shrink-0 ${
                          isScanning
                            ? "bg-indigo-500/10 text-indigo-600 dark:text-indigo-400"
                            : repo.sync_status === "ERROR"
                            ? "bg-rose-500/10 text-rose-500"
                            : "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                        }`}
                      >
                        {isScanning ? "Scanning..." : repo.sync_status}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 text-[11px]">
                      <span className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-medium">
                        Branch: {repo.selected_branch}
                      </span>
                      <span className="px-2 py-0.5 rounded-md bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-300 font-semibold">
                        {repo.detected_framework || repo.language || "Detecting..."}
                      </span>
                      {repo.last_scanned_commit && (
                        <span className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 font-mono text-slate-600 dark:text-slate-400">
                          @{repo.last_scanned_commit.slice(0, 7)}
                        </span>
                      )}
                      {repo.backend_directory && (
                        <span className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
                          dir: /{repo.backend_directory}
                        </span>
                      )}
                    </div>

                    <div className="grid grid-cols-3 gap-2 pt-1 text-center">
                      <div className="p-2 rounded-xl bg-slate-50 dark:bg-slate-950">
                        <p className="text-[10px] text-slate-500">Discovered</p>
                        <p className="text-sm font-bold text-slate-900 dark:text-white">{repo.discovered_count}</p>
                      </div>
                      <div className="p-2 rounded-xl bg-slate-50 dark:bg-slate-950">
                        <p className="text-[10px] text-slate-500">Monitored</p>
                        <p className="text-sm font-bold text-emerald-600 dark:text-emerald-400">{repo.monitored_count}</p>
                      </div>
                      <div className="p-2 rounded-xl bg-slate-50 dark:bg-slate-950">
                        <p className="text-[10px] text-slate-500">Last Scan</p>
                        <p className="text-xs font-semibold text-slate-700 dark:text-slate-300 mt-0.5">
                          {repo.last_scan_at ? formatTimeAgo(repo.last_scan_at) : "Never"}
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => scanMutation.mutate(repo.id)}
                        disabled={isScanning || scanMutation.isPending}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50"
                      >
                        {isScanning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
                        <span>Scan Now</span>
                      </button>
                      <Link
                        to={`/discovery?repository_id=${repo.id}`}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800"
                      >
                        <Radar className="w-3.5 h-3.5" />
                        <span>View APIs</span>
                      </Link>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => setEnvRepo(repo)}
                        title="Deployment Environments"
                        className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800"
                      >
                        <Server className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => setHistoryRepo(repo)}
                        title="Scan History"
                        className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800"
                      >
                        <History className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => toggleSyncMutation.mutate({ id: repo.id, sync_enabled: !repo.sync_enabled })}
                        title={repo.sync_enabled ? "Auto-sync enabled" : "Auto-sync paused"}
                        className={`px-2 py-1 rounded-lg text-[11px] font-semibold border ${
                          repo.sync_enabled
                            ? "border-emerald-500/30 text-emerald-600 dark:text-emerald-400"
                            : "border-slate-300 dark:border-slate-700 text-slate-500"
                        }`}
                      >
                        {repo.sync_enabled ? "Sync On" : "Sync Off"}
                      </button>
                      <button
                        onClick={() => {
                          if (confirm(`Disconnect ${repo.full_name}? Existing monitor history will be preserved.`)) {
                            disconnectMutation.mutate(repo.id);
                          }
                        }}
                        title="Disconnect repository"
                        className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      <RepositoryWizardModal isOpen={isWizardOpen} onClose={() => setIsWizardOpen(false)} />

      {/* Scan History Modal */}
      {historyRepo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
          <div className="w-full max-w-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Scan History — {historyRepo.full_name}</h3>
              <button onClick={() => setHistoryRepo(null)} className="text-slate-400 hover:text-slate-600">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 max-h-[65vh] overflow-y-auto space-y-3">
              {scans.length === 0 ? (
                <p className="text-xs text-slate-500 text-center py-6">No scans recorded yet.</p>
              ) : (
                scans.map((s) => (
                  <div key={s.id} className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 text-xs space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-900 dark:text-white flex items-center gap-1.5">
                        {s.status === "COMPLETED" ? (
                          <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                        ) : (
                          <AlertTriangle className="w-4 h-4 text-amber-500" />
                        )}
                        {s.status} ({s.trigger_type})
                      </span>
                      <span className="text-slate-500">{formatTimeAgo(s.started_at)}</span>
                    </div>
                    <p className="text-slate-600 dark:text-slate-400">
                      Branch: <code>{s.branch}</code> • Commit: <code>{s.commit_sha?.slice(0, 7) || "—"}</code> • Files:{" "}
                      {s.files_inspected} • Discovered: <strong>{s.endpoints_discovered}</strong> (+{s.new_count} / ~{s.modified_count} / -{s.removed_count})
                    </p>
                    {s.error_message && <p className="text-rose-500">{s.error_message}</p>}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Deployment Environments Modal */}
      {envRepo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
          <div className="w-full max-w-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Deployment URLs — {envRepo.full_name}</h3>
              <button onClick={() => setEnvRepo(null)} className="text-slate-400 hover:text-slate-600">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 space-y-4">
              {environments.map((env) => (
                <div key={env.id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs flex items-center justify-between">
                  <div>
                    <span className="uppercase font-bold text-indigo-600 dark:text-indigo-400">{env.name}</span>
                    <p className="font-mono text-slate-800 dark:text-slate-200 mt-0.5">{env.base_url}</p>
                  </div>
                  <span className="text-[11px] text-slate-500">Auth: {env.auth_type}</span>
                </div>
              ))}
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  await upsertEnvironment(envRepo.id, { name: envName, base_url: envBaseUrl, is_confirmed: true });
                  setEnvBaseUrl("");
                  queryClient.invalidateQueries({ queryKey: ["repository-envs", envRepo.id] });
                }}
                className="space-y-3 pt-2 border-t border-slate-200 dark:border-slate-800"
              >
                <div className="grid grid-cols-3 gap-2">
                  <select
                    value={envName}
                    onChange={(e) => setEnvName(e.target.value as any)}
                    className="px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-white"
                  >
                    <option value="production">Production</option>
                    <option value="staging">Staging</option>
                    <option value="development">Development</option>
                  </select>
                  <input
                    type="url"
                    required
                    value={envBaseUrl}
                    onChange={(e) => setEnvBaseUrl(e.target.value)}
                    placeholder="https://api.example.com"
                    className="col-span-2 px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-white"
                  />
                </div>
                <button
                  type="submit"
                  className="w-full py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
                >
                  Save Environment URL
                </button>
              </form>
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
}
