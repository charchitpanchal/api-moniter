import { useState, useEffect } from "react";
import { AlertTriangle, Mail, CheckCircle2, Loader2 } from "lucide-react";
import { resendVerification } from "../api/auth";
import { useAuth } from "../context/AuthContext";

export default function UnverifiedEmailBanner() {
  const { user } = useAuth();
  const [cooldown, setCooldown] = useState<number>(0);
  const [sending, setSending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setInterval(() => {
      setCooldown((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [cooldown]);

  if (!user || user.is_verified) {
    return null;
  }

  const handleResend = async () => {
    if (cooldown > 0 || sending) return;
    setSending(true);
    setMessage(null);
    setError(null);

    try {
      await resendVerification(user.email);
      setMessage("Verification email sent! Please check your inbox and spam folder.");
      setCooldown(60);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Could not resend email right now. Please try again later.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="bg-amber-500/10 border-b border-amber-500/30 px-4 py-2.5 text-xs text-amber-800 dark:text-amber-200">
      <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />
          <span>
            <strong className="font-semibold">Unverified Account:</strong> Please verify your email (
            <span className="font-mono text-amber-900 dark:text-amber-100">{user.email}</span>) to unlock new API monitors and automated health probes.
          </span>
        </div>

        <div className="flex items-center gap-3 shrink-0 self-end sm:self-center">
          {message && (
            <span className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>{message}</span>
            </span>
          )}
          {error && <span className="text-rose-500">{error}</span>}

          <button
            onClick={handleResend}
            disabled={cooldown > 0 || sending}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-amber-500 hover:bg-amber-600 dark:bg-amber-600 dark:hover:bg-amber-500 text-white font-medium transition disabled:opacity-50 disabled:cursor-not-allowed shadow-xs"
          >
            {sending ? (
              <Loader2 className="w-3 h-3 animate-spin" />
            ) : (
              <Mail className="w-3 h-3" />
            )}
            <span>{cooldown > 0 ? `Resend in ${cooldown}s` : "Resend Verification"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
