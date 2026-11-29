import { useState } from "react";
import {
  Sparkles,
  ShieldCheck,
  Zap,
  ArrowRight,
  CheckCircle2,
  X,
  Radio,
} from "lucide-react";
import { testConnection } from "../api/monitoredApis";

interface OnboardingWizardProps {
  isOpen: boolean;
  onClose: () => void;
  onOpenAddModal: () => void;
}

export default function OnboardingWizard({ isOpen, onClose, onOpenAddModal }: OnboardingWizardProps) {
  const [step, setStep] = useState(1);
  const [testUrl, setTestUrl] = useState("https://httpbin.org/get");
  const [probeResult, setProbeResult] = useState<any>(null);
  const [isProbing, setIsProbing] = useState(false);

  if (!isOpen) return null;

  const handleTestProbe = async () => {
    setIsProbing(true);
    setProbeResult(null);
    try {
      const res = await testConnection({
        url: testUrl,
        method: "GET",
        expected_status_code: 200,
        timeout: 10,
      });
      setProbeResult(res);
    } catch (err: any) {
      setProbeResult({
        reachable: false,
        error_message: err?.response?.data?.detail || "Connection failed or SSRF restriction blocked.",
      });
    } finally {
      setIsProbing(false);
    }
  };

  const steps = [
    { title: "Welcome", desc: "Overview" },
    { title: "Architecture", desc: "Isolation & ML" },
    { title: "Safe Probing", desc: "Live Test" },
    { title: "Alerting", desc: "Webhooks" },
    { title: "Ready", desc: "Launch" },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 w-full max-w-xl shadow-2xl p-6 space-y-6 animate-in fade-in zoom-in-95">
        {/* Header with Steps */}
        <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-4">
          <div className="flex items-center gap-2">
            <span className="p-1.5 rounded-lg bg-violet-100 dark:bg-violet-950 text-violet-600 dark:text-violet-400">
              <Sparkles className="w-4 h-4" />
            </span>
            <span className="text-sm font-bold text-slate-900 dark:text-white">
              Getting Started with PulseAPI
            </span>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 text-sm font-semibold p-1"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Progress Tracker */}
        <div className="flex items-center justify-between gap-1">
          {steps.map((s, idx) => {
            const stepNum = idx + 1;
            const isCompleted = stepNum < step;
            const isCurrent = stepNum === step;
            return (
              <div key={idx} className="flex-1 text-center">
                <div
                  className={`h-1.5 rounded-full transition-all ${
                    isCompleted
                      ? "bg-violet-600"
                      : isCurrent
                      ? "bg-violet-500"
                      : "bg-slate-200 dark:bg-slate-800"
                  }`}
                />
                <span className="text-[10px] text-slate-400 font-medium block mt-1 hidden sm:block">
                  {s.title}
                </span>
              </div>
            );
          })}
        </div>

        {/* STEP 1: Welcome */}
        {step === 1 && (
          <div className="space-y-4 py-2">
            <div className="w-12 h-12 rounded-2xl bg-violet-100 dark:bg-violet-950/60 text-violet-600 dark:text-violet-400 flex items-center justify-center mx-auto">
              <Radio className="w-6 h-6 animate-pulse" />
            </div>
            <div className="text-center space-y-1">
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                Welcome to your API Observability Hub
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
                PulseAPI monitors your critical REST and GraphQL endpoints with sub-minute scheduling, automatic failover detection, and autonomous AI triage.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-3 pt-2">
              <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-xs space-y-1">
                <div className="font-semibold text-slate-800 dark:text-slate-200 flex items-center gap-1.5">
                  <Zap className="w-3.5 h-3.5 text-amber-500" /> High Precision
                </div>
                <p className="text-slate-500 text-[11px]">
                  Async HTTPX engine tracking latency down to the millisecond.
                </p>
              </div>

              <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-xs space-y-1">
                <div className="font-semibold text-slate-800 dark:text-slate-200 flex items-center gap-1.5">
                  <ShieldCheck className="w-3.5 h-3.5 text-emerald-500" /> SSRF Defense
                </div>
                <p className="text-slate-500 text-[11px]">
                  Zero access to internal VPCs, metadata IP (169.254.169.254) or private subnets.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* STEP 2: Architecture & Anomaly Detection */}
        {step === 2 && (
          <div className="space-y-4 py-2">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Isolation Forest & AI Root Cause
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Unlike simple pingers that only alert when your service is 100% dead, PulseAPI uses machine learning to flag gradual latency degradation before users notice.
            </p>

            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-2 text-xs">
              <div className="flex items-center gap-2 font-semibold text-violet-600 dark:text-violet-400">
                <Sparkles className="w-4 h-4" /> Machine Learning Pipeline:
              </div>
              <ul className="space-y-1.5 text-slate-600 dark:text-slate-400 text-[11px]">
                <li>• Scikit-Learn Isolation Forest runs rolling window outlier checks</li>
                <li>• Groq / OpenAI LLM summarizes failure headers and telemetry</li>
                <li>• Step-by-step remediation suggestions generated instantly</li>
              </ul>
            </div>
          </div>
        )}

        {/* STEP 3: Safe Probing Demo */}
        {step === 3 && (
          <div className="space-y-4 py-2">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Test Connection with SSRF Guard
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Try testing an endpoint right now. Our engine validates DNS resolutions and prevents loopback attacks before sending HTTP bytes.
              </p>
            </div>

            <div className="space-y-2">
              <div className="flex gap-2">
                <input
                  type="url"
                  value={testUrl}
                  onChange={(e) => setTestUrl(e.target.value)}
                  className="flex-1 px-3 py-1.5 text-xs font-mono rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white"
                />
                <button
                  onClick={handleTestProbe}
                  disabled={isProbing}
                  className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-violet-600 hover:bg-violet-700 text-white transition disabled:opacity-50"
                >
                  {isProbing ? "Probing..." : "Test"}
                </button>
              </div>

              {probeResult && (
                <div
                  className={`p-3 rounded-xl border text-xs ${
                    probeResult.reachable
                      ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 text-emerald-800 dark:text-emerald-300"
                      : "bg-rose-50 dark:bg-rose-950/40 border-rose-200 text-rose-800 dark:text-rose-300"
                  }`}
                >
                  {probeResult.reachable ? (
                    <div>
                      <strong>✅ Reachable!</strong> Status: {probeResult.status_code} | Latency:{" "}
                      {Math.round(probeResult.response_time_ms || 0)}ms
                    </div>
                  ) : (
                    <div>
                      <strong>❌ Probe Failed:</strong> {probeResult.error_message}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {/* STEP 4: Alerting */}
        {step === 4 && (
          <div className="space-y-4 py-2">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Connect Slack & Discord Webhooks
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Receive notifications where your engineering team lives. You can configure webhook URLs anytime in the <strong>Notifications</strong> tab.
            </p>

            <div className="space-y-2 text-xs">
              <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 flex items-center justify-between">
                <span className="font-semibold text-slate-800 dark:text-slate-200">Slack Webhooks</span>
                <span className="text-[11px] text-emerald-600 dark:text-emerald-400 font-bold">Supported</span>
              </div>
              <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 flex items-center justify-between">
                <span className="font-semibold text-slate-800 dark:text-slate-200">Discord Webhooks</span>
                <span className="text-[11px] text-emerald-600 dark:text-emerald-400 font-bold">Supported</span>
              </div>
              <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 flex items-center justify-between">
                <span className="font-semibold text-slate-800 dark:text-slate-200">SMTP Email Alerts</span>
                <span className="text-[11px] text-emerald-600 dark:text-emerald-400 font-bold">Supported</span>
              </div>
            </div>
          </div>
        )}

        {/* STEP 5: Launch */}
        {step === 5 && (
          <div className="space-y-4 py-2 text-center">
            <div className="w-12 h-12 rounded-2xl bg-emerald-100 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400 flex items-center justify-center mx-auto">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <div className="space-y-1">
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">You are all set!</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
                Ready to configure your first API monitor? Click below to launch the monitor creation modal.
              </p>
            </div>
          </div>
        )}

        {/* Footer Navigation */}
        <div className="flex items-center justify-between pt-4 border-t border-slate-100 dark:border-slate-800">
          {step > 1 ? (
            <button
              onClick={() => setStep(step - 1)}
              className="px-3 py-1.5 text-xs font-medium text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
            >
              Back
            </button>
          ) : (
            <div />
          )}

          {step < 5 ? (
            <button
              onClick={() => setStep(step + 1)}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded-lg bg-violet-600 hover:bg-violet-700 text-white transition shadow-sm"
            >
              Next Step <ArrowRight className="w-3.5 h-3.5" />
            </button>
          ) : (
            <button
              onClick={() => {
                onClose();
                onOpenAddModal();
              }}
              className="inline-flex items-center gap-1.5 px-5 py-2 text-xs font-bold rounded-lg bg-gradient-to-r from-violet-600 to-indigo-600 text-white shadow-sm hover:from-violet-700 hover:to-indigo-700 transition"
            >
              Add First Monitor <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
