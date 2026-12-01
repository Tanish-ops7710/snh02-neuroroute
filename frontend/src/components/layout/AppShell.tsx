import { useState, type ReactNode } from 'react';
import type { UseHealthStatusResult } from '../../hooks/useHealthStatus';
import type { NavPageId } from '../../types/navigation';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

interface AppShellProps {
  activePage: NavPageId;
  onSelectPage: (page: NavPageId) => void;
  health: UseHealthStatusResult;
  children: ReactNode;
}

export function AppShell({
  activePage,
  onSelectPage,
  health,
  children,
}: AppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-[#070B14] text-slate-100">
      <Sidebar
        activePage={activePage}
        onSelectPage={onSelectPage}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar
          activePage={activePage}
          health={health}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />
        <main className="flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
