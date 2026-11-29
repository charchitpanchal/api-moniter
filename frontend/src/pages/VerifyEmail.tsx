import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { verifyEmail, resendVerification } from "../api/auth";
import { Zap, CheckCircle2, AlertTriangle, ArrowRight, RefreshCw, Mail } from "lucide-react";

export default function VerifyEmail() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token");

  const [status, setStatus] = useState<"loading" | "success" | "error" | "idle">(
    token ? "loading" : "idle"
  );
  const [resendEmail, setResendEmail] = useState("");
  const [resendStatus, setResendStatus] = useState<string | null>(null);
  const [resending, setResending] = useState(false);

  useEffect(() => {
    if (token) {
      verifyEmail(token)
        .then(() => setStatus("success"))
        .catch(() => setStatus("error"));
    }
  }, [token]);

  const handleResend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resendEmail.trim()) return;

    setResending(true);
    setResendStatus(null);
    try {
      await resendVerification(resendEmail.trim().toLowerCase());
      setResendStatus("A new verification email has been dispatched if your account is unverified.");
    } catch (err: any) {
      setResendStatus(err.response?.data?.detail || "Could not resend email. Please try again shortly.");
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col justify-center items-center px-4 py-12">
      <Link to="/" className="flex items-center gap-2.5 mb-8">
        <div className="w-9 h-9 rounded-xl bg-indigo-600 flex items-center justify-center text-white shadow-md">
          <Zap className="w-5 h-5 fill-white" />
        </div>
        <span className="font-extrabold text-xl tracking-tight text-white">API Monitor</span>
      </Link>

      <div className="w-full max-w-md bg-slate-900 border border-slate-800 rounded-2xl p-8 shadow-2xl text-center">
        {status === "loading" && (
          <div className="py-8 space-y-4">
            <RefreshCw className="w-10 h-10 text-indigo-400 animate-spin mx-auto" />
            <h2 className="text-xl font-bold text-white">Verifying your email...</h2>
            <p className="text-xs text-slate-400">Confirming your cryptographic token</p>
          </div>
        )}

        {status === "success" && (
          <div className="py-6 space-y-4">
            <div className="w-14 h-14 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 flex items-center justify-center mx-auto">
              <CheckCircle2 className="w-8 h-8" />
            </div>
            <h2 className="text-2xl font-bold text-white">Email Verified!</h2>
            <p className="text-xs text-slate-400 max-w-xs mx-auto">
              Your email address has been verified. You can now access full monitoring and alert features.
            </p>
            <div className="pt-4">
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold px-6 py-2.5 rounded-xl transition shadow-md shadow-indigo-600/20"
              >
                <span>Go to Dashboard</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </div>
        )}

        {(status === "error" || status === "idle") && (
          <div className="space-y-6">
            <div className="w-14 h-14 rounded-full bg-amber-500/10 border border-amber-500/30 text-amber-400 flex items-center justify-center mx-auto">
              <AlertTriangle className="w-8 h-8" />
            </div>

            <div>
              <h2 className="text-xl font-bold text-white">
                {status === "error" ? "Verification Link Expired" : "Verify Your Email"}
              </h2>
              <p className="text-xs text-slate-400 mt-1 max-w-xs mx-auto">
                {status === "error"
                  ? "This verification link is invalid or has expired after 24 hours."
                  : "Please check your inbox for your account verification link."}
              </p>
            </div>

            <div className="border-t border-slate-800 pt-5 text-left">
              <h3 className="text-xs font-semibold text-slate-300 mb-2">Request New Verification Link</h3>
              {resendStatus && (
                <p className="text-xs text-indigo-400 mb-3 bg-indigo-500/10 p-2.5 rounded-lg border border-indigo-500/20">
                  {resendStatus}
                </p>
              )}
              <form onSubmit={handleResend} className="space-y-3">
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
                  <input
                    type="email"
                    value={resendEmail}
                    onChange={(e) => setResendEmail(e.target.value)}
                    placeholder="Enter your registered email"
                    required
                    className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-800 bg-slate-950 text-white placeholder-slate-500 outline-none"
                  />
                </div>
                <button
                  type="submit"
                  disabled={resending}
                  className="w-full bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold py-2 rounded-xl transition disabled:opacity-50"
                >
                  {resending ? "Sending..." : "Resend Verification Email"}
                </button>
              </form>
            </div>

            <div className="pt-2">
              <Link to="/login" className="text-xs text-slate-400 hover:text-white transition">
                Return to sign in
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
