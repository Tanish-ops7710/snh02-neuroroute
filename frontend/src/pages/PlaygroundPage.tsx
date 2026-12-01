import { useState, type FormEvent } from 'react';
import {
  AlertCircle,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  Clock,
  Cpu,
  GitBranch,
  Loader2,
  PlaySquare,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import type { ComplexityClassification } from '../services/complexity';
import {
  routeMultimodalQuery,
  routeQuery,
  type RouteQueryResponse,
  type RouteType,
} from '../services/routing';

const CLASSIFICATION_STYLES: Record<ComplexityClassification, string> = {
  EASY: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
  MEDIUM: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
  HARD: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
};

const ROUTE_LABELS: Record<RouteType, string> = {
  LIGHTWEIGHT: 'Lightweight Route (Flash-Lite)',
  RETRIEVAL: 'Retrieval Route (Local KB + Gemini)',
  ADVANCED_REASONING: 'Advanced Reasoning Route',
};

export function PlaygroundPage() {
  const [query, setQuery] = useState('');
  const [mediaFile, setMediaFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RouteQueryResponse | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) {
      setError('Please enter a query to route.');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data = mediaFile
        ? await routeMultimodalQuery(trimmed, mediaFile)
        : await routeQuery(trimmed);
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to route query.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* Query Input Card */}
      <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6 shadow-xl shadow-black/20">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
              <PlaySquare className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-100">
                Intelligent Routing Playground
              </h2>
              <p className="text-xs text-slate-400">
                Classifies complexity and executes via{' '}
                <code className="text-indigo-300">POST /api/v1/route-query</code>
              </p>
            </div>
          </div>

          <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-violet-500/30 bg-violet-500/10 px-3 py-1 text-xs font-medium text-violet-300">
            <Sparkles className="h-3.5 w-3.5" />
            Phase 3 • Routing Engine Active
          </span>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label
              htmlFor="route-query-input"
              className="block text-xs font-medium uppercase tracking-wider text-slate-400"
            >
              User Query
            </label>
            <textarea
              id="route-query-input"
              rows={4}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a simple question, a technical retrieval question, or a complex architectural problem..."
              className="mt-2 w-full rounded-xl border border-slate-800 bg-[#090E1A] p-4 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500/60 focus:outline-none focus:ring-1 focus:ring-indigo-500/40"
            />
          </div>

          <div>
            <label
              htmlFor="media-upload"
              className="block text-xs font-medium uppercase tracking-wider text-slate-400"
            >
              Optional Image or Audio Attachment (max 10 MB)
            </label>
            <div className="mt-2 flex flex-wrap items-center gap-3">
              <input
                id="media-upload"
                type="file"
                accept="image/png,image/jpeg,image/webp,image/gif,audio/mpeg,audio/mp3,audio/wav,audio/ogg,audio/webm,audio/mp4"
                onChange={(e) => {
                  const f = e.target.files?.[0] ?? null;
                  if (f && f.size > 10 * 1024 * 1024) {
                    setError('File exceeds 10 MB limit.');
                    setMediaFile(null);
                    return;
                  }
                  setError(null);
                  setMediaFile(f);
                }}
                className="text-xs text-slate-300 file:mr-3 file:rounded-lg file:border file:border-slate-700 file:bg-[#090E1A] file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-slate-200 hover:file:bg-slate-800"
              />
              {mediaFile && (
                <button
                  type="button"
                  onClick={() => setMediaFile(null)}
                  className="text-xs text-rose-300 hover:underline"
                >
                  Clear ({mediaFile.name})
                </button>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-slate-500">
              Automatically selects Lightweight, Retrieval, or Advanced Reasoning
              route and records an execution trace.
            </p>
            <button
              type="submit"
              disabled={loading || !query.trim()}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-5 py-2.5 text-sm font-medium text-white shadow-lg shadow-indigo-950/50 transition-opacity hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Routing &amp; Executing...
                </>
              ) : (
                <>
                  <Cpu className="h-4 w-4" />
                  Route Query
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

      {/* Routing Result */}
      {result && (
        <div className="space-y-6">
          {/* Execution Metadata */}
          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-4">
              <p className="text-xs font-medium text-slate-400">Selected Route</p>
              <div className="mt-2 flex items-center gap-2 text-sm font-semibold text-indigo-300">
                <GitBranch className="h-4 w-4 shrink-0" />
                <span>{ROUTE_LABELS[result.selected_route]}</span>
              </div>
              <p className="mt-1 font-mono text-[11px] text-slate-500">
                Model: {result.model}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-4">
              <p className="text-xs font-medium text-slate-400">Complexity</p>
              <div className="mt-2 flex items-center gap-2.5">
                <span className="text-xl font-bold text-slate-100">
                  {result.complexity.complexity_score}/100
                </span>
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                    CLASSIFICATION_STYLES[result.complexity.classification]
                  }`}
                >
                  {result.complexity.classification}
                </span>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-4">
              <p className="text-xs font-medium text-slate-400">Execution Time</p>
              <div className="mt-2 flex items-center gap-2 text-xl font-bold text-slate-100">
                <Clock className="h-4 w-4 text-blue-400" />
                <span>{result.latency_ms.toFixed(0)} ms</span>
              </div>
              {result.token_usage?.total_tokens != null && (
                <p className="mt-1 font-mono text-[11px] text-slate-500">
                  Tokens: {result.token_usage.total_tokens}
                </p>
              )}
            </div>

            <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-4">
              <p className="text-xs font-medium text-slate-400">Status</p>
              <div className="mt-2 flex items-center gap-2 text-sm font-semibold text-emerald-300">
                <CheckCircle2 className="h-4 w-4" />
                <span>{result.termination_reason ?? result.status}</span>
              </div>
              <p className="mt-1 font-mono text-[11px] text-slate-500">
                Trace #{result.trace_id}
                {result.estimated_cost_usd != null
                  ? ` • Est. $${result.estimated_cost_usd.toFixed(6)}`
                  : ''}
              </p>
            </div>
          </section>

          {/* Escalation Notice (when triggered) */}
          {result.escalated && (
            <div className="flex items-start gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200">
              <ArrowUpRight className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" />
              <div>
                <p className="font-semibold">
                  Automatic Escalation: {result.initial_route} → {result.final_route}
                </p>
                {result.escalation_reason && (
                  <p className="mt-0.5 text-xs text-amber-300/90">
                    {result.escalation_reason}
                  </p>
                )}
              </div>
            </div>
          )}

          {/* Final Answer */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6 shadow-xl shadow-black/20">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Generated Answer
            </h3>
            <div className="mt-3 whitespace-pre-wrap rounded-xl border border-slate-800/70 bg-[#090E1A] p-4 text-sm leading-relaxed text-slate-200">
              {result.answer}
            </div>
          </section>

          {/* External Tool Executions */}
          {result.tool_executions && result.tool_executions.length > 0 && (
            <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                External Tool Invocations
              </h3>
              <div className="mt-3 space-y-2.5">
                {result.tool_executions.map((tool, idx) => (
                  <div
                    key={`${tool.tool_name}-${idx}`}
                    className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-3.5 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-indigo-300">
                        {tool.tool_name} ({tool.input_summary})
                      </span>
                      <span className="font-mono text-slate-400">
                        {tool.status} • {tool.latency_ms.toFixed(1)} ms
                      </span>
                    </div>
                    {tool.output_summary && (
                      <p className="mt-1.5 text-slate-300">{tool.output_summary}</p>
                    )}
                    {tool.error_message && (
                      <p className="mt-1.5 text-rose-300">{tool.error_message}</p>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Retrieved Documents (when Retrieval Route was used) */}
          {result.retrieved_documents.length > 0 && (
            <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
              <div className="flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-indigo-300" />
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Retrieved Local Knowledge Base Context
                </h3>
              </div>
              <div className="mt-3 space-y-2.5">
                {result.retrieved_documents.map((doc) => (
                  <div
                    key={doc.id}
                    className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-3.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-indigo-300">
                        {doc.title}
                      </span>
                      <span className="font-mono text-[11px] text-slate-500">
                        score: {doc.score}
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                      {doc.snippet}
                    </p>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Confidence & Verification Assessment */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-2.5">
                <ShieldCheck className="h-4 w-4 text-indigo-300" />
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Confidence &amp; Verification
                </h3>
              </div>
              <div className="flex items-center gap-2.5">
                <span className="font-mono text-sm font-semibold text-slate-100">
                  {result.confidence.confidence_score}/100 ({result.confidence.confidence_level})
                </span>
                <span className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-0.5 text-xs font-medium text-indigo-300">
                  Verification: {result.confidence.verification_status}
                </span>
              </div>
            </div>

            {result.confidence.supporting_signals.length > 0 && (
              <ul className="mt-3 flex flex-wrap gap-2">
                {result.confidence.supporting_signals.map((signal) => (
                  <li
                    key={signal}
                    className="rounded-lg border border-slate-800 bg-[#090E1A] px-3 py-1.5 text-xs text-slate-300"
                  >
                    {signal}
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* Complexity Reasoning & Factors */}
          <section className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Complexity Analysis
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">
              {result.complexity.reasoning}
            </p>
            {result.complexity.detected_factors.length > 0 && (
              <ul className="mt-3 flex flex-wrap gap-2">
                {result.complexity.detected_factors.map((factor) => (
                  <li
                    key={factor}
                    className="rounded-lg border border-slate-800 bg-[#090E1A] px-3 py-1 text-xs text-slate-300"
                  >
                    {factor}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
