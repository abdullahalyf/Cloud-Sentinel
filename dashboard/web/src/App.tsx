import { livePoll, startLiveStream } from './utils/live';
import React, { useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate, Outlet, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { api, ApiError } from './api/client';
import { TopBar } from './components/TopBar';
import { DemoPanel } from './components/DemoPanel';
import { LeftNav } from './components/LeftNav';
import { ConnectionBanner } from './components/ConnectionBanner';
import { ToastProvider } from './components/Toast';
import { FleetView } from './views/FleetView';
import { AgentDetailView } from './views/AgentDetailView';
import { ApprovalsView } from './views/ApprovalsView';
import { IncidentsView } from './views/IncidentsView';
import { CostView } from './views/CostView';
import { GraphView } from './views/GraphView';
import { SettingsView } from './views/SettingsView';
import './styles/base.css';
import './styles/finalRound.css';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchInterval: livePoll,
      retry: (failures, error) => failures < 1 && !(error instanceof ApiError && error.status === 401),
      refetchOnWindowFocus: false,
    },
  },
});

const LayoutShell: React.FC = () => {
  const location = useLocation();
  const [demoOpen, setDemoOpen] = useState(false);
  const openDemo = () => setDemoOpen(true);
  const health = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => api.getHealth(AbortSignal.any([signal, AbortSignal.timeout(12_000)])),
    refetchInterval: (query) => query.state.dataUpdatedAt ? livePoll() : 1000,
    retry: false,
  });
  const demoMode = health.data?.mode === 'fake' || health.data?.mode === 'mock' || import.meta.env.VITE_DEMO === '1';
  return (
    <div className="shell">
      <LeftNav health={health.data} onOpenDemo={demoMode && location.pathname !== '/fleet' ? openDemo : undefined} demoOpen={demoOpen} />
      <div className="content">
        <TopBar health={health.data} demoMode={demoMode} />
        <main role="main" className="main">
          <ConnectionBanner health={health}>
            <div key={location.pathname} className="page-enter">
              <Outlet context={{ openDemo: demoMode ? openDemo : undefined }} />
            </div>
          </ConnectionBanner>
        </main>
      </div>
      {demoMode && <DemoPanel open={demoOpen} onClose={() => setDemoOpen(false)} />}
    </div>
  );
};

export const App: React.FC = () => {
  useEffect(() => startLiveStream(queryClient), []);
  useEffect(() => {
    // automated browsers (screenshots) get the finished frame, not mid-animation
    document.documentElement.dataset.static = navigator.webdriver === true ? 'true' : 'false';
  }, []);
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Routes>
            <Route path="/" element={<LayoutShell />}>
              <Route index element={<Navigate to="/fleet" replace />} />
              <Route path="fleet" element={<FleetView />} />
              <Route path="agents/:id" element={<AgentDetailView />} />
              <Route path="approvals" element={<ApprovalsView />} />
              <Route path="incidents" element={<IncidentsView />} />
              <Route path="incidents/:incidentId" element={<IncidentsView />} />
              <Route path="cost" element={<CostView />} />
              <Route path="graph" element={<GraphView />} />
              <Route path="settings" element={<SettingsView />} />
              <Route path="*" element={<Navigate to="/fleet" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  );
};

export default App;
