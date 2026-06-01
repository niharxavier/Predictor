/**
 * API Client for Life Predictor
 */
import { supabase } from "./supabase";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

// Error handling
class APIError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "APIError";
  }
}

/** Current Supabase access token, or null if signed out. */
async function getAccessToken(): Promise<string | null> {
  const { data } = await supabase.auth.getSession();
  return data.session?.access_token ?? null;
}

/** Build headers with the bearer token attached when authenticated. */
async function authHeaders(
  extra: HeadersInit = {}
): Promise<Record<string, string>> {
  const headers: Record<string, string> = { ...(extra as Record<string, string>) };
  const token = await getAccessToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  return headers;
}

async function fetchAPI(endpoint: string, options: RequestInit = {}) {
  const url = `${API_URL}${endpoint}`;

  const response = await fetch(url, {
    ...options,
    headers: await authHeaders({
      "Content-Type": "application/json",
      ...options.headers,
    }),
  });

  if (!response.ok) {
    const error = await response.text();
    throw new APIError(response.status, error || response.statusText);
  }

  return response.json();
}

// Prediction API
export interface PredictionRequest {
  query: string;
  context_filters?: string[];
  simulation_rounds?: number;
  platform?: "reddit" | "twitter";
  use_relevant_context_only?: boolean;
}

export interface PredictionResponse {
  simulation_id: string;
  status: string;
  estimated_time_seconds?: number;
  message: string;
}

export interface SimulationStatus {
  simulation_id: string;
  status: string;
  message?: string;
  current_round?: number;
  total_rounds?: number;
  progress_percent?: number;
  created_at: string;
  updated_at: string;
}

export interface SimulationResults {
  simulation_id: string;
  query: string;
  status: string;
  report?: any;
  agents?: any[];
  timeline?: any[];
  context_used?: any;
}

export interface SimulationListItem {
  simulation_id: string;
  query: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export async function createPrediction(
  request: PredictionRequest
): Promise<PredictionResponse> {
  return fetchAPI("/api/predict", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function getPredictionStatus(
  simulationId: string
): Promise<SimulationStatus> {
  return fetchAPI(`/api/predict/${simulationId}/status`);
}

export async function getPredictionResults(
  simulationId: string
): Promise<SimulationResults> {
  return fetchAPI(`/api/predict/${simulationId}/results`);
}

export async function listSimulations(): Promise<{ simulations: SimulationListItem[] }> {
  return fetchAPI("/api/predict/list");
}

// Agents (personas) for a simulation
export interface SimulationAgents {
  simulation_id: string;
  count: number;
  agents: Array<Record<string, any>>;
}

export async function getSimulationAgents(id: string): Promise<SimulationAgents> {
  return fetchAPI(`/api/predict/${id}/agents`);
}

// Knowledge graph (Causality Tree) for a simulation
export interface GraphNode {
  uuid: string;
  name: string;
  labels: string[];
  summary: string;
  attributes: Record<string, any>;
}

export interface GraphEdge {
  uuid: string;
  name: string; // relationship label
  fact: string;
  source_node_name: string;
  target_node_name: string;
}

export interface SimulationGraph {
  simulation_id: string;
  graph_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export async function getSimulationGraph(id: string): Promise<SimulationGraph> {
  return fetchAPI(`/api/predict/${id}/graph`);
}

// Voice API
export interface TranscriptionResponse {
  transcript_id: string;
  text: string;
  language?: string;
  duration?: number;
  confidence?: number;
  stored_uri: string;
}

export async function uploadVoice(
  audioBlob: Blob,
  language?: string
): Promise<TranscriptionResponse> {
  const formData = new FormData();
  formData.append("file", audioBlob, "recording.webm");
  if (language) {
    formData.append("language", language);
  }

  // Note: don't set Content-Type — the browser sets the multipart boundary.
  const response = await fetch(`${API_URL}/api/voice/upload`, {
    method: "POST",
    headers: await authHeaders(),
    body: formData,
  });

  if (!response.ok) {
    throw new APIError(response.status, await response.text());
  }

  return response.json();
}

// Ingestion API
export interface IngestResponse {
  status: string;
  message: string;
  items_ingested: number;
  errors?: string[];
}

export async function ingestEmails(params: {
  max_results?: number;
  query?: string;
  days_back?: number;
}): Promise<IngestResponse> {
  return fetchAPI("/api/ingest/email", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export async function ingestSlack(params: {
  channels?: string[];
  days_back?: number;
  include_threads?: boolean;
}): Promise<IngestResponse> {
  return fetchAPI("/api/ingest/slack", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export async function ingestNotion(params: {
  database_ids?: string[];
  include_archived?: boolean;
}): Promise<IngestResponse> {
  return fetchAPI("/api/ingest/notion", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export async function ingestCalendar(params: {
  calendar_ids?: string[];
  days_back?: number;
  days_forward?: number;
}): Promise<IngestResponse> {
  return fetchAPI("/api/ingest/calendar", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export async function ingestDrive(params: {
  max_results?: number;
}): Promise<IngestResponse> {
  return fetchAPI("/api/ingest/drive", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export interface IngestStatus {
  google_connected: boolean;
  connectors: Record<
    string,
    { configured: boolean; connected?: boolean; status: string }
  >;
}

export async function getIngestStatus(): Promise<IngestStatus> {
  return fetchAPI("/api/ingest/status");
}

// Health check
export async function healthCheck(): Promise<any> {
  return fetchAPI("/api/health");
}
