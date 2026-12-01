export type NavPageId =
  | 'overview'
  | 'playground'
  | 'routing-visualizer'
  | 'execution-traces'
  | 'confidence-monitor'
  | 'performance-analytics'
  | 'benchmark-lab'
  | 'settings';

export interface NavItem {
  id: NavPageId;
  label: string;
  shortDescription: string;
  section: 'core' | 'observability' | 'system';
}

export const NAV_ITEMS: NavItem[] = [
  {
    id: 'overview',
    label: 'Overview',
    shortDescription: 'Platform status and Phase 1 foundation',
    section: 'core',
  },
  {
    id: 'playground',
    label: 'AI Playground',
    shortDescription: 'Interactive prompt testing and route preview',
    section: 'core',
  },
  {
    id: 'routing-visualizer',
    label: 'Routing Visualizer',
    shortDescription: 'Model selection graph and policy topology',
    section: 'core',
  },
  {
    id: 'execution-traces',
    label: 'Execution Traces',
    shortDescription: 'End-to-end request lifecycle inspection',
    section: 'observability',
  },
  {
    id: 'confidence-monitor',
    label: 'Confidence Monitor',
    shortDescription: 'Uncertainty scoring and fallback thresholds',
    section: 'observability',
  },
  {
    id: 'performance-analytics',
    label: 'Performance Analytics',
    shortDescription: 'Latency, throughput, and cost telemetry',
    section: 'observability',
  },
  {
    id: 'benchmark-lab',
    label: 'Benchmark Lab',
    shortDescription: 'Controlled evaluation suites and comparisons',
    section: 'observability',
  },
  {
    id: 'settings',
    label: 'Settings',
    shortDescription: 'Environment, API endpoints, and preferences',
    section: 'system',
  },
];
