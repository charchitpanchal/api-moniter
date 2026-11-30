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
import ThemeToggle from "../components/ThemeToggle";

export default function Landing() {
  const [openFaq, setOpenFaq] = useState<number | null>(null);

  const faqs = [
    {
      q: "How does the monitoring engine probe APIs?",
      a: "Our distributed scheduler runs asynchronous HTTP/HTTPS checks with configurable intervals (10s to 24h), timeout limits, and automated retries with exponential backoff before declaring an outage.",
    },
    {
      q: "How does the AI root-cause analysis work?",
      a: "When an outage occurs, our LLM engine analyzes sanitized HTTP status codes, headers, and error patterns to generate plain-English explanations and step-by-step remediation advice without exposing sensitive request bodies.",
    },
    {
      q: "What is Isolation Forest anomaly detection?",
      a: "We run Scikit-Learn's unsupervised Isolation Forest algorithm over rolling response time windows to flag statistical latency spikes and gradual performance degradation before services fully crash.",
    },
    {
      q: "How is Server-Side Request Forgery (SSRF) prevented?",
      a: "Every target endpoint is pre-validated against private subnets (RFC1918), loopback addresses, carrier-grade NAT, and cloud metadata services (e.g. AWS 169.254.169.254) before socket connection.",
    },
    {
      q: "Which notification channels are supported?",
      a: "Outage alerts and recovery notices can be dispatched via SMTP Email (Gmail or custom mail server), Slack incoming webhooks, Discord webhooks, and in-app notifications.",
    },
  ];

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 transition-colors duration-200">
      {/* Top Navbar */}
      <nav className="border-b border-slate-200/80 dark:border-slate-800/80 bg-white/80 dark:bg-slate-950/80 backdrop-blur-md sticky top-0 z-40 transition-colors">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white shadow-xs">
              <Zap className="w-4 h-4 fill-white" />
            </div>
            <span className="font-bold text-lg tracking-tight text-slate-900 dark:text-white">PulseAPI</span>
          </div>

          <div className="hidden md:flex items-center gap-8 text-sm text-slate-600 dark:text-slate-400 font-medium">
            <a href="#features" className="hover:text-slate-900 dark:hover:text-white transition">Features</a>
            <a href="#how-it-works" className="hover:text-slate-900 dark:hover:text-white transition">How it Works</a>
            <a href="#faq" className="hover:text-slate-900 dark:hover:text-white transition">FAQ</a>
          </div>

          <div className="flex items-center gap-3">
            <ThemeToggle variant="icon" />

            <Link
              to="/login"
              className="text-sm font-medium text-slate-700 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white transition px-2 py-1"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="text-sm font-semibold bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 rounded-lg transition shadow-xs"
            >
              Get Started
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="pt-20 pb-16 px-6 max-w-5xl mx-auto text-center">
        <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full border border-indigo-200 dark:border-indigo-500/30 bg-indigo-50 dark:bg-indigo-500/10 text-indigo-700 dark:text-indigo-400 text-xs font-semibold mb-8">
          <Activity className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400 animate-pulse" />
          <span>Intelligent API Monitoring & AI Incident Triage</span>
        </div>

        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-slate-900 dark:text-white mb-6 leading-tight">
          Detect API outages before <br className="hidden sm:inline" />
          your customers notice.
        </h1>

        <p className="text-lg sm:text-xl text-slate-600 dark:text-slate-400 max-w-2xl mx-auto mb-10 leading-relaxed">
          High-precision uptime checks, sub-second latency analytics, machine learning anomaly detection, and automated AI root-cause analysis—all in one developer platform.
        </p>

        <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
          <Link
            to="/register"
            className="w-full sm:w-auto flex items-center justify-center gap-2 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold px-6 py-3.5 rounded-xl transition text-sm shadow-md shadow-indigo-600/20"
          >
            <span>Start Free Monitoring</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
          <Link
            to="/login"
            className="w-full sm:w-auto px-6 py-3.5 rounded-xl border border-slate-300 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 font-semibold transition text-sm shadow-xs"
          >
            Sign In to Dashboard
          </Link>
        </div>

        {/* Dashboard Preview Frame */}
        <div className="mt-16 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xl p-4 sm:p-6 text-left overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-4 mb-6">
            <div className="flex items-center gap-2">
              <span className="w-3 h-3 rounded-full bg-rose-500/80 inline-block" />
              <span className="w-3 h-3 rounded-full bg-amber-500/80 inline-block" />
              <span className="w-3 h-3 rounded-full bg-emerald-500/80 inline-block" />
              <span className="ml-3 text-xs font-mono text-slate-500 dark:text-slate-400">pulseapi.local/dashboard</span>
            </div>
            <div className="flex items-center gap-2 text-xs text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-500/10 px-2.5 py-1 rounded-full border border-emerald-200 dark:border-emerald-500/20 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-ping" />
              <span>Engine Active</span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200/80 dark:border-slate-800">
              <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">Configured Endpoints</span>
              <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">12</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200/80 dark:border-slate-800">
              <span className="text-xs text-emerald-600 dark:text-emerald-400 font-medium">Availability</span>
              <p className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 mt-1">99.98%</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200/80 dark:border-slate-800">
              <span className="text-xs text-indigo-600 dark:text-indigo-400 font-medium">P50 Latency</span>
              <p className="text-2xl font-bold text-indigo-600 dark:text-indigo-400 mt-1">42 ms</p>
            </div>
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200/80 dark:border-slate-800">
              <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">Active Incidents</span>
              <p className="text-2xl font-bold text-slate-700 dark:text-slate-300 mt-1">0</p>
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200/80 dark:border-slate-800 flex items-center justify-between text-xs text-slate-600 dark:text-slate-400">
            <div className="flex items-center gap-2.5">
              <Activity className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
              <span>Continuous synthetic checks with automated retry policies</span>
            </div>
            <span className="text-[11px] font-mono text-slate-400 dark:text-slate-500 hidden sm:inline">
              *Illustrative Dashboard Preview
            </span>
          </div>
        </div>
      </section>

      {/* Core Features */}
      <section id="features" className="py-20 border-t border-slate-200/80 dark:border-slate-800/80 bg-white/50 dark:bg-slate-900/30 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center max-w-2xl mx-auto mb-16">
            <h2 className="text-3xl font-bold text-slate-900 dark:text-white mb-3">Engineered for Reliability</h2>
            <p className="text-slate-600 dark:text-slate-400 text-sm">
              Comprehensive API observability stack built for modern engineering teams.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="p-6 rounded-2xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800/80 shadow-xs hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-indigo-50 dark:bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 flex items-center justify-center mb-4">
                <Activity className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mb-2">High-Precision HTTP Probing</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                Async HTTPX engine monitors REST and GraphQL endpoints with custom headers, status code validation, and exponential backoff retry cycles.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800/80 shadow-xs hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-violet-50 dark:bg-violet-500/10 text-violet-600 dark:text-violet-400 flex items-center justify-center mb-4">
                <Brain className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mb-2">AI Root-Cause Analysis</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                When outages occur, the LLM diagnostics engine analyzes telemetry, error codes, and headers to propose probable root causes and fixes.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800/80 shadow-xs hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-amber-50 dark:bg-amber-500/10 text-amber-600 dark:text-amber-400 flex items-center justify-center mb-4">
                <Cpu className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mb-2">Isolation Forest ML Detection</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                Scikit-Learn machine learning model evaluates rolling latency distributions to detect statistically abnormal response spikes early.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800/80 shadow-xs hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-emerald-50 dark:bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center mb-4">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mb-2">Hardened SSRF Defense</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                Multi-layer outbound validation blocks loopbacks, private subnets (RFC1918), carrier NAT, and cloud metadata services.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800/80 shadow-xs hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-rose-50 dark:bg-rose-500/10 text-rose-600 dark:text-rose-400 flex items-center justify-center mb-4">
                <Bell className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mb-2">Multi-Channel Alerting</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                Instant outage and recovery notifications routed to SMTP Email, Slack Webhooks, Discord Webhooks, and In-App alert feeds.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800/80 shadow-xs hover:border-indigo-500/40 transition">
              <div className="w-10 h-10 rounded-xl bg-cyan-50 dark:bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 flex items-center justify-center mb-4">
                <BarChart3 className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mb-2">P50 / P95 / P99 Percentiles</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                Detailed latency percentiles and interactive Recharts visualizations display performance trends with formula-safe CSV exports.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* How it Works */}
      <section id="how-it-works" className="py-20 px-6 max-w-5xl mx-auto">
        <div className="text-center max-w-xl mx-auto mb-16">
          <h2 className="text-3xl font-bold text-slate-900 dark:text-white mb-3">How It Works</h2>
          <p className="text-slate-600 dark:text-slate-400 text-sm">Three straightforward steps to complete API reliability.</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          <div className="flex flex-col items-start p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xs">
            <span className="text-xs font-mono font-bold text-indigo-600 dark:text-indigo-400 mb-3">01 / CONFIGURE</span>
            <h4 className="text-base font-bold text-slate-900 dark:text-white mb-2">Add Your Endpoint</h4>
            <p className="text-xs text-slate-600 dark:text-slate-400">
              Specify your URL, method, interval, and expected status codes. Verify connectivity with a live probe before saving.
            </p>
          </div>

          <div className="flex flex-col items-start p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xs">
            <span className="text-xs font-mono font-bold text-indigo-600 dark:text-indigo-400 mb-3">02 / MONITOR</span>
            <h4 className="text-base font-bold text-slate-900 dark:text-white mb-2">Automated Checks</h4>
            <p className="text-xs text-slate-600 dark:text-slate-400">
              APScheduler executes concurrent probes, records latencies, and feeds metrics into Scikit-Learn anomaly models.
            </p>
          </div>

          <div className="flex flex-col items-start p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xs">
            <span className="text-xs font-mono font-bold text-indigo-600 dark:text-indigo-400 mb-3">03 / RESOLVE</span>
            <h4 className="text-base font-bold text-slate-900 dark:text-white mb-2">AI-Assisted Triage</h4>
            <p className="text-xs text-slate-600 dark:text-slate-400">
              Receive alerts immediately, review plain-English AI explanations, and verify auto-recovery resolution times.
            </p>
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section id="faq" className="py-20 border-t border-slate-200/80 dark:border-slate-800/80 bg-slate-50 dark:bg-slate-900/20 px-6">
        <div className="max-w-3xl mx-auto">
          <h2 className="text-3xl font-bold text-slate-900 dark:text-white text-center mb-12">Frequently Asked Questions</h2>
          <div className="space-y-4">
            {faqs.map((faq, i) => (
              <div key={i} className="border border-slate-200 dark:border-slate-800 rounded-xl bg-white dark:bg-slate-950 overflow-hidden shadow-xs">
                <button
                  onClick={() => setOpenFaq(openFaq === i ? null : i)}
                  className="w-full flex items-center justify-between p-5 text-left text-sm font-semibold text-slate-900 dark:text-slate-200 hover:text-indigo-600 dark:hover:text-white transition"
                >
                  <span>{faq.q}</span>
                  <ChevronDown className={`w-4 h-4 text-slate-400 transition-transform ${openFaq === i ? "rotate-180" : ""}`} />
                </button>
                {openFaq === i && (
                  <div className="px-5 pb-5 text-xs text-slate-600 dark:text-slate-400 leading-relaxed border-t border-slate-100 dark:border-slate-900 pt-3">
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
        <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 dark:text-white mb-4">
          Ready to level up your API observability?
        </h2>
        <p className="text-slate-600 dark:text-slate-400 text-sm max-w-xl mx-auto mb-8">
          Configure synthetic monitoring in minutes. Real-time telemetry, automated triage, and developer-first design.
        </p>
        <Link
          to="/register"
          className="inline-flex items-center gap-2 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold px-8 py-3.5 rounded-xl transition shadow-md shadow-indigo-600/20 text-sm"
        >
          <span>Create Free Account</span>
          <ArrowRight className="w-4 h-4" />
        </Link>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 dark:border-slate-800 py-8 px-6 text-center text-xs text-slate-500">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Zap className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400" />
            <span className="font-semibold text-slate-700 dark:text-slate-400">PulseAPI Monitoring Platform</span>
          </div>
          <div className="flex gap-6">
            <Link to="/privacy" className="hover:text-slate-900 dark:hover:text-slate-300 transition">Privacy Policy</Link>
            <Link to="/terms" className="hover:text-slate-900 dark:hover:text-slate-300 transition">Terms of Service</Link>
            <Link to="/login" className="hover:text-slate-900 dark:hover:text-slate-300 transition">Sign In</Link>
          </div>
          <p>© {new Date().getFullYear()} PulseAPI. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}
