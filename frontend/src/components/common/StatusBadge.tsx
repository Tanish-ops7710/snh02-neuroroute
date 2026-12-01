import type { ConnectionState } from '../../hooks/useHealthStatus';

interface StatusBadgeProps {
  state: ConnectionState;
  label?: string;
}

export function StatusBadge({ state, label }: StatusBadgeProps) {
  const styles: Record<ConnectionState, string> = {
    online: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
    offline: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
    checking: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
  };

  const dotStyles: Record<ConnectionState, string> = {
    online: 'bg-emerald-400',
    offline: 'bg-rose-400',
    checking: 'bg-amber-400 animate-pulse',
  };

  const defaultLabels: Record<ConnectionState, string> = {
    online: 'Backend Online',
    offline: 'Backend Offline',
    checking: 'Checking API...',
  };

  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${styles[state]}`}
    >
      <span className={`h-2 w-2 rounded-full ${dotStyles[state]}`} />
      {label ?? defaultLabels[state]}
    </span>
  );
}
