import { Link } from "react-router-dom";
import {
  Zap,
  Activity,
  ShieldCheck,
  Brain,
  Bell,
  ArrowRight,
  ChevronDown,
  Cpu,
  BarChart3,
} from "lucide-react";
import { useState } from "react";

export default function Landing() {
  const [openFaq, setOpenFaq] = useState<number | null>(null);

  const faqs = [
    {
      q: "How does the monitoring engine probe APIs?",
      a: "Our distributed scheduler runs asynchronous HTTP/HTTPS checks with configurable intervals (10s to 24h), timeout limits, and automated retries with exponential backoff before declaring an outage.",
    },
    {
      q: "How does the AI root-cause analysis work?",
      a: "When an outage or high failure threshold is reached, our LLM provider (Groq/OpenAI) analyzes sanitized HTTP headers, status codes, and error traces to generate actionable remediation steps without exposing credentials.",
    },
    {
      q: "What is Isolation Forest anomaly detection?",
      a: "We train an unsupervised machine learning model on recent latency history to catch performance degradation and latency spikes before they turn into full outages.",
    },
    {
      q: "How is security and SSRF prevented?",
      a: "Every target endpoint is strictly validated against private IP ranges (RFC1918), loopbacks, carrier-grade NAT, and cloud metadata services (e.g. AWS 169.254.169.254) before execution.",
    },
  ];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 selection:bg-indigo-500 selection:text-white">
      {/* Top Navbar */}
      <nav className="border-b border-slate-800/80 bg-slate-950/80 backdrop-blur-md sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white shadow-md">
              <Zap className="w-4 h-4 fill-white" />
            </div>
            <span className="font-bold text-lg tracking-tight text-white">API Monitor</span>
          </div>

          <div className="hidden md:flex items-center gap-8 text-sm text-slate-400">
            <a href="#features" className="hover:text-white transition">Features</a>
            <a href="#how-it-works" className="hover:text-white transition">Architecture</a>
            <a href="#faq" className="hover:text-white transition">FAQ</a>
          </div>

          <div className="flex items-center gap-4">
            <Link
              to="/login"
              className="text-sm font-medium text-slate-300 hover:text-white transition"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="text-sm font-semibold bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-2 rounded-lg transition shadow-xs"
            >
              Start Monitoring
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="pt-24 pb-20 px-6 max-w-5xl mx-auto text-center">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-indigo-500/30 bg-indigo-500/10 text-indigo-400 text-xs font-semibold mb-8">
          <Activity className="w-3.5 h-3.5 text-indigo-400 animate-pulse" />
          <span>Production-Ready API Observability & AI Incident Triage</span>
        </div>

        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-white mb-6 leading-tight">
          Detect API outages before <br className="hidden sm:inline" />
          your users ever notice.
        </h1>

        <p className="text-lg sm:text-xl text-slate-400 max-w-2xl mx-auto mb-10 leading-relaxed">
          Continuous uptime verification, millisecond latency tracking, machine learning anomaly detection, and automated AI root-cause diagnosis in one developer platform.
        </p>

        <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
          <Link
            to="/register"
            className="w-full sm:w-auto flex items-center justify-center gap-2 bg-indigo-600 hover:bg-indigo-500 text-white font-semibold px-6 py-3.5 rounded-xl transition text-sm shadow-lg shadow-indigo-600/25"
          >
            <span>Get Started for Free</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
          <Link
            to="/login"
            className="w-full sm:w-auto px-6 py-3.5 rounded-xl border border-slate-800 bg-slate-900/60 hover:bg-slate-800/80 text-slate-300 hover:text-white font-semibold transition text-sm"
          >
            Live Demo Access
          </Link>
        </div>

        {/* Dashboard Preview Frame */}
        <div className="mt-16 rounded-2xl border border-slate-800 bg-slate-900/90 shadow-2xl p-4 sm:p-6 text-left overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-800 pb-4 mb-6">
            <div className="flex items-center gap-2">
              <span className="w-3 h-3 rounded-full bg-rose-500/80 inline-block" />
              <span className="w-3 h-3 rounded-full bg-amber-500/80 inline-block" />
              <span className="w-3 h-3 rounded-full bg-emerald-500/80 inline-block" />
              <span className="ml-3 text-xs font-mono text-slate-400">api-monitor.local/dashboard</span>
            </div>
            <div className="flex items-center gap-2 text-xs text-emerald-400 bg-emerald-500/10 px-2.5 py-1 rounded-full border border-emerald-500/20">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping" />
              <span>Engine Healthy</span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
            <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800">
              <span className="text-xs text-slate-400">Total Probes</span>
              <p className="text-2xl font-bold text-white mt-1">12</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800">
              <span className="text-xs text-emerald-400">Uptime</span>
              <p className="text-2xl font-bold text-emerald-400 mt-1">99.98%</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800">
              <span className="text-xs text-indigo-400">Avg Latency</span>
              <p className="text-2xl font-bold text-indigo-400 mt-1">42 ms</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800">
              <span className="text-xs text-slate-400">Active Outages</span>
              <p className="text-2xl font-bold text-slate-300 mt-1">0</p>
            </div>
          </div>

          <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800 flex items-center justify-between text-xs text-slate-400">
            <div className="flex items-center gap-3">
              <Activity className="w-4 h-4 text-indigo-400" />
              <span>Real-time health check probes running with zero downtime</span>
            </div>
            <span className="font-mono text-slate-500">FastAPI + AsyncIOScheduler</span>
          </div>
        </div>
      </section>

      {/* Core Features */}
      <section id="features" className="py-20 border-t border-slate-800/80 bg-slate-900/30 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center max-w-2xl mx-auto mb-16">
            <h2 className="text-3xl font-bold text-white mb-3">Engineered for Reliability</h2>
            <p className="text-slate-400 text-sm">Everything required to run resilient production APIs without false alarms.</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800/80 hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-indigo-500/10 text-indigo-400 flex items-center justify-center mb-4">
                <Activity className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white mb-2">High-Frequency Health Probing</h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Probe endpoints with HTTP GET, POST, PUT, DELETE, or HEAD methods. Set custom timeouts, custom headers, and expected HTTP status codes.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800/80 hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-violet-500/10 text-violet-400 flex items-center justify-center mb-4">
                <Brain className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white mb-2">AI Root-Cause Diagnosis</h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                When a sustained outage occurs, our LLM engine analyzes error traces and historical telemetry to pinpoint probable causes and suggest actionable fixes.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800/80 hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-amber-500/10 text-amber-400 flex items-center justify-center mb-4">
                <Cpu className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white mb-2">Isolation Forest ML Detection</h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Machine learning model automatically flags statistically abnormal latency spikes before server timeouts turn into customer-facing incidents.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800/80 hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-emerald-500/10 text-emerald-400 flex items-center justify-center mb-4">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white mb-2">Hardened SSRF Protection</h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                DNS rebinding protection, RFC1918 subnet blocking, cloud metadata rejection, and redirect re-validation protect against internal network probing.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800/80 hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-rose-500/10 text-rose-400 flex items-center justify-center mb-4">
                <Bell className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white mb-2">Multi-Channel Incident Alerts</h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Receive immediate email notices, in-app alerts, and Slack/Discord webhook broadcasts with automatic alert cooldowns to avoid notification storms.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-slate-950 border border-slate-800/80 hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-cyan-500/10 text-cyan-400 flex items-center justify-center mb-4">
                <BarChart3 className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white mb-2">P50 / P95 / P99 Analytics</h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Detailed percentiles and interactive Recharts visualizations display historical performance trends and permit CSV report exports.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* How it Works */}
      <section id="how-it-works" className="py-20 px-6 max-w-5xl mx-auto">
        <div className="text-center max-w-xl mx-auto mb-16">
          <h2 className="text-3xl font-bold text-white mb-3">How It Works</h2>
          <p className="text-slate-400 text-sm">Three simple steps to complete API reliability.</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          <div className="flex flex-col items-start p-6 rounded-2xl bg-slate-900/40 border border-slate-800">
            <span className="text-xs font-mono font-bold text-indigo-400 mb-3">01 / CONFIGURE</span>
            <h4 className="text-base font-bold text-white mb-2">Add your API endpoint</h4>
            <p className="text-xs text-slate-400">
              Input URL, method, interval, headers, and test the connection with a live probe before activating.
            </p>
          </div>

          <div className="flex flex-col items-start p-6 rounded-2xl bg-slate-900/40 border border-slate-800">
            <span className="text-xs font-mono font-bold text-indigo-400 mb-3">02 / MONITOR</span>
            <h4 className="text-base font-bold text-white mb-2">Automated probe checks</h4>
            <p className="text-xs text-slate-400">
              APScheduler executes concurrent probes, records latencies, and feeds metrics into Scikit-learn anomaly detection.
            </p>
          </div>

          <div className="flex flex-col items-start p-6 rounded-2xl bg-slate-900/40 border border-slate-800">
            <span className="text-xs font-mono font-bold text-indigo-400 mb-3">03 / RESOLVE</span>
            <h4 className="text-base font-bold text-white mb-2">AI-driven triage</h4>
            <p className="text-xs text-slate-400">
              Receive alerts immediately, review plain-English AI explanations, and verify auto-recovery resolution times.
            </p>
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section id="faq" className="py-20 border-t border-slate-800/80 bg-slate-900/20 px-6">
        <div className="max-w-3xl mx-auto">
          <h2 className="text-3xl font-bold text-white text-center mb-12">Frequently Asked Questions</h2>
          <div className="space-y-4">
            {faqs.map((faq, i) => (
              <div key={i} className="border border-slate-800 rounded-xl bg-slate-950 overflow-hidden">
                <button
                  onClick={() => setOpenFaq(openFaq === i ? null : i)}
                  className="w-full flex items-center justify-between p-5 text-left text-sm font-semibold text-slate-200 hover:text-white"
                >
                  <span>{faq.q}</span>
                  <ChevronDown className={`w-4 h-4 text-slate-400 transition-transform ${openFaq === i ? "rotate-180" : ""}`} />
                </button>
                {openFaq === i && (
                  <div className="px-5 pb-5 text-xs text-slate-400 leading-relaxed border-t border-slate-900 pt-3">
                    {faq.a}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Bottom CTA */}
      <section className="py-20 px-6 text-center max-w-4xl mx-auto">
        <h2 className="text-3xl sm:text-4xl font-extrabold text-white mb-4">
          Ready to level up your API observability?
        </h2>
        <p className="text-slate-400 text-sm max-w-xl mx-auto mb-8">
          Deploy reliable monitoring in minutes. No credit card required.
        </p>
        <Link
          to="/register"
          className="inline-flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 text-white font-semibold px-8 py-3.5 rounded-xl transition shadow-lg shadow-indigo-600/30 text-sm"
        >
          <span>Create Free Account</span>
          <ArrowRight className="w-4 h-4" />
        </Link>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-800 py-8 px-6 text-center text-xs text-slate-500">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Zap className="w-3.5 h-3.5 text-indigo-500" />
            <span className="font-semibold text-slate-400">API Monitor SaaS Platform</span>
          </div>
          <div className="flex gap-6">
            <Link to="/privacy" className="hover:text-slate-300 transition">Privacy Policy</Link>
            <Link to="/terms" className="hover:text-slate-300 transition">Terms of Service</Link>
            <Link to="/login" className="hover:text-slate-300 transition">Sign In</Link>
          </div>
          <p>© {new Date().getFullYear()} API Monitor. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}
