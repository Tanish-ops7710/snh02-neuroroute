import { useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  GitBranch,
  Server,
  ShieldCheck,
  Sparkles,
  WifiOff,
} from 'lucide-react';
import type { UseHealthStatusResult } from '../hooks/useHealthStatus';
import {
  fetchAnalytics,
  type AnalyticsSummaryResponse,
} from '../services/analytics';
import { getApiBaseUrl } from '../services/health';
import { StatusBadge } from '../components/common/StatusBadge';

interface OverviewPageProps {
  health: UseHealthStatusResult;
}

export function OverviewPage({ health }: OverviewPageProps) {
  const apiBaseUrl = getApiBaseUrl();
  const [analytics, setAnalytics] = useState<AnalyticsSummaryResponse | null>(null);
  const [analyticsError, setAnalyticsError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchAnalytics(undefined, controller.signal)
      .then((data) => {
        setAnalytics(data);
        setAnalyticsError(null);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setAnalyticsError(
          err instanceof Error ? err.message : 'Unable to load analytics.'
        );
      });
    return () => controller.abort();
  }, []);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Hero Banner */}
      <section className="rounded-2xl border border-slate-800/80 bg-gradient-to-br from-[#0D1322] via-[#0D1322] to-indigo-950/30 p-6 sm:p-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-300">
              <Sparkles className="h-3.5 w-3.5" />
              SNH&apos;26 • NeuroRoute Control Plane
            </span>
            <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-100">
              Platform Overview
            </h2>
            <p className="mt-1.5 max-w-2xl text-sm text-slate-400">
              Live system activity, route distribution, confidence summaries, and
              recent executions from SQLite traces.
            </p>
          </div>
          <div className="shrink-0">
            <StatusBadge state={health.state} />
          </div>
        </div>
      </section>

      {/* Real Activity Summary Cards */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-5">
          <div className="flex items-center justify-between text-slate-400">
            <span className="text-xs font-medium">Total Executions</span>
            <Activity className="h-4 w-4 text-blue-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-100">
            {analytics ? analytics.total_executions : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {analytics
              ? `${analytics.success_count} success • ${analytics.error_count} error`
              : 'Loading traces...'}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-5">
          <div className="flex items-center justify-between text-slate-400">
            <span className="text-xs font-medium">Average Latency</span>
            <GitBranch className="h-4 w-4 text-indigo-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-100">
            {analytics?.avg_latency_ms != null
              ? `${analytics.avg_latency_ms.toFixed(0)} ms`
              : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Measured end-to-end execution
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-5">
          <div className="flex items-center justify-between text-slate-400">
            <span className="text-xs font-medium">Average Confidence</span>
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-100">
            {analytics?.avg_confidence_score != null
              ? `${analytics.avg_confidence_score.toFixed(0)}/100`
              : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {analytics
              ? `${analytics.escalation_count} escalation(s)`
              : 'Observable + verified'}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-5">
          <div className="flex items-center justify-between text-slate-400">
            <span className="text-xs font-medium">Total Tokens</span>
            <Sparkles className="h-4 w-4 text-violet-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-100">
            {analytics ? analytics.total_tokens.toLocaleString() : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Reported by Gemini API
          </p>
        </div>
      </section>

      {analyticsError && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
          {analyticsError}
        </div>
      )}

      {/* Backend Connectivity & Route Distribution */}
      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-blue-500/30 bg-blue-500/10 text-blue-300">
                <Server className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-100">
                  Backend API Connectivity
                </h3>
                <p className="text-xs text-slate-400">
                  Live status from <code className="text-indigo-300">GET /api/v1/health</code>
                </p>
              </div>
            </div>
            {health.state === 'online' ? (
              <CheckCircle2 className="h-5 w-5 text-emerald-400" />
            ) : (
              <WifiOff className="h-5 w-5 text-rose-400" />
            )}
          </div>

          <dl className="mt-5 space-y-2.5 border-t border-slate-800/80 pt-4 text-sm">
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">Endpoint</dt>
              <dd className="font-mono text-xs text-slate-200">
                {apiBaseUrl}/api/v1/health
              </dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">Service</dt>
              <dd className="font-mono text-xs text-slate-200">
                {health.data?.service ?? 'Unavailable'}
              </dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">Version</dt>
              <dd className="font-mono text-xs text-slate-200">
                {health.data?.version ?? '—'}
              </dd>
            </div>
          </dl>
        </div>

        {/* Route Distribution */}
        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
          <h3 className="text-sm font-semibold text-slate-100">
            Route Distribution
          </h3>
          <p className="mt-1 text-xs text-slate-400">
            Share of executions across LIGHTWEIGHT, RETRIEVAL, and ADVANCED_REASONING
          </p>

          {analytics && analytics.total_executions > 0 ? (
            <div className="mt-5 space-y-3">
              {Object.entries(analytics.route_distribution).map(([route, count]) => {
                const pct = Math.round((count / analytics.total_executions) * 100);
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
          ) : (
            <p className="mt-6 text-xs text-slate-500">
              No route executions recorded yet.
            </p>
          )}
        </div>
      </section>

      {/* Recent Executions */}
      {analytics && analytics.recent_traces.length > 0 && (
        <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
          <h3 className="text-sm font-semibold text-slate-100">
            Recent Executions
          </h3>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2.5 pr-4 font-semibold">ID</th>
                  <th className="py-2.5 pr-4 font-semibold">Query</th>
                  <th className="py-2.5 pr-4 font-semibold">Route</th>
                  <th className="py-2.5 pr-4 font-semibold">Confidence</th>
                  <th className="py-2.5 font-semibold">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {analytics.recent_traces.slice(0, 5).map((t) => (
                  <tr key={t.id}>
                    <td className="py-2.5 pr-4 font-mono text-slate-400">#{t.id}</td>
                    <td className="max-w-xs truncate py-2.5 pr-4 text-slate-200">
                      {t.query}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-indigo-300">
                      {t.final_route ?? t.selected_route}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-slate-300">
                      {t.confidence_score !== null ? `${t.confidence_score}/100` : '—'}
                    </td>
                    <td className="py-2.5 font-mono text-slate-400">
                      {t.latency_ms.toFixed(0)} ms
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
