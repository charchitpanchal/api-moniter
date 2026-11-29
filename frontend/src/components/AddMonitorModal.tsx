import { useState, useEffect } from "react";
import {
  X,
  Zap,
  CheckCircle,
  AlertCircle,
  FileCode,
  Sliders,
  ShieldAlert,
} from "lucide-react";
import {
  createMonitoredApi,
  testConnection,
  type MonitoredApiCreate,
  type TestConnectionResponse,
} from "../api/monitoredApis";

interface AddMonitorModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

const DRAFT_KEY = "api_monitor_add_draft";

export default function AddMonitorModal({ isOpen, onClose, onSuccess }: AddMonitorModalProps) {
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [method, setMethod] = useState("GET");
  const [expectedStatus, setExpectedStatus] = useState(200);
  const [interval, setInterval_] = useState(60);
  const [timeout, setTimeout_] = useState(5);
  const [headersText, setHeadersText] = useState("");
  const [bodyText, setBodyText] = useState("");

  const [testResult, setTestResult] = useState<TestConnectionResponse | null>(null);
  const [isTesting, setIsTesting] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"general" | "advanced">("general");

  // Restore draft
  useEffect(() => {
    if (isOpen) {
      const saved = localStorage.getItem(DRAFT_KEY);
      if (saved) {
        try {
          const parsed = JSON.parse(saved);
          if (parsed.name) setName(parsed.name);
          if (parsed.url) setUrl(parsed.url);
          if (parsed.method) setMethod(parsed.method);
          if (parsed.expectedStatus) setExpectedStatus(parsed.expectedStatus);
        } catch {}
      }
    }
  }, [isOpen]);

  // Autosave draft
  useEffect(() => {
    if (isOpen && (name || url)) {
      localStorage.setItem(DRAFT_KEY, JSON.stringify({ name, url, method, expectedStatus }));
    }
  }, [name, url, method, expectedStatus, isOpen]);

  if (!isOpen) return null;

  const parseHeaders = (): Record<string, string> | null => {
    if (!headersText.trim()) return null;
    try {
      return JSON.parse(headersText);
    } catch {
      // Try line-by-line key: value
      const lines = headersText.split("\n");
      const obj: Record<string, string> = {};
      for (const line of lines) {
        const idx = line.indexOf(":");
        if (idx > -1) {
          obj[line.slice(0, idx).trim()] = line.slice(idx + 1).trim();
        }
      }
      return Object.keys(obj).length > 0 ? obj : null;
    }
  };

  const parseBody = (): Record<string, any> | null => {
    if (!bodyText.trim()) return null;
    try {
      return JSON.parse(bodyText);
    } catch {
      return null;
    }
  };

  const handleTestConnection = async () => {
    setError(null);
    setTestResult(null);

    if (!url.trim()) {
      setError("Please provide an endpoint URL to test.");
      return;
    }

    setIsTesting(true);
    try {
      const res = await testConnection({
        url: url.trim(),
        method,
        expected_status_code: Number(expectedStatus),
        timeout: Number(timeout),
        headers: parseHeaders(),
        request_body: parseBody(),
      });
      setTestResult(res);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to execute connection probe.");
    } finally {
      setIsTesting(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!name.trim()) {
      setError("Monitor name is required.");
      return;
    }
    if (!url.trim()) {
      setError("URL is required.");
      return;
    }

    setIsSubmitting(true);
    try {
      const payload: MonitoredApiCreate = {
        name: name.trim(),
        url: url.trim(),
        method,
        expected_status_code: Number(expectedStatus),
        monitoring_interval: Number(interval),
        timeout: Number(timeout),
        headers: parseHeaders(),
        request_body: parseBody(),
      };

      await createMonitoredApi(payload);
      localStorage.removeItem(DRAFT_KEY);
      onSuccess?.();
      onClose();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create monitor. Verify URL format and network policies.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const isDestructive = ["POST", "PUT", "PATCH", "DELETE"].includes(method);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs animate-in fade-in duration-150">
      <div className="w-full max-w-2xl bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-indigo-600/10 dark:bg-indigo-500/20 text-indigo-600 dark:text-indigo-400 flex items-center justify-center">
              <Zap className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Create New API Monitor</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">Configure continuous uptime and latency probing</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-lg"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-slate-200 dark:border-slate-800 px-6 gap-6 bg-white dark:bg-slate-900 text-sm font-medium">
          <button
            type="button"
            onClick={() => setActiveTab("general")}
            className={`py-3 border-b-2 flex items-center gap-2 transition ${
              activeTab === "general"
                ? "border-indigo-600 text-indigo-600 dark:text-indigo-400 font-semibold"
                : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            <Sliders className="w-4 h-4" />
            General Setup
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("advanced")}
            className={`py-3 border-b-2 flex items-center gap-2 transition ${
              activeTab === "advanced"
                ? "border-indigo-600 text-indigo-600 dark:text-indigo-400 font-semibold"
                : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            <FileCode className="w-4 h-4" />
            Headers & Payload
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} className="p-6 overflow-y-auto space-y-4 flex-1">
          {error && (
            <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 text-xs text-rose-700 dark:text-rose-400 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {activeTab === "general" ? (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Monitor Name *
                </label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Core Authentication Service"
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white focus:ring-2 focus:ring-indigo-500 outline-none"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Target Endpoint URL *
                </label>
                <div className="flex gap-2">
                  <select
                    value={method}
                    onChange={(e) => setMethod(e.target.value)}
                    className="px-3 py-2 text-sm font-semibold rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-slate-800 dark:text-slate-200 outline-none shrink-0"
                  >
                    <option value="GET">GET</option>
                    <option value="POST">POST</option>
                    <option value="PUT">PUT</option>
                    <option value="PATCH">PATCH</option>
                    <option value="DELETE">DELETE</option>
                    <option value="HEAD">HEAD</option>
                  </select>
                  <input
                    type="url"
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    placeholder="https://api.example.com/health"
                    className="flex-1 px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white focus:ring-2 focus:ring-indigo-500 outline-none"
                    required
                  />
                </div>
              </div>

              {isDestructive && (
                <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/60 text-xs text-amber-700 dark:text-amber-400 flex items-start gap-2">
                  <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>
                    <strong>Notice:</strong> Using mutating HTTP methods ({method}) can modify data on the destination API. Ensure this endpoint is designed for synthetic health checks.
                  </span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Expected Status Code
                  </label>
                  <input
                    type="number"
                    value={expectedStatus}
                    onChange={(e) => setExpectedStatus(Number(e.target.value))}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white outline-none"
                    min="100"
                    max="599"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Probe Interval
                  </label>
                  <select
                    value={interval}
                    onChange={(e) => setInterval_(Number(e.target.value))}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white outline-none"
                  >
                    <option value="15">Every 15 seconds</option>
                    <option value="30">Every 30 seconds</option>
                    <option value="60">Every 1 minute</option>
                    <option value="300">Every 5 minutes</option>
                    <option value="600">Every 10 minutes</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Timeout (seconds)
                  </label>
                  <input
                    type="number"
                    value={timeout}
                    onChange={(e) => setTimeout_(Number(e.target.value))}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white outline-none"
                    min="1"
                    max="30"
                  />
                </div>
              </div>

              {/* Probe Test Result Box */}
              <div className="pt-2">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Live Probe Verification
                  </span>
                  <button
                    type="button"
                    onClick={handleTestConnection}
                    disabled={isTesting || !url.trim()}
                    className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:text-indigo-700 underline disabled:opacity-50"
                  >
                    {isTesting ? "Probing..." : "Test Connection Now"}
                  </button>
                </div>

                {testResult && (
                  <div
                    className={`p-3 rounded-lg border text-xs flex items-center justify-between ${
                      testResult.success
                        ? "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300"
                        : "bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-300"
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      {testResult.success ? (
                        <CheckCircle className="w-4 h-4 text-emerald-600" />
                      ) : (
                        <AlertCircle className="w-4 h-4 text-rose-600" />
                      )}
                      <span>
                        Status: <strong>{testResult.status_code || "N/A"}</strong>
                        {testResult.error_message && ` — ${testResult.error_message}`}
                      </span>
                    </div>
                    {testResult.response_time && (
                      <span className="font-mono font-semibold">{testResult.response_time} ms</span>
                    )}
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Custom Request Headers (JSON or Key: Value)
                </label>
                <textarea
                  value={headersText}
                  onChange={(e) => setHeadersText(e.target.value)}
                  placeholder={`{"Authorization": "Bearer token", "X-Custom": "value"}`}
                  rows={4}
                  className="w-full p-2.5 font-mono text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Request Payload (JSON Body)
                </label>
                <textarea
                  value={bodyText}
                  onChange={(e) => setBodyText(e.target.value)}
                  placeholder={`{"query": "healthcheck", "probe": true}`}
                  rows={5}
                  className="w-full p-2.5 font-mono text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white outline-none"
                />
              </div>
            </div>
          )}

          {/* Footer Actions */}
          <div className="pt-4 border-t border-slate-200 dark:border-slate-800 flex justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-xs font-semibold rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-5 py-2 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white transition disabled:opacity-50 shadow-xs"
            >
              {isSubmitting ? "Creating Monitor..." : "Save Monitor"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
