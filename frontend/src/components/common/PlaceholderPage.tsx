import type { LucideIcon } from 'lucide-react';
import { Clock } from 'lucide-react';

interface PlaceholderPageProps {
  title: string;
  description: string;
  icon: LucideIcon;
  plannedCapabilities: string[];
}

export function PlaceholderPage({
  title,
  description,
  icon: Icon,
  plannedCapabilities,
}: PlaceholderPageProps) {
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="rounded-2xl border border-slate-800/80 bg-[#0D1322]/90 p-8 shadow-xl shadow-black/20">
        <div className="flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-indigo-500/30 bg-indigo-500/10 text-indigo-300">
              <Icon className="h-6 w-6" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="text-xl font-semibold tracking-tight text-slate-100">
                  {title}
                </h2>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-violet-500/30 bg-violet-500/10 px-2.5 py-0.5 text-xs font-medium text-violet-300">
                  <Clock className="h-3 w-3" />
                  Phase 2+
                </span>
              </div>
              <p className="mt-2 text-sm leading-relaxed text-slate-400">
                {description}
              </p>
            </div>
          </div>
        </div>

        <div className="mt-8 border-t border-slate-800/80 pt-6">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Planned Module Scope
          </h3>
          <ul className="mt-4 grid gap-3 sm:grid-cols-2">
            {plannedCapabilities.map((item) => (
              <li
                key={item}
                className="flex items-start gap-3 rounded-xl border border-slate-800/70 bg-[#090E1A] p-3.5 text-sm text-slate-300"
              >
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-400" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
