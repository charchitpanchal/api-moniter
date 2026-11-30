import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  CheckCircle2,
  Sparkles,
  Info,
  Check,
  Send,
  Webhook,
  ShieldAlert,
  Save,
  Mail,
  ExternalLink,
  AlertTriangle,
  HelpCircle,
} from "lucide-react";
import AppLayout from "../components/AppLayout";
import AddMonitorModal from "../components/AddMonitorModal";
import {
  listNotifications,
  markNotificationRead,
  markAllNotificationsRead,
  getNotificationPreferences,
  updateNotificationPreferences,
  testNotifications,
  sendTestEmail,
  type NotificationItem,
  type NotificationPreferences,
  type TestEmailResponse,
} from "../api/notifications";
import { formatTimeAgo } from "../lib/utils";

const TYPE_CONFIG: Record<string, { icon: any; color: string; bg: string }> = {
  INCIDENT: { icon: ShieldAlert, color: "text-rose-600 dark:text-rose-400", bg: "bg-rose-100 dark:bg-rose-950/60" },
  RECOVERY: { icon: CheckCircle2, color: "text-emerald-600 dark:text-emerald-400", bg: "bg-emerald-100 dark:bg-emerald-950/60" },
  ANOMALY: { icon: Sparkles, color: "text-violet-600 dark:text-violet-400", bg: "bg-violet-100 dark:bg-violet-950/60" },
  SYSTEM: { icon: Info, color: "text-blue-600 dark:text-blue-400", bg: "bg-blue-100 dark:bg-blue-950/60" },
};

export default function NotificationCenter() {
  const queryClient = useQueryClient();
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<"inbox" | "channels">("inbox");
  const [testResult, setTestResult] = useState<{ message: string; delivery: Record<string, boolean> } | null>(null);
  const [emailTestResult, setEmailTestResult] = useState<TestEmailResponse | null>(null);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [showSlackGuide, setShowSlackGuide] = useState(false);

  // Queries
  const { data: notifications = [], isLoading: isLoadingNotifs } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => listNotifications(false),
    refetchInterval: 15000,
  });

  const { data: preferences } = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: () => getNotificationPreferences(),
  });

  // Local state for preferences form
  const [formPrefs, setFormPrefs] = useState<Partial<NotificationPreferences>>({});

  // Sync form when preferences load
  const currentPrefs: NotificationPreferences = {
    email_enabled: true,
    in_app_enabled: true,
    slack_webhook_url: "",
    discord_webhook_url: "",
    notify_on_outage: true,
    notify_on_recovery: true,
    notify_on_anomaly: true,
    ...preferences,
    ...formPrefs,
  };

  // Mutations
  const markReadMutation = useMutation({
    mutationFn: (id: number) => markNotificationRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const markAllReadMutation = useMutation({
    mutationFn: () => markAllNotificationsRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const updatePrefsMutation = useMutation({
    mutationFn: (prefs: Partial<NotificationPreferences>) => updateNotificationPreferences(prefs),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notification-preferences"] });
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 3000);
    },
  });

  const testNotifMutation = useMutation({
    mutationFn: () => testNotifications(),
    onSuccess: (data) => {
      setTestResult(data);
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      setTimeout(() => setTestResult(null), 8000);
    },
  });

  const testEmailMutation = useMutation({
    mutationFn: (targetEmail?: string) => sendTestEmail(targetEmail),
    onSuccess: (data) => {
      setEmailTestResult(data);
    },
    onError: (err: any) => {
      setEmailTestResult({
        status: "FAILED",
        provider: "email",
        recipient: "Your email",
        message: err?.response?.data?.detail || "Network error while connecting to email dispatch endpoint.",
      });
    },
  });

  const handleSavePreferences = (e: React.FormEvent) => {
    e.preventDefault();
    updatePrefsMutation.mutate(currentPrefs);
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <AppLayout onOpenAddModal={() => setIsAddModalOpen(true)}>
      <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Notifications & Alerts
            </h1>
            {unreadCount > 0 && (
              <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-violet-600 text-white">
                {unreadCount} unread
              </span>
            )}
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Manage your in-app event inbox, Slack & Discord webhooks, and incident trigger rules
          </p>
        </div>

        {/* Tab Buttons */}
        <div className="flex items-center bg-slate-100 dark:bg-slate-800 p-1 rounded-xl self-start sm:self-auto">
          <button
            onClick={() => setActiveTab("inbox")}
            className={`px-4 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === "inbox"
                ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm"
                : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            Inbox {unreadCount > 0 ? `(${unreadCount})` : ""}
          </button>
          <button
            onClick={() => setActiveTab("channels")}
            className={`px-4 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === "channels"
                ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm"
                : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            Channels & Webhooks
          </button>
        </div>
      </div>

      {/* Tab: Inbox */}
      {activeTab === "inbox" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-800 dark:text-slate-200">Activity Feed</h2>
            {unreadCount > 0 && (
              <button
                onClick={() => markAllReadMutation.mutate()}
                disabled={markAllReadMutation.isPending}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-violet-600 dark:text-violet-400 hover:underline"
              >
                <Check className="w-3.5 h-3.5" />
                Mark all as read
              </button>
            )}
          </div>

          {isLoadingNotifs ? (
            <div className="space-y-2">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-16 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 animate-pulse" />
              ))}
            </div>
          ) : notifications.length === 0 ? (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-12 text-center">
              <Bell className="w-10 h-10 text-slate-300 dark:text-slate-700 mx-auto mb-2" />
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Your notification inbox is clean</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-sm mx-auto">
                No alerts logged yet. We will notify you whenever an API outage, recovery, or anomaly is detected.
              </p>
            </div>
          ) : (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 divide-y divide-slate-100 dark:divide-slate-800 overflow-hidden shadow-sm">
              {notifications.map((item: NotificationItem) => {
                const conf = TYPE_CONFIG[item.type] || TYPE_CONFIG.SYSTEM;
                const Icon = conf.icon;

                return (
                  <div
                    key={item.id}
                    className={`p-4 flex items-start justify-between gap-4 transition ${
                      item.is_read ? "bg-white dark:bg-slate-900" : "bg-violet-50/30 dark:bg-violet-950/20"
                    }`}
                  >
                    <div className="flex items-start gap-3">
                      <div className={`p-2 rounded-xl flex-shrink-0 ${conf.bg} ${conf.color}`}>
                        <Icon className="w-4 h-4" />
                      </div>
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <h4 className="text-xs font-bold text-slate-900 dark:text-white">{item.title}</h4>
                          {!item.is_read && (
                            <span className="w-2 h-2 rounded-full bg-violet-600" title="Unread" />
                          )}
                        </div>
                        <p className="text-xs text-slate-600 dark:text-slate-400">{item.message}</p>
                        <span className="inline-block text-[11px] text-slate-400 pt-1">
                          {formatTimeAgo(item.created_at)}
                        </span>
                      </div>
                    </div>

                    {!item.is_read && (
                      <button
                        onClick={() => markReadMutation.mutate(item.id)}
                        className="text-xs text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                        title="Mark as read"
                      >
                        <Check className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Tab: Channels & Webhooks */}
      {activeTab === "channels" && (
        <div className="space-y-6">
          <form onSubmit={handleSavePreferences} className="space-y-6">
            {/* Notification Integrations */}
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 space-y-6 shadow-sm">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <Webhook className="w-4 h-4 text-violet-600" />
                  Alert Channels
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Send live incident alerts to Slack, Discord, and Email with zero latency
                </p>
              </div>

              <div className="space-y-4">
                {/* Email Alerts */}
                <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/30 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="space-y-0.5">
                      <label htmlFor="email-notif-toggle" className="text-sm font-semibold text-slate-900 dark:text-white cursor-pointer flex items-center gap-1.5">
                        <Mail className="w-4 h-4 text-indigo-500" />
                        Email Notifications
                      </label>
                      <p className="text-xs text-slate-500 dark:text-slate-400">
                        Send emergency incident alerts and recovery notices to your registered email
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        onClick={() => testEmailMutation.mutate(undefined)}
                        disabled={testEmailMutation.isPending}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg border border-indigo-200 dark:border-indigo-800 bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100 dark:hover:bg-indigo-900/50 transition disabled:opacity-50"
                      >
                        <Send className={`w-3 h-3 ${testEmailMutation.isPending ? "animate-spin" : ""}`} />
                        {testEmailMutation.isPending ? "Dispatching..." : "Send Test Email"}
                      </button>
                      <input
                        id="email-notif-toggle"
                        type="checkbox"
                        checked={currentPrefs.email_enabled}
                        onChange={(e) => setFormPrefs((prev) => ({ ...prev, email_enabled: e.target.checked }))}
                        className="w-4 h-4 rounded text-violet-600 focus:ring-violet-500"
                      />
                    </div>
                  </div>

                  {emailTestResult && (
                    <div
                      className={`p-3.5 rounded-lg text-xs space-y-1.5 ${
                        emailTestResult.status === "ACCEPTED"
                          ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-200 border border-emerald-200 dark:border-emerald-800"
                          : "bg-amber-50 dark:bg-amber-950/40 text-amber-900 dark:text-amber-200 border border-amber-200 dark:border-amber-800"
                      }`}
                    >
                      <div className="flex items-center gap-2 font-semibold">
                        {emailTestResult.status === "ACCEPTED" ? (
                          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                        ) : (
                          <AlertTriangle className="w-4 h-4 text-amber-600" />
                        )}
                        <span>{emailTestResult.status === "ACCEPTED" ? "Test Email Delivered Successfully" : "SMTP Delivery Diagnostic"}</span>
                      </div>
                      <p className="text-[11px] font-mono leading-relaxed">{emailTestResult.message}</p>
                      {emailTestResult.status !== "ACCEPTED" && (
                        <div className="pt-1 text-[11px] text-slate-600 dark:text-slate-400 space-y-1 border-t border-amber-200/60 dark:border-amber-800/60 mt-1">
                          <p className="font-semibold text-slate-800 dark:text-slate-200">How to fix Gmail SMTP authentication:</p>
                          <ol className="list-decimal list-inside space-y-0.5">
                            <li>Ensure 2-Step Verification is ON in your Google Account.</li>
                            <li>Go to Google Account &rarr; Security &rarr; <strong>App passwords</strong>.</li>
                            <li>Create a 16-character App Password (app name: <em>API Monitor</em>).</li>
                            <li>Save the 16 characters in <code className="bg-slate-200 dark:bg-slate-800 px-1 rounded">backend/.env</code> as <code className="bg-slate-200 dark:bg-slate-800 px-1 rounded">SMTP_PASSWORD=xxxx xxxx xxxx xxxx</code>.</li>
                          </ol>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* In-app Alerts */}
                <div className="flex items-center justify-between p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/30">
                  <div className="space-y-0.5">
                    <label htmlFor="inapp-notif-toggle" className="text-sm font-semibold text-slate-900 dark:text-white cursor-pointer">In-App Notifications</label>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Display unread badges and drop-down toast alerts inside the web application
                    </p>
                  </div>
                  <input
                    id="inapp-notif-toggle"
                    type="checkbox"
                    checked={currentPrefs.in_app_enabled}
                    onChange={(e) => setFormPrefs((prev) => ({ ...prev, in_app_enabled: e.target.checked }))}
                    className="w-4 h-4 rounded text-violet-600 focus:ring-violet-500"
                  />
                </div>

                {/* Slack Webhook */}
                <div className="space-y-2 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/30">
                  <div className="flex items-center justify-between">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                      Slack Incoming Webhook URL
                    </label>
                    <button
                      type="button"
                      onClick={() => setShowSlackGuide(!showSlackGuide)}
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
                    >
                      <HelpCircle className="w-3.5 h-3.5" />
                      {showSlackGuide ? "Hide Setup Guide" : "Slack Setup Guide"}
                    </button>
                  </div>

                  {showSlackGuide && (
                    <div className="p-3.5 rounded-lg bg-indigo-50/50 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800/60 text-xs text-slate-700 dark:text-slate-300 space-y-2">
                      <p className="font-semibold text-indigo-950 dark:text-indigo-200 flex items-center gap-1.5">
                        <ExternalLink className="w-3.5 h-3.5" /> Setting up a Slack Incoming Webhook:
                      </p>
                      <ol className="list-decimal list-inside space-y-1 text-[11px] text-slate-600 dark:text-slate-400">
                        <li>Visit <a href="https://api.slack.com/apps" target="_blank" rel="noopener noreferrer" className="text-indigo-600 dark:text-indigo-400 underline font-semibold">api.slack.com/apps</a> and click <strong>Create New App</strong> &rarr; <strong>From scratch</strong>.</li>
                        <li>Under <em>Add features and functionality</em>, select <strong>Incoming Webhooks</strong> and turn the toggle <strong>ON</strong>.</li>
                        <li>Click <strong>Add New Webhook to Workspace</strong>, choose your preferred alerts channel (e.g., <code className="bg-slate-200 dark:bg-slate-800 px-1 rounded">#alerts</code>), and authorize.</li>
                        <li>Copy the generated URL (format: <code className="bg-slate-200 dark:bg-slate-800 px-1 rounded">https://hooks.slack.com/services/...</code>) and paste it below.</li>
                      </ol>
                    </div>
                  )}

                  <input
                    type="url"
                    value={currentPrefs.slack_webhook_url || ""}
                    onChange={(e) => setFormPrefs((prev) => ({ ...prev, slack_webhook_url: e.target.value }))}
                    placeholder="https://hooks.slack.com/services/T00/B00/XXXX"
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white font-mono placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-violet-500"
                  />
                  <p className="text-[11px] text-slate-400">
                    SSRF protection automatically verifies that webhooks target verified cloud notification providers.
                  </p>
                </div>

                {/* Discord Webhook */}
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                    Discord Webhook URL
                  </label>
                  <input
                    type="url"
                    value={currentPrefs.discord_webhook_url || ""}
                    onChange={(e) => setFormPrefs((prev) => ({ ...prev, discord_webhook_url: e.target.value }))}
                    placeholder="https://discord.com/api/webhooks/..."
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white font-mono placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-violet-500"
                  />
                  <p className="text-[11px] text-slate-400">
                    Webhook URL generated from your Discord channel integration settings.
                  </p>
                </div>
              </div>
            </div>

            {/* Trigger Rules */}
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 space-y-4 shadow-sm">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Alert Trigger Rules</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Choose which lifecycle events fire alerts to your configured channels
              </p>

              <div className="space-y-3">
                <label className="flex items-center gap-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={currentPrefs.notify_on_outage}
                    onChange={(e) => setFormPrefs((prev) => ({ ...prev, notify_on_outage: e.target.checked }))}
                    className="w-4 h-4 rounded text-violet-600 focus:ring-violet-500"
                  />
                  <div>
                    <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">API Outage / Failure</div>
                    <div className="text-[11px] text-slate-400">Trigger immediately when consecutive check failures exceed threshold</div>
                  </div>
                </label>

                <label className="flex items-center gap-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={currentPrefs.notify_on_recovery}
                    onChange={(e) => setFormPrefs((prev) => ({ ...prev, notify_on_recovery: e.target.checked }))}
                    className="w-4 h-4 rounded text-violet-600 focus:ring-violet-500"
                  />
                  <div>
                    <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">Incident Recovery</div>
                    <div className="text-[11px] text-slate-400">Send resolution notice when an endpoint recovers to 200 OK</div>
                  </div>
                </label>

                <label className="flex items-center gap-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={currentPrefs.notify_on_anomaly}
                    onChange={(e) => setFormPrefs((prev) => ({ ...prev, notify_on_anomaly: e.target.checked }))}
                    className="w-4 h-4 rounded text-violet-600 focus:ring-violet-500"
                  />
                  <div>
                    <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">Statistical Anomaly Outlier</div>
                    <div className="text-[11px] text-slate-400">Send alerts when latency deviates significantly from standard deviation</div>
                  </div>
                </label>
              </div>
            </div>

            {/* Test Results Message */}
            {testResult && (
              <div className="p-4 rounded-xl bg-violet-50 dark:bg-violet-950/40 border border-violet-200 dark:border-violet-800 text-xs text-violet-900 dark:text-violet-200 flex items-center justify-between">
                <div>
                  <strong>{testResult.message}</strong>
                  <div className="flex gap-4 mt-1">
                    <span>In-App: {testResult.delivery.in_app ? "✅ Success" : "❌"}</span>
                    <span>Email: {testResult.delivery.email ? "✅ Delivered" : "⚪ Off/Failed"}</span>
                    <span>Slack: {testResult.delivery.slack ? "✅ Delivered" : "⚪ Not Configured"}</span>
                    <span>Discord: {testResult.delivery.discord ? "✅ Delivered" : "⚪ Not Configured"}</span>
                  </div>
                </div>
              </div>
            )}

            {/* Save Buttons & Test */}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
              <button
                type="button"
                onClick={() => testNotifMutation.mutate()}
                disabled={testNotifMutation.isPending}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
              >
                <Send className={`w-3.5 h-3.5 ${testNotifMutation.isPending ? "animate-pulse" : ""}`} />
                {testNotifMutation.isPending ? "Sending Probe..." : "Send Test Alert"}
              </button>

              <div className="flex items-center gap-3">
                {savedSuccess && (
                  <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 flex items-center gap-1">
                    <CheckCircle2 className="w-4 h-4" /> Preferences saved!
                  </span>
                )}
                <button
                  type="submit"
                  disabled={updatePrefsMutation.isPending}
                  className="inline-flex items-center gap-2 px-5 py-2 text-xs font-semibold rounded-lg bg-violet-600 hover:bg-violet-700 text-white shadow-sm transition"
                >
                  <Save className="w-3.5 h-3.5" />
                  {updatePrefsMutation.isPending ? "Saving..." : "Save Preferences"}
                </button>
              </div>
            </div>
          </form>
        </div>
      )}
      </div>
      <AddMonitorModal isOpen={isAddModalOpen} onClose={() => setIsAddModalOpen(false)} />
    </AppLayout>
  );
}
