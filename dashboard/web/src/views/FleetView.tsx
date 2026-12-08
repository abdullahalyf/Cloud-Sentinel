import { fleetSpend, fmtRoi, fmtUsd } from '../utils/costView';
import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useOutletContext } from 'react-router-dom';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { ArrowRight, AlertTriangle } from 'lucide-react';
import { api, ApiError } from '../api/client';
import type { AgentState, AgentView } from '../api/types';
import { Panel } from '../components/Panel';
import { MetricHint, metric } from '../components/MetricHint';
import { StateBadge } from '../components/StateBadge';
import { fmtCompact } from '../components/charts';
import { CardHeader, KpiCard, PageHeader, Segmented, ago } from '../components/ui';
import { Lollipop, downsample } from '../components/vizExtra';
import { aggregateField } from '../utils/burn';
import { livePoll } from '../utils/live';
import { groupByNode, hasNodes } from '../utils/nodes';

export function sortFleetAgents(agents: AgentView[]): AgentView[] {
  return [...agents].sort((a, b) => {
    const aHalted = a.state === 'killed' || a.state === 'paused' ? 0 : 1;
    const bHalted = b.state === 'killed' || b.state === 'paused' ? 0 : 1;
    if (aHalted !== bHalted) {
      return aHalted - bHalted;
    }
    return b.usd_per_min - a.usd_per_min;
  });
}

/** Fleet-wide token limit: the sum of each selected agent's learned soft limit (null if any is still warming up). */
export function fleetLimit(agents: AgentView[]): number | null {
  if (agents.length === 0) return null;
  let sum = 0;
  for (const a of agents) {
    const l = a.baseline?.tokens_per_min?.limit;
    if (!l) return null;
    sum += l;
  }
  return sum;
}

const tok = (v: number) => (v >= 1000 ? fmtCompact(v) : String(Math.round(v)));
const WINDOWS = [
  { value: 2, label: '2 min' },
  { value: 5, label: '5 min' },
  { value: 15, label: '15 min' },
];

const STATE_COLORS: Record<string, string> = {
  healthy: 'var(--color-state-healthy)',
  probation: 'var(--color-state-probation)',
  suspicious: 'var(--chart-warning)',
  paused: 'var(--color-state-paused)',
  killed: 'var(--chart-alert)',
};

function useFleetQueries(minutes: number) {
  const fleetQ = useQuery({ queryKey: ['fleet'], queryFn: api.getFleet, refetchInterval: livePoll });
  const roiQ = useQuery({ queryKey: ['roi'], queryFn: api.getRoi, refetchInterval: livePoll });
  const metricsQ = useQuery({ queryKey: ['metrics', minutes], queryFn: () => api.getMetrics(minutes), placeholderData: keepPreviousData, refetchInterval: livePoll });
  const callsQ = useQuery({ queryKey: ['tool-calls', 'pending'], queryFn: () => api.getToolCalls('pending'), refetchInterval: livePoll });
  const healsQ = useQuery({ queryKey: ['heal-proposals', 'pending'], queryFn: () => api.getHealProposals('pending'), refetchInterval: livePoll });
  return { fleetQ, roiQ, metricsQ, callsQ, healsQ };
}

export function FleetView() {
  const [minutes, setMinutes] = useState(5);
  const [authRequired, setAuthRequired] = useState(false);
  const queries = useFleetQueries(minutes);
  const requests = Object.values(queries);
  const unauthorized = requests.some(({ error }) => error instanceof ApiError && error.status === 401);
  const recovered = requests.every(({ isSuccess, isPlaceholderData }) => isSuccess && !isPlaceholderData);

  useEffect(() => {
    if (unauthorized) setAuthRequired(true);
    else if (recovered) setAuthRequired(false);
  }, [unauthorized, recovered]);

  const refreshAll = () => requests.forEach((request) => { void request.refetch(); });
  const blocked = unauthorized || (authRequired && !recovered);

  if (blocked || requests.some(({ isPending }) => isPending)) {
    return (
      <>
        <PageHeader title="Fleet Overview" actions={
          <button type="button" className="btn" onClick={refreshAll} aria-label="Refresh telemetry data">Refresh</button>
        } />
        {blocked ? (
          <div className="connection-status connection-lost" role="alert">
            <strong>API authentication required</strong>
            <span>Check the API token configured on the dashboard server, then refresh.</span>
          </div>
        ) : (
          <p className="connection-status connection-wait" role="status">Loading fleet telemetry…</p>
        )}
      </>
    );
  }

  return <FleetTelemetry {...queries} minutes={minutes} setMinutes={setMinutes} refreshAll={refreshAll} />;
}

function FleetTelemetry({ fleetQ, roiQ, metricsQ, callsQ, healsQ, minutes, setMinutes, refreshAll }:
  ReturnType<typeof useFleetQueries> & { minutes: number; setMinutes: (minutes: number) => void; refreshAll: () => void }) {
  const navigate = useNavigate();
  const openDemo = useOutletContext<{ openDemo?: () => void } | null>()?.openDemo;
  const [filterState, setFilterState] = useState<AgentState | 'all' | 'over'>('all');
  const [byNode, setByNode] = useState(false);
  const [focus, setFocus] = useState<string>('all');
  const { data: metricsData } = metricsQ;
  const { data: calls } = callsQ;
  const { data: heals } = healsQ;

  const agents = fleetQ.data?.agents || [];
  const roi = roiQ.data;
  const totalBurnRate = agents.reduce((sum, a) => sum + (a.usd_per_min || 0), 0);
  const totalSpend = fleetSpend(agents);
  const totalSaved = roi?.saved_usd ?? 0;
  const interventions = roi?.interventions ?? 0;
  const showDemoStart = Boolean(openDemo && roi && totalSaved === 0 && interventions === 0);

  const metrics = metricsData?.metrics ?? [];
  const focusMetrics = useMemo(() => (focus === 'all' ? metrics : metrics.filter((m) => m.agent_id === focus)), [metrics, focus]);
  const burn = useMemo(() => aggregateField(focusMetrics, 'tokens_per_min'), [focusMetrics]);
  const points = useMemo(() => {
    const p = downsample(burn.values, burn.labels, 14);
    if (p.length) p[p.length - 1] = { value: burn.values[burn.values.length - 1], label: 'Now' };
    return p;
  }, [burn]);
  const limit = fleetLimit(focus === 'all' ? agents : agents.filter((a) => a.agent_id === focus));
  const peak = burn.values.reduce(
    (highest, value, i) => value > highest.value
      ? { value, label: i === burn.values.length - 1 ? 'Now' : burn.labels[i].replace(/:\d\d(\s?[AP]M)?$/, '$1') }
      : highest,
    { value: 0, label: '' },
  );
  const above = limit ? points.filter((p) => p.value > limit).length : 0;

  const stateCounts = agents.reduce<Record<string, number>>((acc, a) => {
    acc[a.state] = (acc[a.state] || 0) + 1;
    return acc;
  }, {});
  const sortedAgents = sortFleetAgents(agents);
  const isOver = (a: AgentView) => a.budget_usd > 0 && a.spend_usd / a.budget_usd >= 0.8;
  const displayedAgents =
    filterState === 'all' ? sortedAgents : filterState === 'over' ? sortedAgents.filter(isOver) : sortedAgents.filter((a) => a.state === filterState);
  const pending = [
    ...(calls?.items ?? []).map((call) => ({
      key: `tool-${call.id}`, agent: call.agent_id, title: call.tool_name,
      detail: call.value_usd > 0 ? `${fmtUsd(call.value_usd)} at stake` : call.reason,
    })),
    ...(heals?.items ?? []).map((heal) => ({
      key: `heal-${heal.id}`, agent: heal.agent_id, title: 'Memory fix proposed',
      detail: `${Math.round(heal.confidence * 100)}% confidence`,
    })),
  ];
  const budgetLeft = agents.reduce((s, a) => s + Math.max(0, a.budget_usd - a.spend_usd), 0);
  const overBudget = agents.filter((a) => a.budget_usd > 0 && a.spend_usd / a.budget_usd >= 0.8);
  const tasksTotal = roi?.tasks_total ?? 0;
  const tasksOk = roi?.tasks_succeeded ?? 0;
  const costPerSuccess = fmtUsd(roi?.cost_per_successful_task_usd ?? 0);
  const halted = agents.filter((a) => a.state === 'killed' || a.state === 'paused').length;
  const running = agents.length - halted;


  const row = (agent: AgentView) => {
    const ratio = agent.budget_usd > 0 ? agent.spend_usd / agent.budget_usd : 0;
    const median = agent.baseline?.tokens_per_min?.median;
    const last = agent.last_verdict ? `[${agent.last_verdict.action}] ${agent.last_verdict.reason}` : 'Operating within baseline limits';
    const open = () => navigate(`/agents/${agent.agent_id}`);
    return (
      <tr
        key={agent.agent_id}
        data-testid={`agent-card-${agent.agent_id}`}
        tabIndex={0}
        aria-label={`Inspect agent ${agent.agent_id}, state ${agent.state}`}
        onClick={open}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            open();
          }
        }}
      >
        <td className="fleet-agent-name">
          <span>{agent.agent_id}</span>
          <span className="sub fleet-agent-subtitle" title={`${agent.runtime} · ${ago(agent.updated_at)} · ${last}`}>
            {agent.runtime} · {ago(agent.updated_at)} · {last}
          </span>
        </td>
        <td className="num">
          {tok(agent.tokens_per_min)}
          {median ? <span className="sub" title={metric.baseline}>{(agent.tokens_per_min / median).toFixed(1)}× normal</span> : null}
        </td>
        <td className="mono">
          {fmtUsd(agent.spend_usd)} <span className="muted">/ {fmtUsd(agent.budget_usd)}</span>
          <span style={{ display: 'block', height: 4, borderRadius: 'var(--radius-indicator)', background: 'var(--color-fill)', marginTop: 6 }}>
            <span className="meter-fill" style={{ display: 'block', height: '100%', borderRadius: 'var(--radius-indicator)', width: `${Math.min(100, ratio * 100)}%`, background: ratio >= 0.8 ? 'var(--chart-alert)' : 'var(--chart-line)' }} />
          </span>
        </td>
        <td className="num" style={{ color: agent.loop_score >= 0.4 ? 'var(--color-state-killed)' : undefined }}>
          {agent.loop_score.toFixed(2)}
        </td>
        <td>
          <StateBadge state={agent.state} />
        </td>
        <td className="num">
          {agent.state !== 'healthy' && (
            <span className="btn btn-sm" aria-hidden="true">Inspect <ArrowRight size={13} /></span>
          )}
        </td>
      </tr>
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)', width: '100%' }}>
      <PageHeader
        title="Fleet Overview"
        summary={<>{running} of {agents.length} agents running{halted > 0 && <> · <span>{halted} {halted === 1 ? 'agent' : 'agents'} halted</span></>}</>}
        actions={
          <>
            <button type="button" className="btn" onClick={refreshAll} aria-label="Refresh telemetry data">
              Refresh
            </button>
            {openDemo && !showDemoStart && <button type="button" className="btn" onClick={openDemo}>Run the 3 AM demo</button>}
            <Link to="/approvals" className="btn-primary">
              Approvals{pending.length ? ` (${pending.length})` : ''}
            </Link>
          </>
        }
      />

      {sortedAgents.length > 0 && (
        <section className="card fleet-breakers" aria-labelledby="fleet-breakers-title">
          <h2 id="fleet-breakers-title" className="card-title">Breaker status</h2>
          <ul className="fleet-breaker-list">
            {sortedAgents.map((agent) => {
              const stopped = agent.state === 'paused' || agent.state === 'killed';
              const verdict = agent.last_verdict;
              const reason = agent.state === 'healthy' ? 'Within baseline' :
                verdict?.reason?.trim() || (agent.exact_repeats > 1 ? `Repeated operation ${agent.exact_repeats}×` : null);
              const stateTime = stopped ? verdict?.created_at : agent.updated_at;
              const timestamp = stateTime ? new Date(stateTime) : null;
              return (
                <li key={agent.agent_id} className="fleet-breaker-row">
                  <strong className="mono">{agent.agent_id.toUpperCase()}</strong>
                  <StateBadge state={agent.state} />
                  {reason && <span className="fleet-breaker-reason" title={reason}>{reason}</span>}
                  {timestamp && Number.isFinite(timestamp.getTime()) ? (
                    <time dateTime={timestamp.toISOString()} title={timestamp.toLocaleString()}>
                      {stopped ? 'Since' : 'Seen'} {timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </time>
                  ) : null}
                  {agent.state !== 'healthy' && (
                    <Link className="btn btn-sm fleet-breaker-action" aria-label={`Review ${agent.agent_id}`} to={`/agents/${agent.agent_id}`}>Review</Link>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {showDemoStart && (
        <section className="card card-pad fleet-demo-start" aria-label="Try the demo">
          <p>See CloudSentinel stop a runaway agent.</p>
          <button type="button" className="btn-primary" onClick={openDemo}>Run the 3 AM demo</button>
        </section>
      )}
      <div className="fleet-kpis">
        {!showDemoStart && (
          <KpiCard
            testId="kpi-saved"
            to="/cost"
            label="Saved" detail={metric.savings}
            value={fmtUsd(totalSaved)}
            foot={totalSpend > 0 ? `${fmtRoi(totalSaved / totalSpend)} return` : undefined}
          />
        )}
        <KpiCard label="Burn rate" value={<>{fmtUsd(totalBurnRate, 'rate')}<wbr /><span className="kpi-unit">/min</span></>} />
        {!showDemoStart && <KpiCard to="/incidents" label={interventions === 1 ? 'Intervention' : 'Interventions'} value={interventions} />}
      </div>

      <div className="bento" style={{ alignItems: 'start' }}>
        {/* ── left column ── */}
        <div className="col-span-8" style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)', minWidth: 0 }}>
          <section className="card card-pad" aria-label="Token burn against the limit">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
              <div>
                <h2 className="card-title">Token burn</h2>
                <p className="card-sub">Red marks samples above the learned limit.</p>
              </div>
              <Segmented label="Time window" options={WINDOWS} value={minutes} onChange={setMinutes} />
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 16, flexWrap: 'wrap', margin: '16px 0 8px' }}>
              <div style={{ display: 'flex', gap: 24, alignItems: 'flex-end', flexWrap: 'wrap' }}>
                <div>
                  <div className="stat-label">Now</div>
                  <div style={{ fontSize: 34, fontWeight: 600, letterSpacing: '-0.02em', lineHeight: 1.05 }}>{fmtCompact(burn.values[burn.values.length - 1] ?? 0)}<span className="muted" style={{ fontSize: 15 }}>/min</span></div>
                </div>
                <div>
                  <div className="stat-label">Over the limit</div>
                  <div className="stat-value">{limit ? `${above} of ${points.length}` : '—'} <span className="muted" style={{ fontSize: 12.5 }}>samples</span></div>
                </div>
                <div>
                  <div className="stat-label"><span style={{ color: 'var(--color-state-killed)' }}>- -</span> <MetricHint detail={metric.tokenLimit}>Limit</MetricHint></div>
                  <div className="stat-value">{limit ? `${fmtCompact(limit)}/min` : 'learning'}</div>
                </div>
                <div>
                  <div className="stat-label">Peak</div>
                  <div className="stat-value">{fmtCompact(peak.value)} <span className="muted" style={{ fontSize: 12.5 }}>{peak.label}</span></div>
                </div>
              </div>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                {['all', ...agents.map((a) => a.agent_id)].map((id) => (
                  <button key={id} type="button" className="filter-chip" aria-pressed={focus === id} aria-label={`Show ${id === 'all' ? 'all agents' : id}`} onClick={() => setFocus(id)}>
                    {id === 'all' ? 'All' : <><span style={{ width: 8, height: 8, borderRadius: 'var(--radius-indicator)', background: STATE_COLORS[agents.find((a) => a.agent_id === id)?.state ?? 'healthy'] }} />{id.toUpperCase()}</>}
                  </button>
                ))}
              </div>
            </div>
            {points.length >= 2 && Math.max(...points.map((p) => p.value)) > 0 ? (
              <Lollipop testId="fleet-burn-chart" points={points} limit={limit} format={(v) => fmtCompact(v)} />
            ) : (
              <p className="muted" style={{ padding: '48px 0' }}>No token flow to chart yet: it appears once running agents report a few samples.</p>
            )}
          </section>

          <div id="agents-table">
            <Panel
              title="Agents"
              loading={fleetQ.isLoading || roiQ.isLoading}
              error={fleetQ.error || roiQ.error}
              empty={agents.length === 0}
              emptyTitle="No agents reporting"
              emptyMessage="Start an agent or run the local demo to see telemetry."
              onRetry={refreshAll}
              actions={
                <>
                  {hasNodes(agents) && (
                    <button type="button" className="filter-chip" aria-label="Group agents by node" aria-pressed={byNode} onClick={() => setByNode((v) => !v)}>
                      BY NODE
                    </button>
                  )}
                  {overBudget.length > 0 && (
                    <button type="button" className="filter-chip" aria-pressed={filterState === 'over'} onClick={() => setFilterState('over')} aria-label="Filter by over 80% of budget">
                      Over 80% ({overBudget.length})
                    </button>
                  )}
                  {(['all', 'healthy', 'suspicious', 'paused', 'killed'] as const).map((st) => {
                    const count = st === 'all' ? agents.length : stateCounts[st] || 0;
                    return (
                      <button key={st} type="button" className="filter-chip" aria-pressed={filterState === st} onClick={() => setFilterState(st)} aria-label={`Filter by ${st}`} style={{ textTransform: 'capitalize' }}>
                        {st} ({count})
                      </button>
                    );
                  })}
                </>
              }
            >
              <div data-testid="fleet-agent-grid" style={{ overflowX: 'auto', margin: '0 -8px' }}>
                <table className="ui-table fleet-telemetry-table" aria-label="Agents">
                  <thead>
                    <tr>
                      <th>Agent</th>
                      <th className="num">Tokens/min</th>
                      <th>Spend / budget</th>
                      <th className="num"><MetricHint detail={metric.loop}>Loop</MetricHint></th>
                      <th>State</th>
                      <th className="num" scope="col">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {byNode && hasNodes(agents)
                      ? groupByNode(displayedAgents).flatMap((g) => [
                          <tr key={`node-${g.node}`} aria-label={`Node ${g.node}`}>
                            <td colSpan={6} className="muted" style={{ background: 'var(--color-fill)', fontSize: 12 }}>
                              node: {g.node} · {g.agents.length} agent{g.agents.length === 1 ? '' : 's'}
                            </td>
                          </tr>,
                          ...g.agents.map(row),
                        ])
                      : displayedAgents.map(row)}
                  </tbody>
                </table>
              </div>
            </Panel>
          </div>
        </div>

        {/* ── right column ── */}
        <div className="col-span-4" style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)', minWidth: 0 }}>
          <section className="card card-pad" aria-label="Budget">
            <CardHeader title="Fleet budget" to="/cost" toLabel="Open cost and ROI" />
            <dl className="fleet-summary">
              <div><dt>Spent</dt><dd>{fmtUsd(totalSpend)}</dd></div>
              <div><dt>Remaining</dt><dd>{fmtUsd(budgetLeft)}</dd></div>
            </dl>
            {overBudget.length > 0 && (
              <button type="button" className="btn-warn btn-block" style={{ marginTop: 16 }} onClick={() => {
                setFilterState('over');
                document.getElementById('agents-table')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
              }}>
                <AlertTriangle size={14} /> {overBudget.length} agent{overBudget.length === 1 ? '' : 's'} over 80% of budget
              </button>
            )}
          </section>

          {tasksTotal > 0 && (
            <section className="card card-pad" aria-label="Task success">
              <CardHeader title="Task success" />
              <dl className="fleet-summary">
                <div><dt>Resolved</dt><dd>{tasksOk} of {tasksTotal}</dd></div>
                {costPerSuccess !== '$0.00' && <div><dt>Cost per success</dt><dd>{costPerSuccess}</dd></div>}
              </dl>
            </section>
          )}

          <section className="card card-pad" aria-label="Needs a human">
            <CardHeader title="Needs a human" right={<Link to="/approvals" style={{ color: 'var(--color-accent-text)', fontWeight: 600, fontSize: 13 }}>Approvals</Link>} />
            {pending.length === 0 ? (
              <p className="muted" style={{ fontSize: 13 }}>Nothing waiting for a human right now.</p>
            ) : (
              <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 12 }}>
                {pending.slice(0, 4).map((item) => (
                  <li className="fleet-pending-item" key={item.key}>
                    <div><strong>{item.title}</strong><span className="sub">{item.detail}</span></div>
                    <span className="mono muted">{item.agent}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>

        </div>
      </div>
    </div>
  );
};
