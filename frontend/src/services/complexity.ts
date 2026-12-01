import { getApiBaseUrl } from './health';

export type ComplexityClassification = 'EASY' | 'MEDIUM' | 'HARD';
export type ComputationalTier = 'LOW_COST_FAST' | 'BALANCED' | 'HIGH_CAPABILITY';

export interface ComplexityAnalysisResponse {
  complexity_score: number;
  classification: ComplexityClassification;
  reasoning: string;
  detected_factors: string[];
  recommended_tier: ComputationalTier;
  model: string;
}

interface ApiErrorPayload {
  error?: {
    code?: number;
    message?: string;
  };
}

export async function analyzeQueryComplexity(
  query: string,
  signal?: AbortSignal
): Promise<ComplexityAnalysisResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/analyze-complexity`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ query }),
    signal,
  });

  if (!response.ok) {
    let errorMessage = `Request failed with status ${response.status}`;
    try {
      const payload = (await response.json()) as ApiErrorPayload;
      if (payload.error?.message) {
        errorMessage = payload.error.message;
      }
    } catch {
      // Ignore JSON parse errors on non-JSON error responses
    }
    throw new Error(errorMessage);
  }

  return (await response.json()) as ComplexityAnalysisResponse;
}
