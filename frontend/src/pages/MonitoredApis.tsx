import { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Plus,
  Search,
  Play,
  Pause,
  Trash2,
  ExternalLink,
  RefreshCw,
  ChevronRight,
} from "lucide-react";
import AppLayout from "../components/AppLayout";
import AddMonitorModal from "../components/AddMonitorModal";
import { TableRowSkeleton } from "../components/SkeletonLoader";
import {
  listMonitoredApis,
  deleteMonitoredApi,
  toggleMonitoredApi,
  checkNow,
  bulkPause,
  bulkResume,
  bulkDelete,
} from "../api/monitoredApis";

export default function MonitoredApis() {
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [checkingId, setCheckingId] = useState<number | null>(null);

  const queryClient = useQueryClient();

  const { data: monitors = [], isLoading, refetch } = useQuery({
    queryKey: ["monitored-apis"],
    queryFn: listMonitoredApis,
    refetchInterval: 15000,
  });

  const deleteMutation = useMutation({
    mutationFn: deleteMonitoredApi,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["monitored-apis"] });
      queryClient.invalidateQueries({ queryKey: ["overview-stats"] });
    },
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, enable }: { id: number; enable: boolean }) =>
      toggleMonitoredApi(id, enable),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["monitored-apis"] });
      queryClient.invalidateQueries({ queryKey: ["overview-stats"] });
    },
  });

  const handleCheckNow = async (id: number) => {
    setCheckingId(id);
    try {
      await checkNow(id);
      queryClient.invalidateQueries({ queryKey: ["monitored-apis"] });
      queryClient.invalidateQueries({ queryKey: ["overview-stats"] });
    } catch (err: any) {
      alert(err.response?.data?.detail || "Manual probe rate limit reached. Please wait a moment.");
    } finally {
      setCheckingId(null);
    }
  };

  const handleSelectAll = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.checked) {
      setSelectedIds(monitors.map((m) => m.id));
    } else {
      setSelectedIds([]);
    }
  };

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleBulkPause = async () => {
    if (selectedIds.length === 0) return;
    await bulkPause(selectedIds);
    setSelectedIds([]);
    queryClient.invalidateQueries({ queryKey: ["monitored-apis"] });
  };

  const handleBulkResume = async () => {
    if (selectedIds.length === 0) return;
    await bulkResume(selectedIds);
    setSelectedIds([]);
    queryClient.invalidateQueries({ queryKey: ["monitored-apis"] });
  };

  const handleBulkDelete = async () => {
    if (selectedIds.length === 0) return;
    if (window.confirm(`Are you sure you want to delete ${selectedIds.length} monitors?`)) {
      await bulkDelete(selectedIds);
      setSelectedIds([]);
      queryClient.invalidateQueries({ queryKey: ["monitored-apis"] });
    }
  };

  const filteredMonitors = useMemo(() => {
    return monitors.filter((m) => {
      const matchesSearch =
        m.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        m.url.toLowerCase().includes(searchQuery.toLowerCase());

      if (!matchesSearch) return false;

      if (statusFilter === "ALL") return true;
      if (statusFilter === "PAUSED") return !m.active;
      if (statusFilter === "ACTIVE") return m.active;
      return true;
    });
  }, [monitors, searchQuery, statusFilter]);

  return (
    <AppLayout onOpenAddModal={() => setIsAddModalOpen(true)}>
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Monitored APIs
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Configure, manage and inspect continuous health checks
          </p>
        </div>

        <button
          onClick={() => setIsAddModalOpen(true)}
          className="flex items-center gap-2 px-3 py-1.5 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white transition shadow-xs self-start sm:self-auto"
        >
          <Plus className="w-4 h-4" />
          <span>New Monitor</span>
        </button>
      </div>

      {/* Control Bar: Filters, Search, Bulk Actions */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-3 mb-6 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between shadow-xs">
        <div className="flex items-center gap-2 flex-1 max-w-md">
          <div className="relative w-full">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter by name or target URL..."
              className="w-full pl-8 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-white outline-none focus:border-indigo-500"
            />
          </div>
        </div>

        <div className="flex items-center gap-2">
          {/* Status filter tabs */}
          <div className="flex bg-slate-100 dark:bg-slate-800 p-0.5 rounded-lg text-xs font-medium text-slate-600 dark:text-slate-400">
            {["ALL", "ACTIVE", "PAUSED"].map((f) => (
              <button
                key={f}
                onClick={() => setStatusFilter(f)}
                className={`px-2.5 py-1 rounded-md transition ${
                  statusFilter === f
                    ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white font-semibold shadow-xs"
                    : "hover:text-slate-900 dark:hover:text-white"
                }`}
              >
                {f}
              </button>
            ))}
          </div>

          {/* Bulk Action Controls */}
          {selectedIds.length > 0 && (
            <div className="flex items-center gap-1.5 pl-2 border-l border-slate-200 dark:border-slate-800">
              <span className="text-[11px] font-semibold text-slate-500 mr-1">
                {selectedIds.length} selected:
              </span>
              <button
                onClick={handleBulkPause}
                className="p-1.5 text-xs text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white rounded hover:bg-slate-100 dark:hover:bg-slate-800"
                title="Pause selected"
              >
                <Pause className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={handleBulkResume}
                className="p-1.5 text-xs text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white rounded hover:bg-slate-100 dark:hover:bg-slate-800"
                title="Resume selected"
              >
                <Play className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={handleBulkDelete}
                className="p-1.5 text-xs text-rose-600 hover:text-rose-700 rounded hover:bg-rose-50 dark:hover:bg-rose-950/40"
                title="Delete selected"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Monitors Table */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50/75 dark:bg-slate-800/40 border-b border-slate-200 dark:border-slate-800 text-slate-500 font-semibold uppercase tracking-wider text-[10px]">
              <tr>
                <th className="py-3 px-4 w-10">
                  <input
                    type="checkbox"
                    checked={selectedIds.length === monitors.length && monitors.length > 0}
                    onChange={handleSelectAll}
                    className="rounded border-slate-300 dark:border-slate-700 text-indigo-600 focus:ring-indigo-500"
                  />
                </th>
                <th className="py-3 px-4">Monitor</th>
                <th className="py-3 px-4">Method & URL</th>
                <th className="py-3 px-4">Interval</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {isLoading ? (
                <>
                  <TableRowSkeleton cols={6} />
                  <TableRowSkeleton cols={6} />
                  <TableRowSkeleton cols={6} />
                </>
              ) : filteredMonitors.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-slate-400 text-xs">
                    {searchQuery
                      ? "No monitors match your search query."
                      : "No monitors created yet. Add your first API endpoint to start continuous probing."}
                  </td>
                </tr>
              ) : (
                filteredMonitors.map((api) => {
                  const isSelected = selectedIds.includes(api.id);
                  return (
                    <tr
                      key={api.id}
                      className={`hover:bg-slate-50/60 dark:hover:bg-slate-800/30 transition ${
                        isSelected ? "bg-indigo-50/40 dark:bg-indigo-950/20" : ""
                      }`}
                    >
                      <td className="py-3.5 px-4">
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => toggleSelect(api.id)}
                          className="rounded border-slate-300 dark:border-slate-700 text-indigo-600"
                        />
                      </td>

                      <td className="py-3.5 px-4 font-semibold text-slate-900 dark:text-white">
                        <Link
                          to={`/apis/${api.id}`}
                          className="hover:text-indigo-600 dark:hover:text-indigo-400 flex items-center gap-1.5"
                        >
                          <span>{api.name}</span>
                          <ChevronRight className="w-3.5 h-3.5 opacity-40" />
                        </Link>
                      </td>

                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-2">
                          <span className="font-mono px-1.5 py-0.5 rounded text-[10px] font-bold bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                            {api.method}
                          </span>
                          <span className="text-slate-500 dark:text-slate-400 font-mono text-[11px] truncate max-w-xs">
                            {api.url}
                          </span>
                        </div>
                      </td>

                      <td className="py-3.5 px-4 text-slate-500 dark:text-slate-400">
                        Every {api.monitoring_interval}s
                      </td>

                      <td className="py-3.5 px-4">
                        <span
                          className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                            api.active
                              ? "bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-400"
                              : "bg-slate-100 dark:bg-slate-800 text-slate-500"
                          }`}
                        >
                          <span
                            className={`w-1.5 h-1.5 rounded-full ${
                              api.active ? "bg-emerald-500 animate-pulse" : "bg-slate-400"
                            }`}
                          />
                          {api.active ? "ACTIVE" : "PAUSED"}
                        </span>
                      </td>

                      <td className="py-3.5 px-4 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            onClick={() => handleCheckNow(api.id)}
                            disabled={checkingId === api.id}
                            className="p-1.5 text-slate-500 hover:text-indigo-600 dark:text-slate-400 dark:hover:text-indigo-400 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                            title="Check now"
                          >
                            <RefreshCw className={`w-3.5 h-3.5 ${checkingId === api.id ? "animate-spin text-indigo-500" : ""}`} />
                          </button>

                          <button
                            onClick={() => toggleMutation.mutate({ id: api.id, enable: !api.active })}
                            className="p-1.5 text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                            title={api.active ? "Pause probing" : "Resume probing"}
                          >
                            {api.active ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                          </button>

                          <Link
                            to={`/apis/${api.id}`}
                            className="p-1.5 text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                            title="Analytics & Deep Dive"
                          >
                            <ExternalLink className="w-3.5 h-3.5" />
                          </Link>

                          <button
                            onClick={() => {
                              if (window.confirm(`Delete monitor "${api.name}"?`)) {
                                deleteMutation.mutate(api.id);
                              }
                            }}
                            className="p-1.5 text-slate-400 hover:text-rose-600 rounded-md hover:bg-rose-50 dark:hover:bg-rose-950/40 transition"
                            title="Delete"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      <AddMonitorModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        onSuccess={() => refetch()}
      />
    </AppLayout>
  );
}
