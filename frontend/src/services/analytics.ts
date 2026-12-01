import { getApiBaseUrl } from './health';
import type {
  ExecutionStatus,
  ExecutionTraceRecord,
  VerificationStatus,
} from './routing';

export interface AnalyticsPoint {
  trace_id: number;
  timestamp: string;
  selected_route: string;
  latency_ms: number;
  total_tokens: number | null;
  confidence_score: number | null;
  escalated: boolean;
  status: ExecutionStatus;
}

export interface AnalyticsSummaryResponse {
  total_executions: number;
  success_count: number;
  error_count: number;
  avg_latency_ms: number | null;
  avg_confidence_score: number | null;
  escalation_count: number;
  total_tokens: number;
  route_distribution: Record<string, number>;
  recent_traces: ExecutionTraceRecord[];
  series: AnalyticsPoint[];
}

export interface NeuroRouteRunOutcome {
  selected_route: string;
  model: string;
  latency_ms: number;
  total_tokens: number | null;
  status: ExecutionStatus;
  confidence_score: number | null;
  verification_status: VerificationStatus | null;
  escalated: boolean;
  answer_preview: string;
  error_message: string | null;
}

export interface BaselineRunOutcome {
  model: string;
  latency_ms: number;
  total_tokens: number | null;
  status: ExecutionStatus;
  verification_status: VerificationStatus | null;
  answer_preview: string;
  error_message: string | null;
}

export interface BenchmarkQueryResult {
  query: string;
  neuroroute: NeuroRouteRunOutcome;
  baseline: BaselineRunOutcome;
}

export interface BenchmarkSummary {
  total_queries: number;
  neuroroute_success_count: number;
  baseline_success_count: number;
  neuroroute_avg_latency_ms: number | null;
  baseline_avg_latency_ms: number | null;
  neuroroute_total_tokens: number;
  baseline_total_tokens: number;
  neuroroute_verifications_passed: number;
  baseline_verifications_passed: number;
  neuroroute_estimated_cost_usd: number;
  baseline_estimated_cost_usd: number;
  latency_diff_pct: number | null;
  token_diff_pct: number | null;
  cost_diff_pct: number | null;
}

export interface BenchmarkRunResponse {
  run_id: string;
  timestamp: string;
  baseline_model: string;
  methodology: string;
  quality_evaluation: string;
  summary: BenchmarkSummary;
  results: BenchmarkQueryResult[];
}

export async function fetchAnalytics(
  days?: number,
  signal?: AbortSignal
): Promise<AnalyticsSummaryResponse> {
  const query = days ? `?days=${encodeURIComponent(days)}` : '';
  const response = await fetch(`${getApiBaseUrl()}/api/v1/analytics${query}`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });
  if (!response.ok) {
    throw new Error(`Analytics request failed with status ${response.status}`);
  }
  return (await response.json()) as AnalyticsSummaryResponse;
}

export async function runBenchmarkSuite(
  queries?: string[],
  baselineModel?: string,
  signal?: AbortSignal
): Promise<BenchmarkRunResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/benchmark/run`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({
      queries: queries && queries.length > 0 ? queries : undefined,
      baseline_model: baselineModel || undefined,
    }),
    signal,
  });
  if (!response.ok) {
    throw new Error(`Benchmark run failed with status ${response.status}`);
  }
  return (await response.json()) as BenchmarkRunResponse;
}
