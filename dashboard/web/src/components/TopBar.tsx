import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Bell, Search, ChevronDown } from 'lucide-react';
import { api } from '../api/client';
import type { HealthResponse } from '../api/types';
import { livePoll } from '../utils/live';
import { ThemeToggle } from './ThemeToggle';

const PAGES = [
  { label: 'Fleet Overview', to: '/fleet' },
  { label: 'Approvals Inbox', to: '/approvals' },
  { label: 'Incidents Replay', to: '/incidents' },
  { label: 'Cost & ROI', to: '/cost' },
  { label: 'Fleet Graph', to: '/graph' },
  { label: 'Settings', to: '/settings' },
];

export function searchItems(q: string, agentIds: string[]): { label: string; to: string; kind: 'agent' | 'page' }[] {
  const s = q.trim().toLowerCase();
  if (!s) return [];
  return [
    ...agentIds.filter((id) => id.toLowerCase().includes(s)).map((id) => ({ label: id, to: `/agents/${id}`, kind: 'agent' as const })),
    ...PAGES.filter((p) => p.label.toLowerCase().includes(s)).map((p) => ({ ...p, kind: 'page' as const })),
  ].slice(0, 8);
}

export const TopBar: React.FC<{ health?: HealthResponse }> = ({ health }) => {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  const { data: fleet } = useQuery({ queryKey: ['fleet'], queryFn: api.getFleet, refetchInterval: livePoll, enabled: !!health });
  const { data: pendingCalls } = useQuery({ queryKey: ['tool-calls', 'pending'], queryFn: () => api.getToolCalls('pending'), refetchInterval: livePoll, enabled: !!health });
  const { data: pendingHeals } = useQuery({ queryKey: ['heal-proposals', 'pending'], queryFn: () => api.getHealProposals('pending'), refetchInterval: livePoll, enabled: !!health });
  const pending = (pendingCalls?.items?.length || 0) + (pendingHeals?.items?.length || 0);

  const results = useMemo(() => searchItems(q, (fleet?.agents ?? []).map((a) => a.agent_id)), [q, fleet]);
  const isMac = typeof navigator !== 'undefined' && /Mac/i.test(navigator.platform);

  // Ctrl/⌘ K focuses the search
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
        setOpen(true);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  // close the operator menu on outside click / Esc
  useEffect(() => {
    if (!menuOpen) return;
    const onDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenuOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setMenuOpen(false);
    window.addEventListener('mousedown', onDown);
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('mousedown', onDown);
      window.removeEventListener('keydown', onKey);
    };
  }, [menuOpen]);

  const go = (to: string) => {
    navigate(to);
    setQ('');
    setOpen(false);
    inputRef.current?.blur();
  };

  const today = new Date().toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
  const healthTone = !health ? 'var(--color-text-muted)'
    : health.ok === false ? 'var(--color-state-killed)' : 'var(--color-state-healthy)';

  return (
    <header className="command-bar-shell" style={{ position: 'sticky', top: 0, zIndex: 15, display: 'flex', alignItems: 'center', gap: 'var(--space-3)', padding: 'var(--space-4) var(--space-6) var(--space-2)', background: 'var(--color-header-glass)' }}>
      <div className="command-bar-search">
        <Search size={16} color="var(--color-text-muted)" style={{ position: 'absolute', left: 14, top: 12 }} />
        <input
          ref={inputRef}
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOpen(true);
            setActive(0);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 120)}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') setActive((a) => Math.min(results.length - 1, a + 1));
            else if (e.key === 'ArrowUp') setActive((a) => Math.max(0, a - 1));
            else if (e.key === 'Enter' && results[active]) go(results[active].to);
            else if (e.key === 'Escape') inputRef.current?.blur();
          }}
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={open && results.length > 0}
          aria-controls={open && results.length > 0 ? 'command-search-results' : undefined}
          aria-activedescendant={open && results[active] ? `command-result-${active}` : undefined}
          aria-keyshortcuts="Control+K Meta+K"
          placeholder="Search agents and pages"
          aria-label="Search agents and pages"
          style={{ width: '100%', minHeight: 'var(--control-size)', padding: '0 64px 0 40px', borderRadius: 'var(--radius-sm)', border: 'none', background: 'var(--color-surface)', boxShadow: 'var(--ring)', fontSize: 13.5, color: 'var(--color-text-primary)' }}
        />
        <span className="kbd" style={{ position: 'absolute', right: 10, top: 10 }}>{isMac ? '⌘K' : 'Ctrl K'}</span>
        {open && results.length > 0 && (
          <div id="command-search-results" role="listbox" aria-label="Search results" className="card pop-in" style={{ position: 'absolute', top: 48, left: 0, right: 0, padding: 6, zIndex: 30, boxShadow: 'var(--shadow-pop)' }}>
            {results.map((r, i) => (
              <button
                key={r.to}
                type="button"
                id={`command-result-${i}`}
                role="option"
                aria-selected={i === active}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => go(r.to)}
                style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '9px 10px', borderRadius: 'var(--radius-md)', background: i === active ? 'var(--color-fill)' : 'transparent', fontSize: 13.5, fontWeight: 600, textAlign: 'left' }}
              >
                {r.label}
                <span className="muted" style={{ fontSize: 12 }}>{r.kind === 'agent' ? 'Agent' : 'Page'}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="command-bar-spacer" />

      <span className="command-bar-meta" style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: 13.5, fontWeight: 600, color: 'var(--color-text-secondary)' }}>
        <span className="pulse-dot" style={{ width: 7, height: 7, borderRadius: '50%', background: healthTone, color: healthTone }} />
        <span data-testid="command-bar-date">{today}</span>
      </span>
      {health && (
        <span className="chip command-bar-meta" style={{ background: 'var(--color-surface)', boxShadow: 'var(--ring)', color: 'var(--color-text-secondary)' }} title="Brain mode and judge">
          {health.mode} · judge {health.judge}
        </span>
      )}

      <ThemeToggle />
      <Link to="/approvals" aria-label={`Approvals: ${pending} waiting`} className="corner-btn" style={{ width: 42, height: 42, borderRadius: 'var(--radius-md)', background: 'var(--color-surface)', boxShadow: 'var(--ring)', position: 'relative' }}>
        <Bell size={17} />
        {pending > 0 && (
          <span style={{ position: 'absolute', top: -4, right: -4, minWidth: 18, height: 18, padding: '0 5px', borderRadius: 'var(--radius-md)', background: 'var(--color-accent)', color: 'var(--color-action-ink)', fontSize: 10.5, fontWeight: 700, display: 'inline-flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 0 0 2px var(--color-canvas)' }}>
            {pending}
          </span>
        )}
      </Link>

      <div ref={menuRef} style={{ position: 'relative' }}>
        <button
          type="button"
          aria-haspopup="menu"
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((o) => !o)}
          style={{ display: 'flex', alignItems: 'center', gap: 10, height: 42, padding: '0 12px 0 6px', borderRadius: 'var(--radius-md)', background: 'var(--color-surface)', boxShadow: 'var(--ring)', textAlign: 'left' }}
        >
          <span className="avatar" aria-hidden="true">OP</span>
          <span style={{ lineHeight: 1.15 }}>
            <span style={{ display: 'block', fontSize: 13, fontWeight: 700 }}>Operator</span>
            <span style={{ display: 'block', fontSize: 11.5, color: 'var(--color-text-muted)' }}>dashboard · C2</span>
          </span>
          <ChevronDown size={15} color="var(--color-text-muted)" style={{ transform: menuOpen ? 'rotate(180deg)' : 'none', transition: 'transform 160ms ease' }} />
        </button>
        {menuOpen && (
          <div role="menu" aria-label="Operator menu" className="card menu pop-in" style={{ boxShadow: 'var(--shadow-pop)' }}>
            <div style={{ padding: '8px 10px 6px', fontSize: 12, color: 'var(--color-text-muted)' }}>
              API {health ? `${health.mode} mode · judge ${health.judge}` : 'not reachable'}
            </div>
            <div className="menu-sep" />
            <button type="button" role="menuitem" className="menu-item" onClick={() => { setMenuOpen(false); navigate('/fleet'); }}>Fleet overview</button>
            <button type="button" role="menuitem" className="menu-item" onClick={() => { setMenuOpen(false); navigate('/approvals'); }}>
              Approvals inbox {pending > 0 && <span className="count-badge">{pending}</span>}
            </button>
            <button type="button" role="menuitem" className="menu-item" onClick={() => { setMenuOpen(false); navigate('/cost'); }}>Cost report</button>
            <button type="button" role="menuitem" className="menu-item" onClick={() => { setMenuOpen(false); inputRef.current?.focus(); }}>
              Search <span className="kbd">{isMac ? '⌘K' : 'Ctrl K'}</span>
            </button>
          </div>
        )}
      </div>
    </header>
  );
};
