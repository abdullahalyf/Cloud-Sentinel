import { metric, useMetricTooltip } from './MetricHint';
import { fleetSpend, fmtUsd } from '../utils/costView';
import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { LayoutDashboard, Cpu, ShieldAlert, Activity, DollarSign, Network, Menu, Play, Settings } from 'lucide-react';
import { api } from '../api/client';
import type { HealthResponse } from '../api/types';
import { livePoll } from '../utils/live';
import { DemoPanel } from './DemoPanel';
import { ProgressRing } from './ui';

export const LeftNav: React.FC<{ health?: HealthResponse }> = ({ health }) => {
  const [collapsed, setCollapsed] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);
  const budgetHint = useMetricTooltip(metric.fleetBudget);

  const { data: pendingCalls } = useQuery({ queryKey: ['tool-calls', 'pending'], queryFn: () => api.getToolCalls('pending'), refetchInterval: livePoll, enabled: !!health });
  const { data: pendingHeals } = useQuery({ queryKey: ['heal-proposals', 'pending'], queryFn: () => api.getHealProposals('pending'), refetchInterval: livePoll, enabled: !!health });
  const { data: fleet, error: fleetError } = useQuery({ queryKey: ['fleet'], queryFn: api.getFleet, refetchInterval: livePoll, enabled: !!health });

  const pendingCount = (pendingCalls?.items?.length || 0) + (pendingHeals?.items?.length || 0);
  const isDemo = health?.mode === 'fake' || health?.mode === 'mock' || import.meta.env.VITE_DEMO === '1';
  const agents = fleet?.agents ?? [];
  const spend = fleetSpend(agents);
  const budget = agents.reduce((s, a) => s + a.budget_usd, 0);
  const halted = agents.filter((a) => a.state === 'paused' || a.state === 'killed').length;

  const sections: { title: string; items: { to: string; label: string; icon: React.ReactNode; badge?: number }[] }[] = [
    {
      title: 'Operate',
      items: [
        { to: '/fleet', label: 'Fleet Overview', icon: <LayoutDashboard size={18} /> },
        { to: '/agents/beta', label: 'Agent Details', icon: <Cpu size={18} /> },
        { to: '/approvals', label: 'Approvals Inbox', icon: <ShieldAlert size={18} />, badge: pendingCount > 0 ? pendingCount : undefined },
        { to: '/incidents', label: 'Incidents Replay', icon: <Activity size={18} /> },
        { to: '/settings', label: 'Settings', icon: <Settings size={16} strokeWidth={1.5} /> },
      ],
    },
    {
      title: 'Money & proof',
      items: [
        { to: '/cost', label: 'Cost & ROI', icon: <DollarSign size={18} /> },
        { to: '/graph', label: 'Fleet Graph', icon: <Network size={18} /> },
      ],
    },
  ];

  return (
    <nav role="navigation" aria-label="Main Navigation" className={`sb ${collapsed ? 'collapsed' : ''}`}>
      <div className="sb-brand">
        <span className="brand-symbol" aria-hidden="true" />
        <span className="wordmark sb-hide">CloudSentinel</span>
        <span className="sb-brand-caption sb-hide">v2 · Control tower</span>
        <button type="button" className="corner-btn sb-hide" aria-label="Collapse sidebar" onClick={() => setCollapsed(true)}>
          <Menu size={16} />
        </button>
      </div>
      {collapsed && (
        <button type="button" className="corner-btn" aria-label="Expand sidebar" onClick={() => setCollapsed(false)} style={{ borderRadius: 'var(--radius-md)', alignSelf: 'center', marginBottom: 6 }}>
          <Menu size={16} />
        </button>
      )}

      {isDemo && (
        <button type="button" className="btn" aria-label={collapsed ? 'Run the 3 AM demo' : undefined} aria-expanded={demoOpen} onClick={() => setDemoOpen((o) => !o)} style={{ height: 44, borderRadius: 'var(--radius-md)', justifyContent: collapsed ? 'center' : 'flex-start' }}>
          <Play size={15} color="var(--color-accent)" fill="var(--color-accent)" />
          <span className="sb-hide" style={{ flex: 1, textAlign: 'left' }}>Run the 3 AM demo</span>
        </button>
      )}

      {sections.map((sec) => (
        <div key={sec.title} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <div className="sb-section sb-hide">{sec.title}</div>
          {sec.items.map((it) => (
            <NavLink key={it.to} to={it.to} aria-label={collapsed ? it.label : undefined} title={collapsed ? it.label : undefined} className={({ isActive }) => `sb-item ${isActive ? 'active' : ''}`} style={{ justifyContent: collapsed ? 'center' : undefined }}>
              {it.icon}
              <span className="sb-hide" style={{ flex: 1 }}>{it.label}</span>
              {it.badge !== undefined && <span className="count-badge sb-hide">{it.badge}</span>}
            </NavLink>
          ))}
        </div>
      ))}

      <div style={{ flex: 1 }} />

      {fleet && !fleetError && <NavLink to="/cost" className="card card-hover sb-hide" {...budgetHint.trigger}
        style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)', padding: 'var(--space-3)' }}>
        <ProgressRing value={budget > 0 ? spend / budget : 0} label="Fleet budget used" />
        <div style={{ minWidth: 0 }}>
          <div style={{ fontSize: 'var(--type-micro-size)', color: 'var(--color-text-muted)' }}>Fleet budget used</div>
          <div style={{ fontSize: 'var(--type-body-size)', fontWeight: 700 }}>{fmtUsd(spend)}</div>
          <div style={{ fontSize: 'var(--type-micro-size)', color: 'var(--color-text-muted)' }}>
            of {fmtUsd(budget)} · {halted} halted
          </div>
        </div>
        {budgetHint.tooltip}
      </NavLink>}

      {isDemo && <DemoPanel open={demoOpen} onClose={() => setDemoOpen(false)} />}
    </nav>
  );
};
