import { Link } from "react-router-dom";
import { ArrowLeft, AlertTriangle } from "lucide-react";
import ThemeToggle from "../components/ThemeToggle";

export default function PrivacyPolicy() {
  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 py-16 px-6 transition-colors">
      <div className="max-w-4xl mx-auto space-y-8">
        <div className="flex items-center justify-between">
          <Link
            to="/"
            className="inline-flex items-center gap-2 text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Back to Home</span>
          </Link>
          <ThemeToggle variant="icon" />
        </div>

        {/* Legal Disclaimer Notice */}
        <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/30 text-amber-800 dark:text-amber-300 text-xs flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <strong>Notice for Platform Owners:</strong> This draft privacy policy is provided for architectural completeness. It must be reviewed and customized by qualified legal counsel prior to commercial deployment.
          </div>
        </div>

        <div>
          <h1 className="text-3xl font-extrabold text-slate-900 dark:text-white">Privacy Policy</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-2">Last updated: November 29, 2026</p>
        </div>

        <div className="space-y-6 text-sm text-slate-700 dark:text-slate-300 leading-relaxed bg-white dark:bg-slate-900 p-8 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <section className="space-y-2">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">1. Information We Collect</h2>
            <p>
              When you register and use PulseAPI, we collect account information (full name, email address, password hashes). When you configure monitoring, we collect target endpoint URLs, HTTP methods, headers, and request bodies you provide for probing.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">2. Synthetic Probing & Telemetry Data</h2>
            <p>
              Our monitoring engine issues synthetic HTTP probes to your configured endpoints. We store response status codes, response times (latency), error traces, and incident histories. We do not store confidential payload data beyond the diagnostic snippets required to analyze outages.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">3. Third-Party AI Providers</h2>
            <p>
              If AI Root-Cause Analysis is enabled, sanitized error messages and incident context are transmitted to our configured LLM providers (e.g. Groq, OpenAI). We automatically redact authorization headers, bearer tokens, and API keys before transmission. Your credentials are never shared.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">4. Data Portability & Account Deletion</h2>
            <p>
              You have the right to export your complete personal data and monitoring telemetry in a standard JSON format at any time from your account settings. You may also initiate permanent account deletion, which purges all active monitors, checks, and incident records.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">5. Security Practices</h2>
            <p>
              We implement memory-hard Argon2id password hashing, rotating refresh tokens in secure HttpOnly cookies, server-side session revocation checks, and outbound SSRF defenses.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
