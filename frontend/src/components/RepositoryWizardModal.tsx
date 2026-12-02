import { useState, useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  X,
  GitBranch,
  Globe,
  Lock,
  Loader2,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  ArrowLeft,
  ShieldAlert,
  Radar,
  Server,
} from "lucide-react";
import {
  importPublicRepository,
  connectPrivateRepository,
  getGitHubIntegrationStatus,
  getGitHubInstallUrl,
  listInstallationRepos,
  listRepositoryScans,
  upsertEnvironment,
  type Repository,
  type RepositoryScan,
} from "../api/repositories";
import {
  listDiscoveredEndpoints,
  bulkCreateMonitors,
  cancelScan,
  getScanStatus,
  type DiscoveredEndpoint,
} from "../api/discovery";

interface RepositoryWizardModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const STEPS = [
  "Source",
  "Repository",
  "Scan",
  "Review",
  "Deployment",
  "Policies",
  "Confirm",
];

export default function RepositoryWizardModal({ isOpen, onClose }: RepositoryWizardModalProps) {
  const queryClient = useQueryClient();
  const [step, setStep] = useState(1);
  const [mode, setMode] = useState<"public" | "private">("public");

  // Step 2
  const [repoUrl, setRepoUrl] = useState("");
  const [branch, setBranch] = useState("");
  const [backendDir, setBackendDir] = useState("");
  const [ghAppConfigured, setGhAppConfigured] = useState(false);
  const [installations, setInstallations] = useState<any[]>([]);
  const [privateRepos, setPrivateRepos] = useState<any[]>([]);
  const [selectedPrivateRepo, setSelectedPrivateRepo] = useState<any | null>(null);

  // Step 3 & 4
  const [connectedRepo, setConnectedRepo] = useState<Repository | null>(null);
  const [scan, setScan] = useState<RepositoryScan | null>(null);
  const [discoveredEndpoints, setDiscoveredEndpoints] = useState<DiscoveredEndpoint[]>([]);

  // Step 5
  const [envName, setEnvName] = useState<"production" | "staging" | "development">("production");
  const [baseUrl, setBaseUrl] = useState("");
  const [authType, setAuthType] = useState<"none" | "bearer" | "api_key">("none");
  const [bearerToken, setBearerToken] = useState("");
  const [apiKeyHeader, setApiKeyHeader] = useState("X-API-Key");
  const [apiKeyValue, setApiKeyValue] = useState("");

  // Step 6 & 7
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [interval, setInterval] = useState(60);
  const [bulkResult, setBulkResult] = useState<any | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    getGitHubIntegrationStatus()
      .then((res) => {
        setGhAppConfigured(res.github_app_configured);
        setInstallations(res.installations || []);
        if (res.installations?.length > 0) {
          listInstallationRepos(res.installations[0].installation_id)
            .then((r) => setPrivateRepos(r.repositories || []))
            .catch(() => {});
        }
      })
      .catch(() => {});
  }, [isOpen]);

  // Poll active scan status in Step 3
  useEffect(() => {
    if (step !== 3 || !scan) return;
    if (scan.status === "COMPLETED" || scan.status === "PARTIAL" || scan.status === "FAILED" || scan.status === "CANCELLED") {
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const updated = await getScanStatus(scan.id);
        setScan(updated);
        if (updated.status === "COMPLETED" || updated.status === "PARTIAL") {
          if (updated.suggested_urls?.length && !baseUrl) {
            setBaseUrl(updated.suggested_urls[0].url);
          }
          if (connectedRepo) {
            const eps = await listDiscoveredEndpoints({ repository_id: connectedRepo.id, page_size: 200 });
            setDiscoveredEndpoints(eps.items);
            setSelectedIds(eps.items.filter((e) => e.monitoring_eligible && !e.requires_configuration).map((e) => e.id));
            queryClient.invalidateQueries({ queryKey: ["repositories"] });
            queryClient.invalidateQueries({ queryKey: ["discovered-endpoints"] });
          }
        }
      } catch {
        // Ignore transient poll error
      }
    }, 1500);
    return () => clearTimeout(timer);
  }, [step, scan, connectedRepo, baseUrl, queryClient]);

  if (!isOpen) return null;

  const resetAndClose = () => {
    setStep(1);
    setError(null);
    setConnectedRepo(null);
    setScan(null);
    setDiscoveredEndpoints([]);
    setBulkResult(null);
    onClose();
  };

  const handleImportAndScan = async () => {
    setError(null);
    setLoading(true);
    try {
      let repo: Repository;
      if (mode === "public") {
        repo = await importPublicRepository({
          url: repoUrl.trim(),
          branch: branch.trim() || undefined,
          backend_directory: backendDir.trim(),
          auto_scan: true,
        });
      } else {
        if (!selectedPrivateRepo || installations.length === 0) {
          throw new Error("Please select an authorized private repository.");
        }
        repo = await connectPrivateRepository({
          installation_id: installations[0].installation_id,
          github_repo_id: selectedPrivateRepo.github_repo_id,
          owner: selectedPrivateRepo.owner,
          name: selectedPrivateRepo.name,
          branch: branch.trim() || selectedPrivateRepo.default_branch,
          backend_directory: backendDir.trim(),
          auto_scan: true,
        });
      }
      setConnectedRepo(repo);
      const scans = await listRepositoryScans(repo.id);
      if (scans.length > 0) {
        setScan(scans[0]);
      }
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
      setStep(3);
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || "Failed to connect repository.");
    } finally {
      setLoading(false);
    }
  };

  const handleSaveDeploymentAndBulkMonitor = async () => {
    if (!connectedRepo) return;
    setError(null);
    setLoading(true);
    try {
      const authConfig: Record<string, string> | undefined =
        authType === "bearer"
          ? { token: bearerToken }
          : authType === "api_key"
          ? { header_name: apiKeyHeader, api_key: apiKeyValue }
          : undefined;

      const env = await upsertEnvironment(connectedRepo.id, {
        name: envName,
        base_url: baseUrl.trim(),
        auth_type: authType,
        auth_config: authConfig,
        is_confirmed: true,
        confirmed_commit: connectedRepo.last_scanned_commit || undefined,
      });

      if (selectedIds.length > 0) {
        const res = await bulkCreateMonitors({
          environment_id: env.id,
          endpoint_ids: selectedIds,
          monitoring_interval: interval,
        });
        setBulkResult(res);
      } else {
        setBulkResult({ created_count: 0, already_monitored_count: 0, failed_count: 0, created: [], failed: [] });
      }
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
      queryClient.invalidateQueries({ queryKey: ["monitored-apis"] });
      queryClient.invalidateQueries({ queryKey: ["discovery-stats"] });
      setStep(7);
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || "Failed to create monitors.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
      <div className="w-full max-w-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-indigo-600/10 text-indigo-600 dark:text-indigo-400 flex items-center justify-center">
              <GitBranch className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Connect GitHub Repository</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Step {step} of {STEPS.length}: {STEPS[step - 1]}
              </p>
            </div>
          </div>
          <button onClick={resetAndClose} className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200">
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Step Progress Bar */}
        <div className="px-6 py-3 bg-slate-50 dark:bg-slate-950/60 border-b border-slate-200 dark:border-slate-800 flex items-center gap-1.5 overflow-x-auto">
          {STEPS.map((label, idx) => {
            const sNum = idx + 1;
            const active = sNum === step;
            const done = sNum < step;
            return (
              <div key={label} className="flex items-center gap-1.5 shrink-0">
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                    active
                      ? "bg-indigo-600 text-white"
                      : done
                      ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                      : "bg-slate-200 dark:bg-slate-800 text-slate-500"
                  }`}
                >
                  {sNum}. {label}
                </span>
                {idx < STEPS.length - 1 && <span className="text-slate-300 dark:text-slate-700">/</span>}
              </div>
            );
          })}
        </div>

        {/* Body */}
        <div className="p-6 overflow-y-auto flex-1 space-y-4">
          {error && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-600 dark:text-rose-400 flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* STEP 1 */}
          {step === 1 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <button
                type="button"
                onClick={() => setMode("public")}
                className={`p-5 rounded-xl border text-left transition ${
                  mode === "public"
                    ? "border-indigo-500 bg-indigo-50/60 dark:bg-indigo-950/30"
                    : "border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700"
                }`}
              >
                <Globe className="w-6 h-6 text-indigo-600 dark:text-indigo-400 mb-3" />
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">Public Repository URL</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Import any public GitHub repository immediately using its URL. No GitHub App setup required.
                </p>
              </button>

              <button
                type="button"
                onClick={() => setMode("private")}
                className={`p-5 rounded-xl border text-left transition ${
                  mode === "private"
                    ? "border-indigo-500 bg-indigo-50/60 dark:bg-indigo-950/30"
                    : "border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700"
                }`}
              >
                <Lock className="w-6 h-6 text-amber-500 mb-3" />
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">Private Repository (GitHub App)</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Connect authorized private repositories with minimal read-only permissions via GitHub App.
                </p>
              </button>
            </div>
          )}

          {/* STEP 2 */}
          {step === 2 && mode === "public" && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  GitHub Repository URL
                </label>
                <input
                  type="url"
                  value={repoUrl}
                  onChange={(e) => setRepoUrl(e.target.value)}
                  placeholder="https://github.com/username/backend-repo"
                  className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                    Branch (optional, defaults to repo default)
                  </label>
                  <input
                    type="text"
                    value={branch}
                    onChange={(e) => setBranch(e.target.value)}
                    placeholder="main"
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                    Backend Subdirectory (optional for monorepos)
                  </label>
                  <input
                    type="text"
                    value={backendDir}
                    onChange={(e) => setBackendDir(e.target.value)}
                    placeholder="e.g. backend or services/api"
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                  />
                </div>
              </div>
            </div>
          )}

          {step === 2 && mode === "private" && (
            <div className="space-y-4">
              {!ghAppConfigured ? (
                <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-700 dark:text-amber-300 space-y-2">
                  <p className="font-bold">GitHub App credentials are not configured yet.</p>
                  <p>
                    To connect private repositories, configure <code>GITHUB_APP_ID</code>, <code>GITHUB_APP_PRIVATE_KEY</code>,{" "}
                    <code>GITHUB_APP_SLUG</code>, and <code>GITHUB_WEBHOOK_SECRET</code> in <code>backend/.env</code> (see{" "}
                    <code>docs/GITHUB_APP_SETUP.md</code>).
                  </p>
                </div>
              ) : installations.length === 0 ? (
                <div className="text-center py-6 space-y-3">
                  <p className="text-sm text-slate-600 dark:text-slate-300">
                    Install the read-only GitHub App on your account or organization to authorize private repositories.
                  </p>
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await getGitHubInstallUrl();
                      window.open(res.install_url, "_blank", "noopener,noreferrer");
                    }}
                    className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
                  >
                    Install GitHub App
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Select Authorized Private Repository
                  </label>
                  <select
                    value={selectedPrivateRepo?.github_repo_id || ""}
                    onChange={(e) => {
                      const found = privateRepos.find((r) => String(r.github_repo_id) === e.target.value);
                      setSelectedPrivateRepo(found || null);
                    }}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                  >
                    <option value="">-- Choose a repository --</option>
                    {privateRepos.map((r) => (
                      <option key={r.github_repo_id} value={r.github_repo_id}>
                        {r.full_name} ({r.private ? "Private" : "Public"})
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
          )}

          {/* STEP 3: Scan Progress */}
          {step === 3 && scan && (
            <div className="p-5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  {scan.status === "RUNNING" || scan.status === "QUEUED" ? (
                    <Loader2 className="w-5 h-5 text-indigo-600 animate-spin" />
                  ) : scan.status === "FAILED" || scan.status === "CANCELLED" ? (
                    <AlertTriangle className="w-5 h-5 text-rose-500" />
                  ) : (
                    <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                  )}
                  <div>
                    <p className="text-sm font-bold text-slate-900 dark:text-white">
                      Scan Status: {scan.status}
                    </p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Branch: {scan.branch} • Commit: {scan.commit_sha ? scan.commit_sha.slice(0, 7) : "Resolving..."}
                    </p>
                  </div>
                </div>
                {(scan.status === "QUEUED" || scan.status === "RUNNING") && (
                  <button
                    type="button"
                    onClick={() => cancelScan(scan.id).then(setScan)}
                    className="px-3 py-1.5 rounded-lg border border-rose-300 text-rose-600 text-xs font-semibold hover:bg-rose-50 dark:hover:bg-rose-950/40"
                  >
                    Cancel Scan
                  </button>
                )}
              </div>

              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <p className="text-[11px] text-slate-500">Framework</p>
                  <p className="text-sm font-bold text-slate-900 dark:text-white mt-0.5">
                    {scan.detected_framework || "Detecting..."}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <p className="text-[11px] text-slate-500">Files Inspected</p>
                  <p className="text-sm font-bold text-slate-900 dark:text-white mt-0.5">{scan.files_inspected}</p>
                </div>
                <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <p className="text-[11px] text-slate-500">APIs Discovered</p>
                  <p className="text-sm font-bold text-indigo-600 dark:text-indigo-400 mt-0.5">{scan.endpoints_discovered}</p>
                </div>
              </div>

              {scan.error_message && (
                <p className="text-xs text-rose-500 bg-rose-500/10 p-3 rounded-lg">{scan.error_message}</p>
              )}
              {scan.warnings && scan.warnings.length > 0 && (
                <div className="text-xs text-amber-600 dark:text-amber-400 bg-amber-500/10 p-3 rounded-lg space-y-1">
                  <p className="font-semibold">Scan Notes & Coverage Limitations:</p>
                  {scan.warnings.slice(0, 5).map((w, i) => (
                    <p key={i}>• {w}</p>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* STEP 4: Review Discovered Endpoints */}
          {step === 4 && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  Discovered <strong>{discoveredEndpoints.length}</strong> endpoints. Review confidence and safety classifications below.
                </p>
              </div>
              <div className="max-h-72 overflow-y-auto border border-slate-200 dark:border-slate-800 rounded-xl divide-y divide-slate-200 dark:divide-slate-800">
                {discoveredEndpoints.length === 0 ? (
                  <p className="p-4 text-xs text-slate-500 text-center">No endpoints discovered in the selected directory.</p>
                ) : (
                  discoveredEndpoints.map((ep) => (
                    <div key={ep.id} className="px-4 py-2.5 flex items-center justify-between text-xs">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="px-2 py-0.5 rounded font-mono font-bold bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
                          {ep.http_method}
                        </span>
                        <span className="font-mono text-slate-900 dark:text-white truncate">{ep.path}</span>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        {ep.is_sensitive && (
                          <span className="px-1.5 py-0.5 rounded bg-rose-500/10 text-rose-500 text-[10px] font-semibold">
                            Sensitive
                          </span>
                        )}
                        <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 text-[10px]">
                          {ep.confidence}
                        </span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {/* STEP 5: Deployment Base URL & Auth */}
          {step === 5 && (
            <div className="space-y-4">
              {scan?.suggested_urls && scan.suggested_urls.length > 0 && (
                <div className="p-3 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-xs space-y-1.5">
                  <p className="font-semibold text-indigo-700 dark:text-indigo-300 flex items-center gap-1.5">
                    <Server className="w-3.5 h-3.5" /> Detected Deployment URL Suggestions (Click to apply):
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {scan.suggested_urls.map((s) => (
                      <button
                        key={s.url}
                        type="button"
                        onClick={() => setBaseUrl(s.url)}
                        className="px-2.5 py-1 rounded-lg bg-white dark:bg-slate-900 border border-indigo-200 dark:border-indigo-800 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 text-[11px]"
                      >
                        {s.url} ({s.source})
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">Environment</label>
                  <select
                    value={envName}
                    onChange={(e) => setEnvName(e.target.value as any)}
                    className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                  >
                    <option value="production">Production</option>
                    <option value="staging">Staging</option>
                    <option value="development">Development</option>
                  </select>
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Confirmed Deployed Base URL
                  </label>
                  <input
                    type="url"
                    value={baseUrl}
                    onChange={(e) => setBaseUrl(e.target.value)}
                    placeholder="https://api.yourdomain.com"
                    className="w-full px-3.5 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Environment Authentication (Encrypted at Rest)
                </label>
                <select
                  value={authType}
                  onChange={(e) => setAuthType(e.target.value as any)}
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white mb-3"
                >
                  <option value="none">Public / No Auth</option>
                  <option value="bearer">Bearer Token</option>
                  <option value="api_key">API Key Header</option>
                </select>
                {authType === "bearer" && (
                  <input
                    type="password"
                    value={bearerToken}
                    onChange={(e) => setBearerToken(e.target.value)}
                    placeholder="Enter Bearer Token"
                    className="w-full px-3.5 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                  />
                )}
                {authType === "api_key" && (
                  <div className="grid grid-cols-2 gap-3">
                    <input
                      type="text"
                      value={apiKeyHeader}
                      onChange={(e) => setApiKeyHeader(e.target.value)}
                      placeholder="Header name (e.g. X-API-Key)"
                      className="px-3.5 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                    />
                    <input
                      type="password"
                      value={apiKeyValue}
                      onChange={(e) => setApiKeyValue(e.target.value)}
                      placeholder="API Key Value"
                      className="px-3.5 py-2 text-sm rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                    />
                  </div>
                )}
              </div>
            </div>
          )}

          {/* STEP 6: Select Safe Endpoints & Policies */}
          {step === 6 && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                  <ShieldAlert className="w-4 h-4 text-amber-500" />
                  <span>Only safe GET/HEAD endpoints without unresolved parameters are pre-selected.</span>
                </div>
                <select
                  value={interval}
                  onChange={(e) => setInterval(Number(e.target.value))}
                  className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-white"
                >
                  <option value={30}>Every 30s</option>
                  <option value={60}>Every 60s</option>
                  <option value={300}>Every 5m</option>
                </select>
              </div>

              <div className="max-h-64 overflow-y-auto border border-slate-200 dark:border-slate-800 rounded-xl divide-y divide-slate-200 dark:divide-slate-800">
                {discoveredEndpoints.map((ep) => {
                  const disabled = !ep.monitoring_eligible || ep.requires_configuration;
                  const checked = selectedIds.includes(ep.id);
                  return (
                    <label
                      key={ep.id}
                      className={`px-4 py-2.5 flex items-center justify-between text-xs ${
                        disabled ? "opacity-55 cursor-not-allowed" : "cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/40"
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <input
                          type="checkbox"
                          disabled={disabled}
                          checked={checked}
                          onChange={(e) => {
                            if (e.target.checked) setSelectedIds([...selectedIds, ep.id]);
                            else setSelectedIds(selectedIds.filter((x) => x !== ep.id));
                          }}
                          className="rounded border-slate-300 text-indigo-600"
                        />
                        <span className="font-mono font-bold text-indigo-600 dark:text-indigo-400">{ep.http_method}</span>
                        <span className="font-mono text-slate-900 dark:text-white truncate">{ep.path}</span>
                      </div>
                      <span className="text-[11px] text-slate-500 shrink-0">
                        {ep.requires_configuration
                          ? "Needs Params/Auth"
                          : !ep.monitoring_eligible
                          ? "Safety Review Required"
                          : "Eligible"}
                      </span>
                    </label>
                  );
                })}
              </div>
            </div>
          )}

          {/* STEP 7: Confirmation */}
          {step === 7 && bulkResult && (
            <div className="text-center py-6 space-y-4">
              <div className="w-12 h-12 rounded-full bg-emerald-500/10 text-emerald-500 flex items-center justify-center mx-auto">
                <Radar className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">Repository & Monitors Configured!</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Created <strong>{bulkResult.created_count}</strong> new monitors ({bulkResult.already_monitored_count} already monitored,{" "}
                {bulkResult.failed_count} skipped/failed).
              </p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50 dark:bg-slate-950/60">
          <button
            type="button"
            onClick={() => (step === 1 || step === 7 ? resetAndClose() : setStep(step - 1))}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-300"
          >
            {step === 1 || step === 7 ? "Close" : <><ArrowLeft className="w-3.5 h-3.5" /> Back</>}
          </button>

          {step === 1 && (
            <button
              type="button"
              onClick={() => setStep(2)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
            >
              Next <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}

          {step === 2 && (
            <button
              type="button"
              disabled={loading || (mode === "public" && !repoUrl.trim())}
              onClick={handleImportAndScan}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
              Connect & Scan Repository
            </button>
          )}

          {step === 3 && (
            <button
              type="button"
              disabled={scan?.status === "QUEUED" || scan?.status === "RUNNING"}
              onClick={() => setStep(4)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              Review Endpoints <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}

          {step === 4 && (
            <button
              type="button"
              onClick={() => setStep(5)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
            >
              Configure Deployment URL <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}

          {step === 5 && (
            <button
              type="button"
              disabled={!baseUrl.trim()}
              onClick={() => setStep(6)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              Select Endpoints <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}

          {step === 6 && (
            <button
              type="button"
              disabled={loading}
              onClick={handleSaveDeploymentAndBulkMonitor}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
              Confirm & Create {selectedIds.length} Monitors
            </button>
          )}

          {step === 7 && (
            <button
              type="button"
              onClick={resetAndClose}
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
            >
              Done
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
