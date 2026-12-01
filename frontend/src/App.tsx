import { useState } from 'react';
import { AppShell } from './components/layout/AppShell';
import { useHealthStatus } from './hooks/useHealthStatus';
import { BenchmarkLabPage } from './pages/BenchmarkLabPage';
import { ConfidenceMonitorPage } from './pages/ConfidenceMonitorPage';
import { ExecutionTracesPage } from './pages/ExecutionTracesPage';
import { OverviewPage } from './pages/OverviewPage';
import { PerformanceAnalyticsPage } from './pages/PerformanceAnalyticsPage';
import { PlaygroundPage } from './pages/PlaygroundPage';
import { RoutingVisualizerPage } from './pages/RoutingVisualizerPage';
import { SettingsPage } from './pages/SettingsPage';
import type { NavPageId } from './types/navigation';

export function App() {
  const [activePage, setActivePage] = useState<NavPageId>('overview');
  const health = useHealthStatus();

  const renderPage = () => {
    switch (activePage) {
      case 'overview':
        return <OverviewPage health={health} />;
      case 'playground':
        return <PlaygroundPage />;
      case 'routing-visualizer':
        return <RoutingVisualizerPage />;
      case 'execution-traces':
        return <ExecutionTracesPage />;
      case 'confidence-monitor':
        return <ConfidenceMonitorPage />;
      case 'performance-analytics':
        return <PerformanceAnalyticsPage />;
      case 'benchmark-lab':
        return <BenchmarkLabPage />;
      case 'settings':
        return <SettingsPage health={health} />;
    }
  };

  return (
    <AppShell
      activePage={activePage}
      onSelectPage={setActivePage}
      health={health}
    >
      {renderPage()}
    </AppShell>
  );
}

export default App;
