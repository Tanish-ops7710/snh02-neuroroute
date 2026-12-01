import { Settings as SettingsIcon } from 'lucide-react';
import type { UseHealthStatusResult } from '../hooks/useHealthStatus';
import { getApiBaseUrl } from '../services/health';
import { StatusBadge } from '../components/common/StatusBadge';

interface SettingsPageProps {
  health: UseHealthStatusResult;
}

export function SettingsPage({ health }: SettingsPageProps) {
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-6 sm:p-8">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
              <SettingsIcon className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-100">
                Platform Settings
              </h2>
              <p className="text-xs text-slate-400">
                Active environment configuration for Phase 1
              </p>
            </div>
          </div>
          <StatusBadge state={health.state} />
        </div>

        <div className="mt-6 space-y-4 border-t border-slate-800/80 pt-6">
          <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Backend API Base URL
            </p>
            <p className="mt-1.5 font-mono text-sm text-slate-200">
              {getApiBaseUrl()}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Configured via <code className="text-slate-300">VITE_API_BASE_URL</code> in{' '}
              <code className="text-slate-300">frontend/.env</code>.
            </p>
          </div>

          <div className="rounded-xl border border-slate-800/70 bg-[#090E1A] p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Provider &amp; Routing Configuration
            </p>
            <p className="mt-1.5 text-sm text-slate-400">
              Model provider keys, routing thresholds, and fallback policies will be
              configurable here in Phase 2.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
