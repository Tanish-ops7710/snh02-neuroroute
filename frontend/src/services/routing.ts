import { getApiBaseUrl } from './health';
import type {
  ComplexityClassification,
  ComputationalTier,
} from './complexity';

export type RouteType = 'LIGHTWEIGHT' | 'RETRIEVAL' | 'ADVANCED_REASONING';
export type ExecutionStatus = 'SUCCESS' | 'ERROR';
export type ConfidenceLevel = 'HIGH' | 'MEDIUM' | 'LOW';
export type VerificationStatus = 'PASSED' | 'FAILED' | 'SKIPPED' | 'ERROR';

export interface ConfidenceAssessment {
  confidence_score: number;
  confidence_level: ConfidenceLevel;
  supporting_signals: string[];
  verification_status: VerificationStatus;
}

export interface TokenUsage {
  prompt_tokens: number | null;
  completion_tokens: number | null;
  total_tokens: number | null;
}

export interface RetrievedDocument {
  id: string;
  title: string;
  score: number;
  snippet: string;
}

export interface RouteQueryResponse {
  trace_id: number;
  query: string;
  answer: string;
  selected_route: RouteType;
  initial_route: RouteType;
  final_route: RouteType;
  escalated: boolean;
  escalation_reason: string | null;
  model: string;
  complexity: {
    complexity_score: number;
    classification: ComplexityClassification;
    reasoning: string;
    detected_factors: string[];
    recommended_tier: ComputationalTier;
  };
  confidence: ConfidenceAssessment;
  retrieved_documents: RetrievedDocument[];
  latency_ms: number;
  token_usage: TokenUsage | null;
  status: ExecutionStatus;
  timestamp: string;
}

export interface ExecutionTraceRecord {
  id: number;
  query: string;
  complexity_score: number;
  classification: string;
  selected_route: RouteType;
  initial_route: RouteType | null;
  final_route: RouteType | null;
  escalated: boolean;
  escalation_reason: string | null;
  confidence_score: number | null;
  verification_status: VerificationStatus | null;
  model: string;
  latency_ms: number;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  total_tokens: number | null;
  timestamp: string;
  status: ExecutionStatus;
  error_message: string | null;
}

interface ApiErrorPayload {
  error?: {
    code?: number;
    message?: string;
  };
}

async function parseError(response: Response): Promise<string> {
  let message = `Request failed with status ${response.status}`;
  try {
    const payload = (await response.json()) as ApiErrorPayload;
    if (payload.error?.message) {
      message = payload.error.message;
    }
  } catch {
    // Ignore non-JSON error bodies
  }
  return message;
}

export async function routeQuery(
  query: string,
  signal?: AbortSignal
): Promise<RouteQueryResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/route-query`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ query }),
    signal,
  });

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  return (await response.json()) as RouteQueryResponse;
}

export async function fetchExecutionTraces(
  limit = 50,
  signal?: AbortSignal
): Promise<ExecutionTraceRecord[]> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/traces?limit=${encodeURIComponent(limit)}`,
    {
      method: 'GET',
      headers: {
        Accept: 'application/json',
      },
      signal,
    }
  );

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  return (await response.json()) as ExecutionTraceRecord[];
}
