import { GitBranch } from 'lucide-react';
import { PlaceholderPage } from '../components/common/PlaceholderPage';

export function RoutingVisualizerPage() {
  return (
    <PlaceholderPage
      title="Routing Visualizer"
      description="Visual topology of NeuroRoute's inference routing graph, fallback chains, and policy decision boundaries."
      icon={GitBranch}
      plannedCapabilities={[
        'Interactive node graph of classifiers, routers, and target models',
        'Policy rule inspection for cost, latency, and quality tiers',
        'Fallback and circuit-breaker path visualization',
        'Live request path highlighting',
      ]}
    />
  );
}
