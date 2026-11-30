import { Link } from "react-router-dom";
import { ArrowLeft, AlertTriangle } from "lucide-react";
import ThemeToggle from "../components/ThemeToggle";

export default function TermsOfService() {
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

        <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/30 text-amber-800 dark:text-amber-300 text-xs flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <strong>Notice for Platform Owners:</strong> This draft terms of service agreement is provided for architectural completeness. Review with qualified legal counsel before commercial deployment.
          </div>
        </div>

        <div>
          <h1 className="text-3xl font-extrabold text-slate-900 dark:text-white">Terms of Service</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-2">Last updated: November 29, 2026</p>
        </div>

        <div className="space-y-6 text-sm text-slate-700 dark:text-slate-300 leading-relaxed bg-white dark:bg-slate-900 p-8 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <section className="space-y-2">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">1. Acceptance of Terms</h2>
            <p>
              By accessing or using the PulseAPI Platform, you agree to be bound by these Terms of Service. If you disagree with any part of these terms, you may not access or use the platform.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">2. Acceptable Use Policy</h2>
            <p>
              You agree to only monitor API endpoints and infrastructure that you own or have explicit authorization to probe. You may not use this service to perform denial-of-service (DoS) attacks, scrape unauthorized third-party services, bypass network boundaries, or probe internal cloud metadata endpoints.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">3. Service Limitations & Probing Bounds</h2>
            <p>
              Probing intervals are bounded between 10 seconds and 24 hours. Request timeouts are capped at 30 seconds. In order to protect internet infrastructure, our systems enforce automated rate limits and strict SSRF restrictions.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">4. Disclaimer of Warranties</h2>
            <p>
              PulseAPI is provided on an &quot;as is&quot; and &quot;as available&quot; basis without warranties of any kind. Synthetic monitoring relies on network availability, upstream DNS resolution, and target server responsiveness.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
