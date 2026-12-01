import { getApiBaseUrl } from './health';
import type {
  ComplexityClassification,
  ComputationalTier,
} from './complexity';

export type RouteType = 'LIGHTWEIGHT' | 'RETRIEVAL' | 'ADVANCED_REASONING';
export type ExecutionStatus = 'SUCCESS' | 'ERROR';
export type ConfidenceLevel = 'HIGH' | 'MEDIUM' | 'LOW';
export type VerificationStatus = 'PASSED' | 'FAILED' | 'SKIPPED' | 'ERROR';

export type NodeStatus = 'PENDING' | 'EXECUTED' | 'SKIPPED' | 'FAILED';

export interface ExecutionNode {
  id: string;
  type: string;
  label: string;
  depends_on: string[];
  condition: string | null;
  status: NodeStatus;
  latency_ms: number | null;
  skip_reason: string | null;
  output_summary: string | null;
  error_message: string | null;
}

export interface ExecutionEdge {
  source: string;
  target: string;
  condition: string | null;
}

export interface ExecutionGraph {
  graph_id: string;
  nodes: ExecutionNode[];
  edges: ExecutionEdge[];
  planned_nodes: string[];
  executed_nodes: string[];
  skipped_nodes: string[];
  execution_order: string[];
  termination_reason: string;
}

export interface BudgetSummary {
  max_input_tokens: number;
  max_output_tokens: number;
  max_total_tokens: number;
  max_execution_time_ms: number;
  max_estimated_cost_usd: number;
  used_input_tokens: number;
  used_output_tokens: number;
  used_total_tokens: number;
  remaining_total_tokens: number;
  elapsed_ms: number;
  estimated_cost_usd: number | null;
  pricing_version: string;
  termination_reason: string;
}

export interface ToolExecutionRecord {
  tool_name: string;
  input_summary: string;
  output_summary: string;
  status: 'SUCCESS' | 'FAILED' | 'SKIPPED';
  latency_ms: number;
  error_message: string | null;
}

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
  execution_graph: ExecutionGraph | null;
  tool_executions: ToolExecutionRecord[];
  retrieved_documents: RetrievedDocument[];
  latency_ms: number;
  token_usage: TokenUsage | null;
  estimated_cost_usd: number | null;
  termination_reason: string | null;
  budget_summary: BudgetSummary | null;
  modality: string;
  media_filename: string | null;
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
  execution_graph: ExecutionGraph | null;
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

export async function routeMultimodalQuery(
  query: string,
  file: File,
  signal?: AbortSignal
): Promise<RouteQueryResponse> {
  const formData = new FormData();
  formData.append('query', query);
  formData.append('file', file);

  const response = await fetch(`${getApiBaseUrl()}/api/v1/route-multimodal`, {
    method: 'POST',
    body: formData,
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
