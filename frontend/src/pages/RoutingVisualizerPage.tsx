import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  GitBranch,
  RefreshCw,
  SkipForward,
  XCircle,
} from 'lucide-react';
import {
  fetchExecutionTraces,
  type ExecutionTraceRecord,
  type NodeStatus,
} from '../services/routing';

const NODE_STATUS_STYLES: Record<NodeStatus, string> = {
  EXECUTED: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300',
  SKIPPED: 'border-slate-700 bg-slate-800/50 text-slate-400',
  FAILED: 'border-rose-500/40 bg-rose-500/10 text-rose-300',
  PENDING: 'border-amber-500/40 bg-amber-500/10 text-amber-300',
};

export function RoutingVisualizerPage() {
  const [traces, setTraces] = useState<ExecutionTraceRecord[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTraces = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchExecutionTraces(30);
      const withGraphs = data.filter((t) => t.execution_graph !== null);
      setTraces(withGraphs);
      if (withGraphs.length > 0 && selectedId === null) {
        setSelectedId(withGraphs[0].id);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to load execution graphs.'
      );
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  useEffect(() => {
    void loadTraces();
  }, [loadTraces]);

  const activeTrace =
    traces.find((t) => t.id === selectedId) ?? traces[0] ?? null;
  const graph = activeTrace?.execution_graph ?? null;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
            <GitBranch className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-100">
              Dynamic Execution Graph Visualizer
            </h2>
            <p className="text-xs text-slate-400">
              Inspect per-query planned nodes, dependencies, skipped branches, and
              execution order
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {traces.length > 0 && (
            <select
              value={activeTrace?.id ?? ''}
              onChange={(e) => setSelectedId(Number(e.target.value))}
              className="max-w-xs rounded-xl border border-slate-800 bg-[#090E1A] px-3 py-2 text-xs text-slate-200 focus:border-indigo-500/60 focus:outline-none"
              aria-label="Select trace"
            >
              {traces.map((t) => (
                <option key={t.id} value={t.id}>
                  #{t.id} — {t.query.slice(0, 45)}
                  {t.query.length > 45 ? '...' : ''}
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={() => void loadTraces()}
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

      {!graph ? (
        <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-10 text-center">
          <p className="text-sm font-medium text-slate-300">
            No execution graphs recorded yet.
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Submit a query in the AI Playground to generate and inspect its
            computational execution graph.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Graph Summary */}
          <section className="grid gap-4 sm:grid-cols-4 text-xs">
            <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-4">
              <p className="text-slate-400">Graph ID</p>
              <p className="mt-1 font-mono text-sm font-semibold text-indigo-300">
                {graph.graph_id}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-4">
              <p className="text-slate-400">Executed / Planned</p>
              <p className="mt-1 font-mono text-sm font-semibold text-emerald-300">
                {graph.executed_nodes.length} / {graph.planned_nodes.length}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-4">
              <p className="text-slate-400">Skipped Nodes</p>
              <p className="mt-1 font-mono text-sm font-semibold text-slate-300">
                {graph.skipped_nodes.length}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-4">
              <p className="text-slate-400">Termination</p>
              <p className="mt-1 truncate font-mono text-xs text-slate-200" title={graph.termination_reason}>
                {graph.termination_reason}
              </p>
            </div>
          </section>

          {/* Nodes & Dependencies */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Execution Pathway &amp; Node Dependencies
            </h3>
            <div className="mt-4 space-y-3">
              {graph.nodes.map((node) => (
                <div
                  key={node.id}
                  className="rounded-xl border border-slate-800/80 bg-[#090E1A] p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      {node.status === 'EXECUTED' && (
                        <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                      )}
                      {node.status === 'SKIPPED' && (
                        <SkipForward className="h-4 w-4 text-slate-400" />
                      )}
                      {node.status === 'FAILED' && (
                        <XCircle className="h-4 w-4 text-rose-400" />
                      )}
                      <span className="text-sm font-semibold text-slate-100">
                        {node.label}
                      </span>
                      <span className="font-mono text-[11px] text-slate-500">
                        ({node.id})
                      </span>
                    </div>

                    <div className="flex items-center gap-2">
                      {node.latency_ms !== null && (
                        <span className="font-mono text-xs text-slate-400">
                          {node.latency_ms.toFixed(1)} ms
                        </span>
                      )}
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                          NODE_STATUS_STYLES[node.status]
                        }`}
                      >
                        {node.status}
                      </span>
                    </div>
                  </div>

                  <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-400">
                    <span>
                      Depends on:{' '}
                      <code className="text-slate-300">
                        {node.depends_on.length > 0
                          ? node.depends_on.join(', ')
                          : 'none (root)'}
                      </code>
                    </span>
                    {node.output_summary && (
                      <span className="text-emerald-300/90">
                        Output: {node.output_summary}
                      </span>
                    )}
                    {node.skip_reason && (
                      <span className="text-slate-400">
                        Skip reason: {node.skip_reason}
                      </span>
                    )}
                    {node.error_message && (
                      <span className="text-rose-300">
                        Error: {node.error_message}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
