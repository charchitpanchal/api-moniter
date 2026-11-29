import client from "./client";

export interface Incident {
  id: number;
  api_id: number;
  status: "OPEN" | "INVESTIGATING" | "RESOLVED";
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  failure_count: number;
  started_at: string;
  resolved_at: string | null;
  last_error: string | null;
  resolution_time: number | null;
}

export interface AiAnalysis {
  id?: number;
  incident_id?: number;
  severity: string;
  probable_cause: string;
  evidence: string[];
  recommendation: string[];
  summary: string;
  created_at?: string;
}

export const listIncidents = (status?: string, apiId?: number) => {
  let url = "/api/incidents?";
  if (status) url += `status=${status}&`;
  if (apiId) url += `api_id=${apiId}&`;
  return client.get<Incident[]>(url).then((r) => r.data);
};

export const getIncident = (id: number) =>
  client.get<Incident>(`/api/incidents/${id}`).then((r) => r.data);

export const acknowledgeIncident = (id: number) =>
  client.post<Incident>(`/api/incidents/${id}/acknowledge`).then((r) => r.data);

export const resolveIncident = (id: number) =>
  client.post<Incident>(`/api/incidents/${id}/resolve`).then((r) => r.data);

export const analyzeIncident = (id: number) =>
  client.post<AiAnalysis>(`/api/incidents/${id}/analyze`).then((r) => r.data);

export const getAnalysis = (id: number) =>
  client.get<AiAnalysis>(`/api/incidents/${id}/analysis`).then((r) => r.data);

export const getIncidentSummary = (id: number) =>
  client.get<{ incident_id: number; summary: string }>(`/api/incidents/${id}/summary`).then((r) => r.data);
