import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, RefreshCw, ShieldCheck } from 'lucide-react';
import {
  fetchExecutionTraces,
  type ExecutionTraceRecord,
} from '../services/routing';

export function ConfidenceMonitorPage() {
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
        err instanceof Error ? err.message : 'Failed to load confidence telemetry.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTraces();
  }, [loadTraces]);

  const scoredTraces = traces.filter((t) => t.confidence_score !== null);
  const avgConfidence =
    scoredTraces.length > 0
      ? Math.round(
          scoredTraces.reduce((sum, t) => sum + (t.confidence_score ?? 0), 0) /
            scoredTraces.length
        )
      : null;
  const escalatedCount = traces.filter((t) => t.escalated).length;
  const passedVerifications = traces.filter(
    (t) => t.verification_status === 'PASSED'
  ).length;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Summary Cards */}
      <section className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-5">
          <p className="text-xs font-medium text-slate-400">Average Confidence</p>
          <p className="mt-2 text-2xl font-bold text-slate-100">
            {avgConfidence !== null ? `${avgConfidence}/100` : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Across {scoredTraces.length} assessed trace(s)
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-5">
          <p className="text-xs font-medium text-slate-400">Verifications Passed</p>
          <p className="mt-2 text-2xl font-bold text-emerald-300">
            {passedVerifications}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Independent answer checks
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-5">
          <p className="text-xs font-medium text-slate-400">Automatic Escalations</p>
          <p className="mt-2 text-2xl font-bold text-amber-300">
            {escalatedCount}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Triggered below confidence threshold
          </p>
        </div>
      </section>

      {/* Confidence & Escalation Table */}
      <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6 shadow-xl shadow-black/20">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-100">
                Confidence &amp; Escalation Monitor
              </h2>
              <p className="text-xs text-slate-400">
                Real verification outcomes and route escalations from SQLite traces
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
              Loading confidence records...
            </p>
          ) : traces.length === 0 ? (
            <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-8 text-center">
              <p className="text-sm font-medium text-slate-300">
                No confidence assessments recorded yet.
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Route a query in the AI Playground to inspect confidence and escalation telemetry.
              </p>
            </div>
          ) : (
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-3 pr-4 font-semibold">ID</th>
                  <th className="py-3 pr-4 font-semibold">Query</th>
                  <th className="py-3 pr-4 font-semibold">Confidence</th>
                  <th className="py-3 pr-4 font-semibold">Verification</th>
                  <th className="py-3 pr-4 font-semibold">Route Path</th>
                  <th className="py-3 font-semibold">Escalation Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {traces.map((trace) => (
                  <tr key={trace.id} className="hover:bg-slate-800/20">
                    <td className="py-3 pr-4 font-mono text-slate-400">#{trace.id}</td>
                    <td className="max-w-xs truncate py-3 pr-4 text-slate-200" title={trace.query}>
                      {trace.query}
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-200">
                      {trace.confidence_score !== null ? `${trace.confidence_score}/100` : '—'}
                    </td>
                    <td className="py-3 pr-4 font-mono text-indigo-300">
                      {trace.verification_status ?? '—'}
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-300">
                      {trace.escalated
                        ? `${trace.initial_route ?? '?'} → ${trace.final_route ?? trace.selected_route}`
                        : trace.final_route ?? trace.selected_route}
                    </td>
                    <td className="max-w-xs truncate py-3 text-slate-400" title={trace.escalation_reason ?? ''}>
                      {trace.escalation_reason ?? '—'}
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
