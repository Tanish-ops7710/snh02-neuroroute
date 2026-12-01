import { useState, type FormEvent } from 'react';
import { AlertCircle, FlaskConical, Loader2, Play } from 'lucide-react';
import {
  runBenchmarkSuite,
  type BenchmarkRunResponse,
} from '../services/analytics';

const DEFAULT_QUERIES_TEXT = [
  'What is the capital of France?',
  'How does NeuroRoute use retrieval-augmented generation (RAG) and lexical scoring?',
  'Design a multi-region active-active distributed database with conflict resolution and bounded staleness.',
].join('\n');

export function BenchmarkLabPage() {
  const [queriesText, setQueriesText] = useState(DEFAULT_QUERIES_TEXT);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<BenchmarkRunResponse | null>(null);

  const handleRun = async (e: FormEvent) => {
    e.preventDefault();
    const queries = queriesText
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean);

    if (queries.length === 0) {
      setError('Enter at least one query (one per line) to benchmark.');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const data = await runBenchmarkSuite(queries);
      setResult(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Benchmark run failed.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Configuration & Run Card */}
      <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6 shadow-xl shadow-black/20">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
              <FlaskConical className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-100">
                Benchmark Lab
              </h2>
              <p className="text-xs text-slate-400">
                Compare NeuroRoute dynamic routing against a fixed-model baseline
                via <code className="text-indigo-300">POST /api/v1/benchmark/run</code>
              </p>
            </div>
          </div>
        </div>

        <form onSubmit={handleRun} className="mt-6 space-y-4">
          <div>
            <label
              htmlFor="benchmark-queries"
              className="block text-xs font-medium uppercase tracking-wider text-slate-400"
            >
              Benchmark Queries (one per line)
            </label>
            <textarea
              id="benchmark-queries"
              rows={4}
              value={queriesText}
              onChange={(e) => setQueriesText(e.target.value)}
              className="mt-2 w-full rounded-xl border border-slate-800 bg-[#090E1A] p-4 font-mono text-xs text-slate-100 focus:border-indigo-500/60 focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-slate-500">
              Executes each query through both NeuroRoute and the fixed-model
              baseline, measuring latency, tokens, and verification outcomes.
            </p>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-5 py-2.5 text-sm font-medium text-white shadow-lg shadow-indigo-950/50 hover:opacity-95 disabled:opacity-50"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Running Benchmark...
                </>
              ) : (
                <>
                  <Play className="h-4 w-4" />
                  Run Benchmark
                </>
              )}
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-sm text-rose-300">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </section>

      {/* Results */}
      {result && (
        <div className="space-y-6">
          {/* Methodology & Summary */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 pb-4">
              <h3 className="text-sm font-semibold text-slate-100">
                Benchmark Run #{result.run_id}
              </h3>
              <span className="font-mono text-xs text-slate-400">
                Baseline: {result.baseline_model}
              </span>
            </div>

            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-4 text-xs text-slate-300">
                <p className="font-semibold text-indigo-300">Methodology</p>
                <p className="mt-1 leading-relaxed text-slate-400">
                  {result.methodology}
                </p>
              </div>
              <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-4 text-xs text-slate-300">
                <p className="font-semibold text-indigo-300">Quality Evaluation</p>
                <p className="mt-1 leading-relaxed text-slate-400">
                  {result.quality_evaluation}
                </p>
              </div>
            </div>

            <div className="mt-5 grid gap-4 sm:grid-cols-4 text-xs">
              <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-3.5">
                <p className="text-slate-400">Avg Latency (NeuroRoute vs Baseline)</p>
                <p className="mt-1.5 font-mono text-sm font-semibold text-slate-100">
                  {result.summary.neuroroute_avg_latency_ms?.toFixed(0) ?? '—'} ms vs{' '}
                  {result.summary.baseline_avg_latency_ms?.toFixed(0) ?? '—'} ms
                </p>
              </div>
              <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-3.5">
                <p className="text-slate-400">Total Tokens (NR vs Baseline)</p>
                <p className="mt-1.5 font-mono text-sm font-semibold text-slate-100">
                  {result.summary.neuroroute_total_tokens} vs{' '}
                  {result.summary.baseline_total_tokens}
                </p>
              </div>
              <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-3.5">
                <p className="text-slate-400">Success Rate (NR vs Baseline)</p>
                <p className="mt-1.5 font-mono text-sm font-semibold text-slate-100">
                  {result.summary.neuroroute_success_count}/{result.summary.total_queries} vs{' '}
                  {result.summary.baseline_success_count}/{result.summary.total_queries}
                </p>
              </div>
              <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-3.5">
                <p className="text-slate-400">Verifications Passed</p>
                <p className="mt-1.5 font-mono text-sm font-semibold text-slate-100">
                  {result.summary.neuroroute_verifications_passed} vs{' '}
                  {result.summary.baseline_verifications_passed}
                </p>
              </div>
            </div>
          </section>

          {/* Per-Query Comparison Table */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6 overflow-x-auto">
            <h3 className="text-sm font-semibold text-slate-100">
              Per-Query Comparison
            </h3>
            <table className="mt-4 w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2.5 pr-4 font-semibold">Query</th>
                  <th className="py-2.5 pr-4 font-semibold">NeuroRoute</th>
                  <th className="py-2.5 pr-4 font-semibold">NR Latency / Tokens</th>
                  <th className="py-2.5 pr-4 font-semibold">Baseline</th>
                  <th className="py-2.5 font-semibold">BL Latency / Tokens</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {result.results.map((row, idx) => (
                  <tr key={idx}>
                    <td className="max-w-xs truncate py-3 pr-4 text-slate-200" title={row.query}>
                      {row.query}
                    </td>
                    <td className="py-3 pr-4 font-mono text-indigo-300">
                      {row.neuroroute.selected_route} ({row.neuroroute.verification_status ?? row.neuroroute.status})
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-300">
                      {row.neuroroute.latency_ms.toFixed(0)} ms / {row.neuroroute.total_tokens ?? '—'}
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-300">
                      {row.baseline.model} ({row.baseline.verification_status ?? row.baseline.status})
                    </td>
                    <td className="py-3 font-mono text-slate-300">
                      {row.baseline.latency_ms.toFixed(0)} ms / {row.baseline.total_tokens ?? '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </div>
      )}
    </div>
  );
}
