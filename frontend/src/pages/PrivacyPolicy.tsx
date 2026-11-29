import { Link } from "react-router-dom";
import { ArrowLeft, AlertTriangle } from "lucide-react";

export default function PrivacyPolicy() {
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

        {/* Legal Disclaimer Notice */}
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <strong>Notice for Platform Owners:</strong> This draft privacy policy is provided for architectural compliance and platform completeness. It must be reviewed and customized by qualified legal counsel prior to public commercial deployment.
          </div>
        </div>

        <div>
          <h1 className="text-3xl font-extrabold text-white">Privacy Policy</h1>
          <p className="text-xs text-slate-400 mt-2">Last updated: November 29, 2026</p>
        </div>

        <div className="space-y-6 text-sm text-slate-300 leading-relaxed">
          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">1. Information We Collect</h2>
            <p>
              When you register and use API Monitor, we collect account information (full name, email address, password hashes). When you configure monitoring, we collect target endpoint URLs, HTTP methods, headers, and request bodies you provide for probing.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">2. Synthetic Probing & Telemetry Data</h2>
            <p>
              Our monitoring engine issues synthetic HTTP probes to your configured endpoints. We store response status codes, response times (latency), error traces, and incident histories. We do not store confidential payload data beyond the diagnostic snippets required to analyze outages.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">3. Third-Party AI Providers</h2>
            <p>
              If AI Root-Cause Analysis is enabled, sanitized error messages and incident context are transmitted to our configured LLM providers (e.g. Groq, OpenAI). We automatically redact authorization headers, bearer tokens, and API keys before transmission. Your credentials are never shared.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">4. Cookies & Security</h2>
            <p>
              We use secure, HttpOnly, SameSite cookies exclusively for session management and refresh token rotation. We do not use third-party advertising cookies or cross-site tracking pixels.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">5. Data Retention & Account Deletion</h2>
            <p>
              You maintain full ownership of your data. You may export all personal data, monitors, and check history in JSON format at any time from your Settings page. You may permanently delete your account, which cascades and immediately removes all your monitors, credentials, checks, and incidents from our primary database.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-bold text-white">6. Contact Information</h2>
            <p>
              For privacy inquiries or data rights requests, contact the system administrator via your self-hosted instance settings.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
