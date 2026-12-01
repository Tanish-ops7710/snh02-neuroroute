import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, RefreshCw, Terminal } from 'lucide-react';
import {
  fetchExecutionTraces,
  type ExecutionTraceRecord,
} from '../services/routing';

export function ExecutionTracesPage() {
  const [traces, setTraces] = useState<ExecutionTraceRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTraces = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchExecutionTraces(50);
      setTraces(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to load execution traces.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTraces();
  }, [loadTraces]);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6 shadow-xl shadow-black/20">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
              <Terminal className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-100">
                Execution Traces
              </h2>
              <p className="text-xs text-slate-400">
                Persisted routing history from{' '}
                <code className="text-indigo-300">GET /api/v1/traces</code>
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => void loadTraces()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-800 bg-[#090E1A] px-3.5 py-2 text-xs font-medium text-slate-300 hover:border-slate-700 hover:bg-slate-800/80 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        {error && (
          <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-sm text-rose-300">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="mt-6 overflow-x-auto">
          {loading && traces.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-400">
              Loading execution traces...
            </p>
          ) : traces.length === 0 ? (
            <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-8 text-center">
              <p className="text-sm font-medium text-slate-300">
                No execution traces recorded yet.
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Submit a query in the AI Playground to record your first routing trace.
              </p>
            </div>
          ) : (
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-3 pr-4 font-semibold">ID</th>
                  <th className="py-3 pr-4 font-semibold">Query</th>
                  <th className="py-3 pr-4 font-semibold">Complexity</th>
                  <th className="py-3 pr-4 font-semibold">Route</th>
                  <th className="py-3 pr-4 font-semibold">Model</th>
                  <th className="py-3 pr-4 font-semibold">Latency</th>
                  <th className="py-3 pr-4 font-semibold">Tokens</th>
                  <th className="py-3 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {traces.map((trace) => (
                  <tr key={trace.id} className="hover:bg-slate-800/20">
                    <td className="py-3 pr-4 font-mono text-slate-400">
                      #{trace.id}
                    </td>
                    <td className="max-w-xs truncate py-3 pr-4 text-slate-200" title={trace.query}>
                      {trace.query}
                    </td>
                    <td className="py-3 pr-4">
                      <span className="font-mono text-slate-200">
                        {trace.classification} ({trace.complexity_score})
                      </span>
                    </td>
                    <td className="py-3 pr-4 font-mono text-indigo-300">
                      {trace.selected_route}
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-400">
                      {trace.model}
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-300">
                      {trace.latency_ms.toFixed(0)} ms
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-400">
                      {trace.total_tokens ?? '—'}
                    </td>
                    <td className="py-3">
                      <span
                        className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                          trace.status === 'SUCCESS'
                            ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                            : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
                        }`}
                      >
                        {trace.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </div>
  );
}
