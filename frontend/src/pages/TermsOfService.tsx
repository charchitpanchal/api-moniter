import { Link } from "react-router-dom";
import { ArrowLeft, AlertTriangle } from "lucide-react";

export default function TermsOfService() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 py-16 px-6">
      <div className="max-w-4xl mx-auto space-y-8">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-xs font-semibold text-indigo-400 hover:text-indigo-300"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Home</span>
        </Link>

        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <strong>Notice for Platform Owners:</strong> This draft terms of service agreement is provided for architectural completeness and developer compliance. Review with legal counsel before production launch.
          </div>
        </div>

        <div>
          <h1 className="text-3xl font-extrabold text-white">Terms of Service</h1>
          <p className="text-xs text-slate-400 mt-2">Last updated: November 29, 2026</p>
        </div>

        <div className="space-y-6 text-sm text-slate-300 leading-relaxed">
          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">1. Acceptance of Terms</h2>
            <p>
              By accessing or using the API Monitor SaaS Platform, you agree to be bound by these Terms of Service. If you disagree with any part of these terms, you may not access or use the platform.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">2. Acceptable Use Policy</h2>
            <p>
              You agree to only monitor API endpoints and infrastructure that you own or have explicit authorization to probe. You may not use this service to perform denial-of-service (DoS) attacks, scrape unauthorized third-party services, bypass network boundaries, or probe internal cloud metadata endpoints.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">3. Service Limitations & Probing Bounds</h2>
            <p>
              Probing intervals are bounded between 10 seconds and 24 hours. Request timeouts are capped at 30 seconds. In order to protect internet infrastructure, our systems enforce automated rate limits and strict SSRF restrictions.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">4. Disclaimer of Warranty</h2>
            <p>
              The platform is provided "as is" and "as available" without warranties of any kind, whether express or implied. We do not guarantee uninterrupted or error-free monitoring. You are responsible for maintaining secondary alert backups for mission-critical production systems.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">5. Account Termination</h2>
            <p>
              We reserve the right to suspend or terminate accounts that violate our acceptable use policy or attempt to probe unauthorized network infrastructure.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
