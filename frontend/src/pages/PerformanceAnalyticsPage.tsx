import { useCallback, useEffect, useState } from 'react';
import { Activity, AlertCircle, RefreshCw } from 'lucide-react';
import {
  fetchAnalytics,
  type AnalyticsSummaryResponse,
} from '../services/analytics';

type DayFilter = 'all' | '1' | '7' | '30';

export function PerformanceAnalyticsPage() {
  const [daysFilter, setDaysFilter] = useState<DayFilter>('all');
  const [data, setData] = useState<AnalyticsSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const days = daysFilter === 'all' ? undefined : Number(daysFilter);
      const res = await fetchAnalytics(days);
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to load performance analytics.'
      );
    } finally {
      setLoading(false);
    }
  }, [daysFilter]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const maxLatency =
    data && data.series.length > 0
      ? Math.max(...data.series.map((p) => p.latency_ms), 1)
      : 1;
  const maxTokens =
    data && data.series.length > 0
      ? Math.max(...data.series.map((p) => p.total_tokens ?? 0), 1)
      : 1;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Header & Date Filter */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-100">
              Performance Analytics
            </h2>
            <p className="text-xs text-slate-400">
              Measured latency, token usage, confidence, and escalation telemetry
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={daysFilter}
            onChange={(e) => setDaysFilter(e.target.value as DayFilter)}
            className="rounded-xl border border-slate-800 bg-[#090E1A] px-3 py-2 text-xs font-medium text-slate-200 focus:border-indigo-500/60 focus:outline-none"
            aria-label="Date range filter"
          >
            <option value="all">All Time</option>
            <option value="1">Last 24 Hours</option>
            <option value="7">Last 7 Days</option>
            <option value="30">Last 30 Days</option>
          </select>

          <button
            type="button"
            onClick={() => void loadAnalytics()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-[#090E1A] px-3 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800/80 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </section>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-sm text-rose-300">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && !data ? (
        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-10 text-center text-sm text-slate-400">
          Loading analytics...
        </div>
      ) : !data || data.total_executions === 0 ? (
        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-10 text-center">
          <p className="text-sm font-medium text-slate-300">
            No execution telemetry available for this range.
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Run queries in the AI Playground or Benchmark Lab to populate charts.
          </p>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Latency Chart */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
            <h3 className="text-sm font-semibold text-slate-100">
              Latency per Execution (ms)
            </h3>
            <p className="mt-0.5 text-xs text-slate-400">
              Average: {data.avg_latency_ms?.toFixed(0) ?? '—'} ms
            </p>
            <div className="mt-5 flex h-40 items-end gap-1.5">
              {data.series.slice(-20).map((point) => {
                const heightPct = Math.max(
                  6,
                  Math.round((point.latency_ms / maxLatency) * 100)
                );
                return (
                  <div
                    key={point.trace_id}
                    className="group relative flex flex-1 flex-col items-center justify-end h-full"
                    title={`#${point.trace_id} (${point.selected_route}): ${point.latency_ms.toFixed(0)} ms`}
                  >
                    <div
                      className="w-full rounded-t bg-gradient-to-t from-blue-600 to-indigo-400 transition-all group-hover:opacity-80"
                      style={{ height: `${heightPct}%` }}
                    />
                  </div>
                );
              })}
            </div>
          </section>

          {/* Token Usage Chart */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
            <h3 className="text-sm font-semibold text-slate-100">
              Token Usage per Execution
            </h3>
            <p className="mt-0.5 text-xs text-slate-400">
              Total reported: {data.total_tokens.toLocaleString()} tokens
            </p>
            <div className="mt-5 flex h-40 items-end gap-1.5">
              {data.series.slice(-20).map((point) => {
                const tokens = point.total_tokens ?? 0;
                const heightPct =
                  tokens > 0 ? Math.max(6, Math.round((tokens / maxTokens) * 100)) : 3;
                return (
                  <div
                    key={point.trace_id}
                    className="group relative flex flex-1 flex-col items-center justify-end h-full"
                    title={`#${point.trace_id}: ${tokens} tokens`}
                  >
                    <div
                      className="w-full rounded-t bg-gradient-to-t from-violet-600 to-fuchsia-400 transition-all group-hover:opacity-80"
                      style={{ height: `${heightPct}%` }}
                    />
                  </div>
                );
              })}
            </div>
          </section>

          {/* Confidence Scores */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
            <h3 className="text-sm font-semibold text-slate-100">
              Confidence Scores (0–100)
            </h3>
            <p className="mt-0.5 text-xs text-slate-400">
              Average: {data.avg_confidence_score?.toFixed(0) ?? '—'}/100
            </p>
            <div className="mt-5 flex h-40 items-end gap-1.5">
              {data.series.slice(-20).map((point) => {
                const conf = point.confidence_score ?? 0;
                const heightPct = Math.max(4, conf);
                return (
                  <div
                    key={point.trace_id}
                    className="group relative flex flex-1 flex-col items-center justify-end h-full"
                    title={`#${point.trace_id}: ${point.confidence_score ?? 'N/A'}/100`}
                  >
                    <div
                      className="w-full rounded-t bg-gradient-to-t from-emerald-600 to-teal-400 transition-all group-hover:opacity-80"
                      style={{ height: `${heightPct}%` }}
                    />
                  </div>
                );
              })}
            </div>
          </section>

          {/* Route Distribution & Escalation Frequency */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
            <h3 className="text-sm font-semibold text-slate-100">
              Route Distribution &amp; Escalations
            </h3>
            <p className="mt-0.5 text-xs text-slate-400">
              Escalations: {data.escalation_count} of {data.total_executions} executions
            </p>
            <div className="mt-5 space-y-3">
              {Object.entries(data.route_distribution).map(([route, count]) => {
                const pct = Math.round((count / data.total_executions) * 100);
                return (
                  <div key={route}>
                    <div className="flex justify-between text-xs">
                      <span className="font-mono text-slate-300">{route}</span>
                      <span className="font-mono text-slate-400">
                        {count} ({pct}%)
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-800">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-blue-500 to-violet-500"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
