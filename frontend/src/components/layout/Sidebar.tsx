import {
  Activity,
  FlaskConical,
  GitBranch,
  LayoutDashboard,
  PlaySquare,
  Route,
  Settings,
  ShieldCheck,
  Terminal,
  X,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { NAV_ITEMS, type NavPageId } from '../../types/navigation';

interface SidebarProps {
  activePage: NavPageId;
  onSelectPage: (page: NavPageId) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const PAGE_ICONS: Record<NavPageId, LucideIcon> = {
  overview: LayoutDashboard,
  playground: PlaySquare,
  'routing-visualizer': GitBranch,
  'execution-traces': Terminal,
  'confidence-monitor': ShieldCheck,
  'performance-analytics': Activity,
  'benchmark-lab': FlaskConical,
  settings: Settings,
};

const SECTION_LABELS: Record<'core' | 'observability' | 'system', string> = {
  core: 'Platform',
  observability: 'Observability & Eval',
  system: 'System',
};

export function Sidebar({
  activePage,
  onSelectPage,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const sections: Array<'core' | 'observability' | 'system'> = [
    'core',
    'observability',
    'system',
  ];

  const handleSelect = (id: NavPageId) => {
    onSelectPage(id);
    onCloseMobile();
  };

  return (
    <>
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-800/80 bg-[#090E1A] transition-transform duration-200 ease-out lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand header */}
        <div className="flex h-16 items-center justify-between border-b border-slate-800/80 px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500/25 to-violet-500/25 border border-indigo-400/30 text-indigo-300">
              <Route className="h-5 w-5" />
            </div>
            <div>
              <span className="block text-sm font-semibold tracking-tight text-slate-100">
                NeuroRoute
              </span>
              <span className="block text-[11px] font-medium text-slate-400">
                SNH&apos;26 • Phase 1
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800/70 hover:text-slate-200 lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation groups */}
        <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
          {sections.map((section) => {
            const items = NAV_ITEMS.filter((item) => item.section === section);
            return (
              <div key={section}>
                <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  {SECTION_LABELS[section]}
                </p>
                <div className="mt-2 space-y-1">
                  {items.map((item) => {
                    const Icon = PAGE_ICONS[item.id];
                    const isActive = activePage === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => handleSelect(item.id)}
                        className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-colors ${
                          isActive
                            ? 'bg-gradient-to-r from-blue-500/15 to-violet-500/15 text-indigo-200 border border-indigo-500/30'
                            : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200 border border-transparent'
                        }`}
                      >
                        <Icon
                          className={`h-4 w-4 shrink-0 ${
                            isActive ? 'text-indigo-300' : 'text-slate-500'
                          }`}
                        />
                        <span className="truncate">{item.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </nav>

        {/* Footer */}
        <div className="border-t border-slate-800/80 p-4">
          <div className="rounded-xl border border-slate-800/80 bg-[#0D1322] p-3">
            <p className="text-xs font-medium text-slate-300">Foundation Build</p>
            <p className="mt-0.5 text-[11px] text-slate-500">
              AI inference &amp; routing engines are scheduled for Phase 2.
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}
