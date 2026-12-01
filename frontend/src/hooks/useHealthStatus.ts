import { useCallback, useEffect, useState } from 'react';
import { fetchBackendHealth, type HealthResponse } from '../services/health';

export type ConnectionState = 'checking' | 'online' | 'offline';

export interface UseHealthStatusResult {
  state: ConnectionState;
  data: HealthResponse | null;
  error: string | null;
  lastChecked: Date | null;
  refresh: () => Promise<void>;
}

export function useHealthStatus(pollIntervalMs = 15000): UseHealthStatusResult {
  const [state, setState] = useState<ConnectionState>('checking');
  const [data, setData] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);

  const checkHealth = useCallback(async (signal?: AbortSignal) => {
    try {
      const result = await fetchBackendHealth(signal);
      setData(result);
      setState(result.status === 'ok' ? 'online' : 'offline');
      setError(null);
      setLastChecked(new Date());
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        return;
      }
      setState('offline');
      setData(null);
      setError(err instanceof Error ? err.message : 'Unable to reach backend');
      setLastChecked(new Date());
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void checkHealth(controller.signal);

    const intervalId = window.setInterval(() => {
      void checkHealth();
    }, pollIntervalMs);

    return () => {
      controller.abort();
      window.clearInterval(intervalId);
    };
  }, [checkHealth, pollIntervalMs]);

  const refresh = useCallback(async () => {
    setState('checking');
    await checkHealth();
  }, [checkHealth]);

  return { state, data, error, lastChecked, refresh };
}
