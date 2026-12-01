import { Menu, RefreshCw } from 'lucide-react';
import type { UseHealthStatusResult } from '../../hooks/useHealthStatus';
import { NAV_ITEMS, type NavPageId } from '../../types/navigation';
import { StatusBadge } from '../common/StatusBadge';

interface TopbarProps {
  activePage: NavPageId;
  health: UseHealthStatusResult;
  onOpenMobileMenu: () => void;
}

export function Topbar({ activePage, health, onOpenMobileMenu }: TopbarProps) {
  const currentItem = NAV_ITEMS.find((item) => item.id === activePage);

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-800/80 bg-[#070B14]/85 px-4 backdrop-blur-md sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="rounded-lg border border-slate-800 bg-[#0D1322] p-2 text-slate-300 hover:bg-slate-800 lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div>
          <h1 className="text-base font-semibold tracking-tight text-slate-100 sm:text-lg">
            {currentItem?.label ?? 'NeuroRoute'}
          </h1>
          <p className="hidden text-xs text-slate-400 sm:block">
            {currentItem?.shortDescription}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        <StatusBadge state={health.state} />
        <button
          type="button"
          onClick={() => void health.refresh()}
          disabled={health.state === 'checking'}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-[#0D1322] px-2.5 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:border-slate-700 hover:bg-slate-800/80 disabled:opacity-50"
          title="Refresh backend health"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${
              health.state === 'checking' ? 'animate-spin' : ''
            }`}
          />
          <span className="hidden sm:inline">Check</span>
        </button>
      </div>
    </header>
  );
}
