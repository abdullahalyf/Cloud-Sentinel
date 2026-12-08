import React, { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { LayoutDashboard, Cpu, ShieldAlert, Activity, DollarSign, Network, Menu, PanelLeftClose, PanelLeftOpen, Play, Settings, X } from 'lucide-react';
import { api } from '../api/client';
import type { HealthResponse } from '../api/types';
import { livePoll } from '../utils/live';
import { useCompactLayout } from '../utils/useCompactLayout';

export const LeftNav: React.FC<{ health?: HealthResponse; onOpenDemo?: () => void; demoOpen: boolean }> = ({ health, onOpenDemo, demoOpen }) => {
  const compact = useCompactLayout();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const expanded = compact ? mobileOpen : !collapsed;
  const toggleLabel = compact
    ? (expanded ? 'Close navigation' : 'Open navigation')
    : (expanded ? 'Collapse sidebar' : 'Expand sidebar');
  const ToggleIcon = compact ? (expanded ? X : Menu) : (expanded ? PanelLeftClose : PanelLeftOpen);
  const closeMobile = () => setMobileOpen(false);

  const { data: pendingCalls } = useQuery({ queryKey: ['tool-calls', 'pending'], queryFn: () => api.getToolCalls('pending'), refetchInterval: livePoll, enabled: !!health });
  const { data: pendingHeals } = useQuery({ queryKey: ['heal-proposals', 'pending'], queryFn: () => api.getHealProposals('pending'), refetchInterval: livePoll, enabled: !!health });

  const pendingCount = (pendingCalls?.items?.length || 0) + (pendingHeals?.items?.length || 0);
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
      title: 'Analysis',
      items: [
        { to: '/cost', label: 'Cost & ROI', icon: <DollarSign size={18} /> },
        { to: '/graph', label: 'Fleet Graph', icon: <Network size={18} /> },
      ],
    },
  ];

  return (
    <nav role="navigation" aria-label="Main Navigation" className={`sb ${!compact && collapsed ? 'collapsed' : ''}`}>
      <Link to="/fleet" className="sb-home" aria-label="CloudSentinel home" onClick={closeMobile}>
        <span className="brand-symbol" aria-hidden="true" />
        <span className="wordmark sb-hide">CloudSentinel</span>
      </Link>
      <button
        type="button"
        className="sb-toggle btn"
        aria-label={toggleLabel}
        aria-expanded={expanded}
        aria-controls="main-navigation-links"
        onClick={() => compact ? setMobileOpen(!mobileOpen) : setCollapsed(!collapsed)}
      >
        <ToggleIcon size={17} aria-hidden="true" />
        {!compact && expanded && <span>Collapse</span>}
      </button>

      <div className="sb-links" id="main-navigation-links" hidden={compact && !mobileOpen}>
        {onOpenDemo && (
          <button type="button" className="btn" aria-label="Run the 3 AM demo" aria-expanded={demoOpen} onClick={() => { closeMobile(); onOpenDemo(); }} style={{ height: 44, borderRadius: 'var(--radius-md)', justifyContent: !compact && collapsed ? 'center' : 'flex-start' }}>
            <Play size={15} color="var(--color-accent)" fill="var(--color-accent)" />
            <span className="sb-hide" style={{ flex: 1, textAlign: 'left' }}>Run the 3 AM demo</span>
          </button>
        )}

        {sections.map((sec) => (
          <div key={sec.title} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <div className="sb-section sb-hide">{sec.title}</div>
            {sec.items.map((it) => (
              <NavLink key={it.to} to={it.to} aria-label={!compact && collapsed ? it.label : undefined} title={!compact && collapsed ? it.label : undefined} onClick={closeMobile} className={({ isActive }) => `sb-item ${isActive ? 'active' : ''}`} style={{ justifyContent: !compact && collapsed ? 'center' : undefined }}>
                {it.icon}
                <span className="sb-hide" style={{ flex: 1 }}>{it.label}</span>
                {it.badge !== undefined && <span className="count-badge sb-hide">{it.badge}</span>}
              </NavLink>
            ))}
          </div>
        ))}
      </div>
    </nav>
  );
};
