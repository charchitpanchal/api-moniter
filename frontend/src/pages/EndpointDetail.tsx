import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ExternalLink,
  Play,
  Save,
  ShieldAlert,
  CheckCircle2,
  AlertTriangle,
  Activity,
  History,
} from "lucide-react";
import AppLayout from "../components/AppLayout";
import {
  getDiscoveredEndpoint,
  getEndpointHistory,
  configureEndpoint,
  testEndpointConnection,
  createMonitorFromEndpoint,
} from "../api/discovery";
import { listEnvironments } from "../api/repositories";
import { formatTimeAgo } from "../lib/utils";

export default function EndpointDetail() {
  const { id } = useParams<{ id: string }>();
  const epId = Number(id);
  const queryClient = useQueryClient();

  const { data: ep, isLoading } = useQuery({
    queryKey: ["discovered-endpoint", epId],
    queryFn: () => getDiscoveredEndpoint(epId),
    enabled: !!epId,
  });

  const { data: history = [] } = useQuery({
    queryKey: ["endpoint-history", epId],
    queryFn: () => getEndpointHistory(epId),
    enabled: !!epId,
  });

  const { data: envs = [] } = useQuery({
    queryKey: ["repository-envs", ep?.repository_id],
    queryFn: () => listEnvironments(ep!.repository_id),
    enabled: !!ep?.repository_id,
  });

  const [selectedEnvId, setSelectedEnvId] = useState<string>("");
  const [pathParams, setPathParams] = useState<Record<string, string>>({});
  const [expectedStatus, setExpectedStatus] = useState<number>(200);
  const [authorizeUnsafe, setAuthorizeUnsafe] = useState(false);
  const [testResult, setTestResult] = useState<any | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (ep) {
      setPathParams(ep.custom_config?.path_params || {});
      setExpectedStatus(ep.custom_config?.expected_status_code || ep.expected_status_codes?.[0] || 200);
      setAuthorizeUnsafe(Boolean(ep.custom_config?.authorize_unsafe_method));
    }
  }, [ep]);

  useEffect(() => {
    if (envs.length > 0 && !selectedEnvId) {
      setSelectedEnvId(String(envs[0].id));
    }
  }, [envs, selectedEnvId]);

  if (isLoading || !ep) {
    return (
      <AppLayout>
        <div className="p-10 text-center text-sm text-slate-500">Loading endpoint details...</div>
      </AppLayout>
    );
  }

  const isUnsafe = !["GET", "HEAD"].includes(ep.http_method.toUpperCase()) || ep.is_sensitive;
  const requiredPathParams = (ep.required_parameters || []).filter((p) => p.in === "path");

  const handleSaveConfig = async () => {
    setBusy(true);
    setActionMsg(null);
    try {
      await configureEndpoint(ep.id, {
        path_params: pathParams,
        expected_status_code: expectedStatus,
        authorize_unsafe_method: authorizeUnsafe,
      });
      setActionMsg("Configuration saved.");
      queryClient.invalidateQueries({ queryKey: ["discovered-endpoint", epId] });
    } catch (err: any) {
      setActionMsg(err.response?.data?.detail || "Failed to save configuration.");
    } finally {
      setBusy(false);
    }
  };

  const handleTest = async () => {
    setBusy(true);
    setTestResult(null);
    try {
      const res = await testEndpointConnection(ep.id, {
        environment_id: selectedEnvId ? Number(selectedEnvId) : undefined,
        path_params: pathParams,
        expected_status_code: expectedStatus,
        authorize_unsafe_method: authorizeUnsafe,
      });
      setTestResult(res);
    } catch (err: any) {
      setTestResult({
        success: false,
        error_message: err.response?.data?.detail || "Connection test failed.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleStartMonitoring = async () => {
    if (!selectedEnvId) {
      setActionMsg("Please configure a deployment environment URL for this repository first.");
      return;
    }
    setBusy(true);
    setActionMsg(null);
    try {
      await configureEndpoint(ep.id, {
        path_params: pathParams,
        expected_status_code: expectedStatus,
        authorize_unsafe_method: authorizeUnsafe,
      });
      const res = await createMonitorFromEndpoint(ep.id, {
        environment_id: Number(selectedEnvId),
        expected_status_code: expectedStatus,
        authorize_unsafe_method: authorizeUnsafe,
      });
      setActionMsg(`Monitor active: ${res.name}`);
      queryClient.invalidateQueries({ queryKey: ["discovered-endpoint", epId] });
      queryClient.invalidateQueries({ queryKey: ["monitored-apis"] });
    } catch (err: any) {
      setActionMsg(err.response?.data?.detail || "Could not start monitoring.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppLayout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              to="/discovery"
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800"
            >
              <ArrowLeft className="w-4 h-4" />
            </Link>
            <div>
              <div className="flex items-center gap-2.5">
                <span className="px-2.5 py-0.5 rounded-lg bg-indigo-600 text-white font-mono text-xs font-bold">
                  {ep.http_method}
                </span>
                <h2 className="text-lg font-mono font-bold text-slate-900 dark:text-white">{ep.path}</h2>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                {ep.repository_name} • {ep.framework} • {ep.discovery_method} ({ep.confidence} confidence)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {ep.repository_url && ep.source_file && (
              <a
                href={`${ep.repository_url}/blob/${ep.branch || "main"}/${ep.source_file}${
                  ep.source_line ? `#L${ep.source_line}` : ""
                }`}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200"
              >
                <ExternalLink className="w-3.5 h-3.5" /> Open in GitHub
              </a>
            )}
            {ep.monitored_api_id ? (
              <Link
                to={`/apis/${ep.monitored_api_id}`}
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
              >
                <Activity className="w-3.5 h-3.5" /> View Monitoring Analytics
              </Link>
            ) : (
              <button
                onClick={handleStartMonitoring}
                disabled={busy || !selectedEnvId}
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5" /> Start Monitoring
              </button>
            )}
          </div>
        </div>

        {ep.confidence_reason && (
          <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-700 dark:text-amber-300 flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{ep.confidence_reason}</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Configuration & Live Test */}
          <div className="lg:col-span-2 space-y-5">
            <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Endpoint Configuration & Connection Test</h3>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-400 mb-1">
                    Deployment Environment
                  </label>
                  <select
                    value={selectedEnvId}
                    onChange={(e) => setSelectedEnvId(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                  >
                    {envs.length === 0 && <option value="">No environment URL configured</option>}
                    {envs.map((env) => (
                      <option key={env.id} value={env.id}>
                        {env.name} ({env.base_url})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-400 mb-1">
                    Expected HTTP Status Code
                  </label>
                  <input
                    type="number"
                    value={expectedStatus}
                    onChange={(e) => setExpectedStatus(Number(e.target.value))}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                  />
                </div>
              </div>

              {requiredPathParams.length > 0 && (
                <div className="space-y-2 pt-2">
                  <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">Required Path Parameters</p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {requiredPathParams.map((p) => (
                      <div key={p.name}>
                        <label className="block text-[11px] font-mono text-slate-500 mb-1">{`{${p.name}}`}</label>
                        <input
                          type="text"
                          value={pathParams[p.name] || ""}
                          onChange={(e) => setPathParams({ ...pathParams, [p.name]: e.target.value })}
                          placeholder={`Enter test ${p.name}`}
                          className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white"
                        />
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {isUnsafe && (
                <label className="flex items-start gap-2.5 p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs text-rose-700 dark:text-rose-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={authorizeUnsafe}
                    onChange={(e) => setAuthorizeUnsafe(e.target.checked)}
                    className="mt-0.5 rounded border-rose-400 text-rose-600"
                  />
                  <div>
                    <p className="font-bold flex items-center gap-1">
                      <ShieldAlert className="w-3.5 h-3.5" /> Explicit Authorization Required
                    </p>
                    <p className="text-[11px] opacity-90">
                      This endpoint uses {ep.http_method} or matches a sensitive path. Confirm it is safe to probe against the selected environment.
                    </p>
                  </div>
                </label>
              )}

              <div className="flex flex-wrap items-center gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={handleSaveConfig}
                  disabled={busy}
                  className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200"
                >
                  <Save className="w-3.5 h-3.5" /> Save Configuration
                </button>
                <button
                  type="button"
                  onClick={handleTest}
                  disabled={busy || !selectedEnvId}
                  className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-900 dark:bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold disabled:opacity-50"
                >
                  <Play className="w-3.5 h-3.5" /> Test Connection
                </button>
              </div>

              {actionMsg && <p className="text-xs text-indigo-600 dark:text-indigo-400 font-medium">{actionMsg}</p>}

              {testResult && (
                <div
                  className={`p-3.5 rounded-xl border text-xs flex items-start gap-2.5 ${
                    testResult.success
                      ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-300"
                      : "bg-rose-500/10 border-rose-500/30 text-rose-700 dark:text-rose-300"
                  }`}
                >
                  {testResult.success ? (
                    <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                  ) : (
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  )}
                  <div>
                    <p className="font-bold">
                      {testResult.success ? "Connection Succeeded" : "Connection Failed"} — Status:{" "}
                      {testResult.status_code ?? "N/A"} ({testResult.response_time_ms ?? 0} ms)
                    </p>
                    {testResult.tested_url && <p className="font-mono text-[11px] mt-0.5">{testResult.tested_url}</p>}
                    {testResult.error_message && <p className="mt-0.5">{testResult.error_message}</p>}
                  </div>
                </div>
              )}
            </div>

            {/* Contract & Schema */}
            <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Extracted Contract Metadata</h3>
              <div className="text-xs text-slate-600 dark:text-slate-400 space-y-2">
                <p>
                  <strong>Source File:</strong>{" "}
                  <code>
                    {ep.source_file || "N/A"}
                    {ep.source_line ? `:${ep.source_line}` : ""}
                  </code>
                </p>
                <p>
                  <strong>Auth Requirements:</strong>{" "}
                  {ep.auth_requirements?.length ? ep.auth_requirements.join(", ") : "None detected"}
                </p>
                {ep.description && (
                  <p>
                    <strong>Description:</strong> {ep.description}
                  </p>
                )}
              </div>
              {ep.request_body_schema && (
                <div>
                  <p className="text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">Request Body Schema</p>
                  <pre className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 text-[11px] overflow-x-auto text-slate-800 dark:text-slate-200">
                    {JSON.stringify(ep.request_body_schema, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          </div>

          {/* Change History */}
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4 h-fit">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <History className="w-4 h-4 text-indigo-500" /> Endpoint Change History
            </h3>
            {history.length === 0 ? (
              <p className="text-xs text-slate-500">No change history recorded.</p>
            ) : (
              <div className="space-y-3">
                {history.map((h) => (
                  <div key={h.id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-indigo-600 dark:text-indigo-400">{h.change_type}</span>
                      <span className="text-[11px] text-slate-500">{formatTimeAgo(h.changed_at)}</span>
                    </div>
                    {h.commit_sha && <p className="font-mono text-[11px] text-slate-500">commit {h.commit_sha.slice(0, 7)}</p>}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </AppLayout>
  );
}
