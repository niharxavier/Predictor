/**
 * API Client for Life Predictor
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

// Error handling
class APIError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "APIError";
  }
}

async function fetchAPI(endpoint: string, options: RequestInit = {}) {
  const url = `${API_URL}${endpoint}`;

  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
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

  const response = await fetch(`${API_URL}/api/voice/upload`, {
    method: "POST",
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

// Health check
export async function healthCheck(): Promise<any> {
  return fetchAPI("/api/health");
}
