import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  User,
  KeyRound,
  Laptop,
  Download,
  Trash2,
  CheckCircle2,
  AlertTriangle,
  LogOut,
  Eye,
  EyeOff,
  Save,
  Palette,
  Sun,
  Moon,
} from "lucide-react";
import AppLayout from "../components/AppLayout";
import AddMonitorModal from "../components/AddMonitorModal";
import ThemeToggle from "../components/ThemeToggle";
import { useTheme } from "../context/ThemeContext";
import { useAuth } from "../context/AuthContext";
import {
  updateProfile,
  changePassword,
  getSessions,
  revokeSession,
  logoutAllSessions,
  exportUserData,
  deleteAccount,
  type SessionInfo,
} from "../api/auth";
import { formatTimeAgo } from "../lib/utils";

export default function Settings() {
  const queryClient = useQueryClient();
  const { user, refetchUser, logout } = useAuth();
  const { theme, setTheme, resolvedTheme } = useTheme();
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);

  // Active section
  const [activeTab, setActiveTab] = useState<"profile" | "appearance" | "security" | "sessions" | "data" | "danger">("profile");

  // Profile form
  const [profileName, setProfileName] = useState(user?.name || "");
  const [profileEmail, setProfileEmail] = useState(user?.email || "");
  const [profileMsg, setProfileMsg] = useState<{ text: string; error?: boolean } | null>(null);

  // Password form
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmNewPassword, setConfirmNewPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState(false);
  const [passwordMsg, setPasswordMsg] = useState<{ text: string; error?: boolean } | null>(null);

  // Delete modal
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [deletePassword, setDeletePassword] = useState("");
  const [deleteError, setDeleteError] = useState<string | null>(null);

  // Sessions Query
  const { data: sessions = [], isLoading: isLoadingSessions } = useQuery({
    queryKey: ["auth-sessions"],
    queryFn: () => getSessions().then((r) => r.data),
    enabled: activeTab === "sessions" || activeTab === "security",
  });

  // Profile mutation
  const profileMutation = useMutation({
    mutationFn: () => updateProfile({ name: profileName, email: profileEmail }),
    onSuccess: async () => {
      await refetchUser();
      setProfileMsg({ text: "Profile updated successfully!" });
      setTimeout(() => setProfileMsg(null), 4000);
    },
    onError: (err: any) => {
      setProfileMsg({
        text: err?.response?.data?.detail || "Failed to update profile",
        error: true,
      });
    },
  });

  // Password mutation
  const passwordMutation = useMutation({
    mutationFn: () =>
      changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_new_password: confirmNewPassword,
      }),
    onSuccess: () => {
      setCurrentPassword("");
      setNewPassword("");
      setConfirmNewPassword("");
      setPasswordMsg({ text: "Password changed successfully! Next login requires new password." });
      setTimeout(() => setPasswordMsg(null), 5000);
    },
    onError: (err: any) => {
      setPasswordMsg({
        text: err?.response?.data?.detail || "Failed to change password",
        error: true,
      });
    },
  });

  // Revoke session mutation
  const revokeMutation = useMutation({
    mutationFn: (id: number) => revokeSession(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["auth-sessions"] });
    },
  });

  // Logout all mutation
  const logoutAllMutation = useMutation({
    mutationFn: () => logoutAllSessions(),
    onSuccess: () => {
      logout();
    },
  });

  // Delete account mutation
  const deleteMutation = useMutation({
    mutationFn: () => deleteAccount(deletePassword),
    onSuccess: () => {
      logout();
    },
    onError: (err: any) => {
      setDeleteError(err?.response?.data?.detail || "Failed to delete account");
    },
  });

  return (
    <AppLayout onOpenAddModal={() => setIsAddModalOpen(true)}>
      <div className="space-y-6">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">Account Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Manage your credentials, active login sessions, security preferences, and personal data
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        {/* Navigation Tabs */}
        <div className="space-y-1">
          <button
            onClick={() => setActiveTab("profile")}
            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition ${
              activeTab === "profile"
                ? "bg-violet-50 dark:bg-violet-950/50 text-violet-700 dark:text-violet-300 border border-violet-200 dark:border-violet-800"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <User className="w-4 h-4" /> Profile & Identity
          </button>

          <button
            onClick={() => setActiveTab("appearance")}
            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition ${
              activeTab === "appearance"
                ? "bg-violet-50 dark:bg-violet-950/50 text-violet-700 dark:text-violet-300 border border-violet-200 dark:border-violet-800"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <Palette className="w-4 h-4" /> Appearance & Theme
          </button>

          <button
            onClick={() => setActiveTab("security")}
            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition ${
              activeTab === "security"
                ? "bg-violet-50 dark:bg-violet-950/50 text-violet-700 dark:text-violet-300 border border-violet-200 dark:border-violet-800"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <KeyRound className="w-4 h-4" /> Password & Argon2id
          </button>

          <button
            onClick={() => setActiveTab("sessions")}
            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition ${
              activeTab === "sessions"
                ? "bg-violet-50 dark:bg-violet-950/50 text-violet-700 dark:text-violet-300 border border-violet-200 dark:border-violet-800"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <Laptop className="w-4 h-4" /> Active Sessions
          </button>

          <button
            onClick={() => setActiveTab("data")}
            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition ${
              activeTab === "data"
                ? "bg-violet-50 dark:bg-violet-950/50 text-violet-700 dark:text-violet-300 border border-violet-200 dark:border-violet-800"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <Download className="w-4 h-4" /> Data Export (GDPR)
          </button>

          <button
            onClick={() => setActiveTab("danger")}
            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition ${
              activeTab === "danger"
                ? "bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800"
                : "text-rose-600 dark:text-rose-400 hover:bg-rose-50/50 dark:hover:bg-rose-950/30"
            }`}
          >
            <Trash2 className="w-4 h-4" /> Danger Zone
          </button>
        </div>

        {/* Tab Content Panes */}
        <div className="md:col-span-3 space-y-6">
          {/* PROFILE TAB */}
          {activeTab === "profile" && (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 space-y-6 shadow-sm">
              <div className="border-b border-slate-100 dark:border-slate-800 pb-4">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Profile Information</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Update your display name and login email address
                </p>
              </div>

              {profileMsg && (
                <div
                  className={`p-3.5 rounded-xl text-xs flex items-center gap-2 ${
                    profileMsg.error
                      ? "bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800"
                      : "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800"
                  }`}
                >
                  {profileMsg.error ? <AlertTriangle className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4" />}
                  {profileMsg.text}
                </div>
              )}

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  profileMutation.mutate();
                }}
                className="space-y-4"
              >
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                    Full Name
                  </label>
                  <input
                    type="text"
                    value={profileName}
                    onChange={(e) => setProfileName(e.target.value)}
                    required
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-violet-500"
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                    Email Address
                  </label>
                  <input
                    type="email"
                    value={profileEmail}
                    onChange={(e) => setProfileEmail(e.target.value)}
                    required
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-violet-500"
                  />
                </div>

                <div className="grid grid-cols-2 gap-4 pt-2">
                  <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950/50 border border-slate-100 dark:border-slate-800">
                    <span className="text-[11px] text-slate-400 uppercase font-semibold">Account Role</span>
                    <p className="text-xs font-bold text-slate-800 dark:text-slate-200 mt-0.5">{user?.role || "USER"}</p>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950/50 border border-slate-100 dark:border-slate-800">
                    <span className="text-[11px] text-slate-400 uppercase font-semibold">Verification Status</span>
                    <p className="text-xs font-bold text-emerald-600 dark:text-emerald-400 mt-0.5 flex items-center gap-1">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Verified Account
                    </p>
                  </div>
                </div>

                <div className="pt-2 flex justify-end">
                  <button
                    type="submit"
                    disabled={profileMutation.isPending}
                    className="inline-flex items-center gap-2 px-5 py-2 text-xs font-semibold rounded-lg bg-violet-600 hover:bg-violet-700 text-white shadow-sm transition disabled:opacity-50"
                  >
                    <Save className="w-3.5 h-3.5" />
                    {profileMutation.isPending ? "Saving Changes..." : "Save Profile"}
                  </button>
                </div>
              </form>
            </div>
          )}

          {/* APPEARANCE TAB */}
          {activeTab === "appearance" && (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 space-y-6 shadow-sm">
              <div className="border-b border-slate-100 dark:border-slate-800 pb-4">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Appearance & Theme Preferences</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Customize your workspace interface theme. New sessions default to a crisp, high-contrast light mode.
                </p>
              </div>

              {/* Theme selector pills */}
              <div className="space-y-3">
                <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider block">
                  Select Theme
                </label>
                <ThemeToggle variant="pills" />
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Active preference: <span className="font-semibold capitalize text-slate-900 dark:text-white">{theme}</span>
                  {theme === "system" && (
                    <span> (currently resolved to <strong className="text-indigo-600 dark:text-indigo-400">{resolvedTheme}</strong> mode via system OS preference)</span>
                  )}
                </p>
              </div>

              {/* Preview Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
                {/* Light preview card */}
                <div
                  onClick={() => setTheme("light")}
                  className={`cursor-pointer rounded-xl border p-4 transition text-left space-y-2.5 ${
                    theme === "light"
                      ? "ring-2 ring-indigo-500 border-indigo-500 bg-indigo-50/20 dark:bg-indigo-950/20"
                      : "border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700 bg-slate-50 dark:bg-slate-950/40"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-xs font-bold text-slate-800 dark:text-slate-200">
                      <Sun className="w-4 h-4 text-amber-500" /> Light Mode
                    </span>
                    {theme === "light" && (
                      <span className="w-2 h-2 rounded-full bg-indigo-600 animate-pulse" />
                    )}
                  </div>
                  <div className="rounded-lg bg-white border border-slate-200 p-2.5 space-y-1.5 shadow-xs">
                    <div className="h-2 w-16 bg-slate-200 rounded" />
                    <div className="h-3 w-full bg-slate-100 rounded" />
                    <div className="h-2 w-20 bg-indigo-200 rounded" />
                  </div>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    Clean, bright aesthetic with high WCAG AA contrast.
                  </p>
                </div>

                {/* Dark preview card */}
                <div
                  onClick={() => setTheme("dark")}
                  className={`cursor-pointer rounded-xl border p-4 transition text-left space-y-2.5 ${
                    theme === "dark"
                      ? "ring-2 ring-indigo-500 border-indigo-500 bg-indigo-50/20 dark:bg-indigo-950/20"
                      : "border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700 bg-slate-50 dark:bg-slate-950/40"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-xs font-bold text-slate-800 dark:text-slate-200">
                      <Moon className="w-4 h-4 text-indigo-400" /> Dark Mode
                    </span>
                    {theme === "dark" && (
                      <span className="w-2 h-2 rounded-full bg-indigo-600 animate-pulse" />
                    )}
                  </div>
                  <div className="rounded-lg bg-slate-950 border border-slate-800 p-2.5 space-y-1.5 shadow-xs">
                    <div className="h-2 w-16 bg-slate-700 rounded" />
                    <div className="h-3 w-full bg-slate-800 rounded" />
                    <div className="h-2 w-20 bg-indigo-900 rounded" />
                  </div>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    Rich contrast for low-light environments and long sessions.
                  </p>
                </div>

                {/* System preview card */}
                <div
                  onClick={() => setTheme("system")}
                  className={`cursor-pointer rounded-xl border p-4 transition text-left space-y-2.5 ${
                    theme === "system"
                      ? "ring-2 ring-indigo-500 border-indigo-500 bg-indigo-50/20 dark:bg-indigo-950/20"
                      : "border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700 bg-slate-50 dark:bg-slate-950/40"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-xs font-bold text-slate-800 dark:text-slate-200">
                      <Laptop className="w-4 h-4 text-slate-400" /> System Sync
                    </span>
                    {theme === "system" && (
                      <span className="w-2 h-2 rounded-full bg-indigo-600 animate-pulse" />
                    )}
                  </div>
                  <div className="rounded-lg bg-gradient-to-r from-white to-slate-950 border border-slate-300 dark:border-slate-700 p-2.5 space-y-1.5 shadow-xs">
                    <div className="h-2 w-16 bg-slate-300 dark:bg-slate-600 rounded" />
                    <div className="h-3 w-full bg-slate-200/50 dark:bg-slate-700/50 rounded" />
                    <div className="h-2 w-20 bg-indigo-300 dark:bg-indigo-700 rounded" />
                  </div>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    Automatically syncs with your operating system light/dark schedule.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* SECURITY TAB */}
          {activeTab === "security" && (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 space-y-6 shadow-sm">
              <div className="border-b border-slate-100 dark:border-slate-800 pb-4">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Change Password</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Passwords are automatically hashed using memory-hard Argon2id (RFC 9106)
                </p>
              </div>

              {passwordMsg && (
                <div
                  className={`p-3.5 rounded-xl text-xs flex items-center gap-2 ${
                    passwordMsg.error
                      ? "bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800"
                      : "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800"
                  }`}
                >
                  {passwordMsg.error ? <AlertTriangle className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4" />}
                  {passwordMsg.text}
                </div>
              )}

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  passwordMutation.mutate();
                }}
                className="space-y-4"
              >
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                    Current Password
                  </label>
                  <input
                    type={showPasswords ? "text" : "password"}
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    required
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-violet-500"
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                    New Password
                  </label>
                  <input
                    type={showPasswords ? "text" : "password"}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    required
                    minLength={8}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-violet-500"
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                    Confirm New Password
                  </label>
                  <input
                    type={showPasswords ? "text" : "password"}
                    value={confirmNewPassword}
                    onChange={(e) => setConfirmNewPassword(e.target.value)}
                    required
                    minLength={8}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-violet-500"
                  />
                </div>

                <div className="flex items-center justify-between pt-1">
                  <button
                    type="button"
                    onClick={() => setShowPasswords(!showPasswords)}
                    className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700 dark:hover:text-slate-300"
                  >
                    {showPasswords ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                    {showPasswords ? "Hide" : "Show"} Passwords
                  </button>

                  <button
                    type="submit"
                    disabled={passwordMutation.isPending || !currentPassword || !newPassword}
                    className="inline-flex items-center gap-2 px-5 py-2 text-xs font-semibold rounded-lg bg-violet-600 hover:bg-violet-700 text-white shadow-sm transition disabled:opacity-50"
                  >
                    <KeyRound className="w-3.5 h-3.5" />
                    {passwordMutation.isPending ? "Updating Password..." : "Update Password"}
                  </button>
                </div>
              </form>
            </div>
          )}

          {/* SESSIONS TAB */}
          {activeTab === "sessions" && (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 space-y-6 shadow-sm">
              <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-4">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">Active Login Sessions</h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                    View and revoke active sessions connected to your account
                  </p>
                </div>
                <button
                  onClick={() => logoutAllMutation.mutate()}
                  disabled={logoutAllMutation.isPending}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg border border-rose-300 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 hover:bg-rose-100 dark:hover:bg-rose-900/60 transition"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  Logout All Devices
                </button>
              </div>

              {isLoadingSessions ? (
                <div className="space-y-3">
                  {[1, 2].map((i) => (
                    <div key={i} className="h-16 rounded-xl bg-slate-50 dark:bg-slate-950 animate-pulse border border-slate-200 dark:border-slate-800" />
                  ))}
                </div>
              ) : sessions.length === 0 ? (
                <p className="text-xs text-slate-400 py-4">No active sessions found.</p>
              ) : (
                <div className="space-y-3">
                  {sessions.map((sess: SessionInfo) => (
                    <div
                      key={sess.id}
                      className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/30 flex items-center justify-between gap-4"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <Laptop className="w-4 h-4 text-slate-500" />
                          <span className="text-xs font-bold text-slate-800 dark:text-slate-200">
                            {sess.user_agent ? sess.user_agent.split(" ")[0] : "Browser Session"}
                          </span>
                          {sess.is_current && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 border border-emerald-300 dark:border-emerald-800">
                              Current Device
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-slate-400 flex items-center gap-3">
                          <span>IP: {sess.ip_address || "127.0.0.1"}</span>
                          <span>Last active: {formatTimeAgo(sess.last_active_at)}</span>
                        </div>
                      </div>

                      {!sess.is_current && (
                        <button
                          onClick={() => revokeMutation.mutate(sess.id)}
                          disabled={revokeMutation.isPending}
                          className="text-xs text-rose-600 dark:text-rose-400 hover:underline font-semibold"
                        >
                          Revoke
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* DATA EXPORT TAB */}
          {activeTab === "data" && (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 space-y-5 shadow-sm">
              <div className="border-b border-slate-100 dark:border-slate-800 pb-4">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Personal Data & Export</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  GDPR Article 20 data portability compliance
                </p>
              </div>

              <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950/50 border border-slate-200 dark:border-slate-800 space-y-2 text-xs text-slate-600 dark:text-slate-400">
                <p>
                  You can download a machine-readable JSON archive containing all data associated with your account, including:
                </p>
                <ul className="list-disc list-inside space-y-1 ml-2">
                  <li>Profile attributes & registration timestamps</li>
                  <li>Configured API monitors, intervals, and health endpoints</li>
                  <li>Incident records, severity ratings, and resolution histories</li>
                  <li>Audit logs of authentication and credential events</li>
                </ul>
              </div>

              <button
                onClick={() => exportUserData()}
                className="inline-flex items-center gap-2 px-5 py-2.5 text-xs font-semibold rounded-lg bg-slate-900 hover:bg-slate-800 dark:bg-slate-100 dark:hover:bg-white text-white dark:text-slate-900 shadow-sm transition"
              >
                <Download className="w-4 h-4" />
                Download Personal Data (JSON)
              </button>
            </div>
          )}

          {/* DANGER ZONE TAB */}
          {activeTab === "danger" && (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-rose-200 dark:border-rose-900/50 p-6 space-y-5 shadow-sm">
              <div className="border-b border-rose-100 dark:border-rose-900/30 pb-4">
                <h3 className="text-base font-bold text-rose-600 dark:text-rose-400 flex items-center gap-2">
                  <Trash2 className="w-5 h-5" />
                  Danger Zone
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Irreversible actions that will permanently delete your account and monitoring history
                </p>
              </div>

              <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900/50 space-y-2 text-xs text-rose-800 dark:text-rose-300">
                <p className="font-semibold">Warning: Account deletion is permanent</p>
                <p>
                  Deleting your account immediately terminates all active monitoring cron jobs, deletes all monitored APIs, clears telemetry check logs, purges AI analysis records, and revokes all active sessions. This action cannot be reversed.
                </p>
              </div>

              <button
                onClick={() => {
                  setDeleteError(null);
                  setShowDeleteModal(true);
                }}
                className="inline-flex items-center gap-2 px-5 py-2.5 text-xs font-semibold rounded-lg bg-rose-600 hover:bg-rose-700 text-white shadow-sm transition"
              >
                <Trash2 className="w-4 h-4" />
                Delete Account Permanently
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Account Deletion Confirmation Modal */}
      {showDeleteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 w-full max-w-md shadow-2xl p-6 space-y-4 animate-in fade-in zoom-in-95">
            <div className="flex items-start gap-3">
              <div className="p-2.5 rounded-xl bg-rose-100 dark:bg-rose-950 text-rose-600 dark:text-rose-400">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Confirm Account Deletion</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Please enter your password to confirm permanent deletion.
                </p>
              </div>
            </div>

            {deleteError && (
              <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-300">
                {deleteError}
              </div>
            )}

            <div className="space-y-1.5">
              <label className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                Password
              </label>
              <input
                type="password"
                value={deletePassword}
                onChange={(e) => setDeletePassword(e.target.value)}
                placeholder="Enter current password"
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-rose-500"
              />
            </div>

            <div className="pt-2 flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  setShowDeleteModal(false);
                  setDeletePassword("");
                }}
                className="px-4 py-2 text-xs font-medium rounded-lg text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => deleteMutation.mutate()}
                disabled={deleteMutation.isPending || !deletePassword}
                className="px-4 py-2 text-xs font-semibold rounded-lg bg-rose-600 hover:bg-rose-700 text-white transition disabled:opacity-50"
              >
                {deleteMutation.isPending ? "Deleting..." : "Permanently Delete"}
              </button>
            </div>
          </div>
        </div>
      )}
      </div>
      <AddMonitorModal isOpen={isAddModalOpen} onClose={() => setIsAddModalOpen(false)} />
    </AppLayout>
  );
}
