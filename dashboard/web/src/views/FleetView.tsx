import { fleetSpend, fmtUsd } from '../utils/costView';
import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { DollarSign, Activity, ShieldAlert, Coins, Cpu, ArrowRight, AlertTriangle, Wallet, Clock } from 'lucide-react';
import { api, ApiError } from '../api/client';
import type { AgentState, AgentView } from '../api/types';
import { Panel } from '../components/Panel';
import { MetricHint, metric } from '../components/MetricHint';
import { StateBadge } from '../components/StateBadge';
import { MiniSpark, fmtCompact } from '../components/charts';
import { CardHeader, KpiCard, PageHeader, Segmented, ago } from '../components/ui';
import { Lollipop, StageBars, TickGauge, downsample } from '../components/vizExtra';
import { aggregateField } from '../utils/burn';
import { livePoll } from '../utils/live';
import { groupByNode, hasNodes } from '../utils/nodes';
import { useCountUp } from '../utils/useCountUp';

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
const fmtRoi = (x: number) => (x >= 1000 ? `${(x / 1000).toFixed(1)}k` : x.toFixed(1));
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
        <PageHeader title="Fleet Telemetry Control" actions={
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
  const savedShown = useCountUp(totalSaved);

  const metrics = metricsData?.metrics ?? [];
  const focusMetrics = useMemo(() => (focus === 'all' ? metrics : metrics.filter((m) => m.agent_id === focus)), [metrics, focus]);
  const burn = useMemo(() => aggregateField(focusMetrics, 'tokens_per_min'), [focusMetrics]);
  const spendSeries = useMemo(() => aggregateField(metrics, 'spend_usd').values, [metrics]);
  const usdSeries = useMemo(() => aggregateField(metrics, 'usd_per_min').values, [metrics]);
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
  const pending = [...(calls?.items ?? []).map((c) => ({ kind: 'tool' as const, id: c.id, agent: c.agent_id, title: c.tool_name, sub: c.value_usd > 0 ? `${fmtUsd(c.value_usd)} at stake` : c.reason, at: c.created_at })), ...(heals?.items ?? []).map((h) => ({ kind: 'heal' as const, id: h.id, agent: h.agent_id, title: 'Memory fix proposed', sub: `${Math.round(h.confidence * 100)}% confidence`, at: h.created_at }))];
  const budgetLeft = agents.reduce((s, a) => s + Math.max(0, a.budget_usd - a.spend_usd), 0);
  const overBudget = agents.filter((a) => a.budget_usd > 0 && a.spend_usd / a.budget_usd >= 0.8);
  const watch = sortedAgents.filter((a) => a.state !== 'healthy' || (a.budget_usd > 0 && a.spend_usd / a.budget_usd >= 0.8)).slice(0, 4);
  const spenders = [...agents].sort((a, b) => b.spend_usd - a.spend_usd).slice(0, 5);
  const maxSpend = Math.max(1e-9, ...spenders.map((a) => a.spend_usd));
  const tasksTotal = roi?.tasks_total ?? 0;
  const tasksOk = roi?.tasks_succeeded ?? 0;
  const costPerSuccess = fmtUsd(roi?.cost_per_successful_task_usd ?? 0);
  const running = agents.filter((a) => a.state !== 'killed' && a.state !== 'paused').length;

  const halted = agents.length - running;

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
          <span className="btn btn-sm" aria-hidden="true">
            Inspect <ArrowRight size={13} />
          </span>
        </td>
      </tr>
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)', width: '100%' }}>
      <PageHeader
        title="Fleet Telemetry Control"
        summary={<>
          <MetricHint inline detail={metric.fleetSize}><span className="mono">{running} of {agents.length}</span></MetricHint> agents running
          {' · '}<MetricHint inline detail={metric.savings}><span className="mono">{fmtUsd(totalSaved)}</span></MetricHint> saved by <MetricHint inline detail={metric.interventions}><span className="mono">{interventions}</span></MetricHint> {interventions === 1 ? 'intervention' : 'interventions'}
          {' · '}<MetricHint inline detail={metric.held}><span className="mono">{pending.length}</span></MetricHint> waiting for a human.
        </>}
        actions={
          <>
            <button type="button" className="btn" onClick={refreshAll} aria-label="Refresh telemetry data">
              Refresh
            </button>
            <Link to="/approvals" className="btn-primary">
              <ShieldAlert size={15} /> Approvals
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
                verdict?.reason || (agent.exact_repeats > 1 ? `Repeated operation ${agent.exact_repeats}×` : 'Reason unavailable');
              const stateTime = stopped ? verdict?.created_at : agent.updated_at;
              const timestamp = stateTime ? new Date(stateTime) : null;
              return (
                <li key={agent.agent_id} className="fleet-breaker-row">
                  <strong className="mono">{agent.agent_id.toUpperCase()}</strong>
                  <StateBadge state={agent.state} />
                  <span className="fleet-breaker-reason" title={reason}>{reason}</span>
                  {timestamp && Number.isFinite(timestamp.getTime()) ? (
                    <time dateTime={timestamp.toISOString()} title={timestamp.toLocaleString()}>
                      {stopped ? 'Since' : 'Seen'} {timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </time>
                  ) : <span className="muted">Time unavailable</span>}
                  <Link className="btn btn-sm" aria-label={`Review ${agent.agent_id}`} to={`/agents/${agent.agent_id}`}>Review</Link>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      <div className="fleet-kpis">
        <KpiCard
          testId="kpi-saved"
          to="/cost"
          label="Saved" detail={metric.savings}
          icon={<DollarSign size={15} />}
          value={fmtUsd(savedShown)}
          foot={<span title={metric.roi}>{fmtRoi(totalSpend > 0 ? totalSaved / totalSpend : 0)}× return on {fmtUsd(totalSpend)} spent</span>}
        />
        <KpiCard to="/cost" label="Spend" detail={metric.spend} icon={<Coins size={15} />} value={fmtUsd(totalSpend)} spark={spendSeries} />
        <KpiCard label="Burn rate" detail={metric.burn} icon={<Activity size={15} />} value={<>{fmtUsd(totalBurnRate, 'rate')}<wbr /><span className="kpi-unit">/min</span></>} spark={usdSeries} />
        <KpiCard
          to="/incidents"
          label="Interventions" detail={metric.interventions}
          icon={<ShieldAlert size={15} />}
          value={interventions}
          foot={<span className="muted" title={metric.held}>{roi?.tool_calls_held || 0} held at the gate</span>}
        />
      </div>

      <div className="bento" style={{ alignItems: 'start' }}>
        {/* ── left column ── */}
        <div className="col-span-8" style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)', minWidth: 0 }}>
          <section className="card card-pad" aria-label="Token burn against the limit">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
              <div>
                <h2 className="card-title">Token burn against the limit</h2>
                <p className="card-sub">Tokens per minute across the fleet — red means a sample went over the learned limit</p>
              </div>
              <Segmented label="Time window" options={WINDOWS} value={minutes} onChange={setMinutes} />
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 16, flexWrap: 'wrap', margin: '18px 0 8px' }}>
              <div style={{ display: 'flex', gap: 28, alignItems: 'flex-end', flexWrap: 'wrap' }}>
                <div>
                  <div className="stat-label"><MetricHint detail={metric.tokenRate}>Now</MetricHint></div>
                  <div style={{ fontSize: 34, fontWeight: 600, letterSpacing: '-0.02em', lineHeight: 1.05 }}>{fmtCompact(burn.values[burn.values.length - 1] ?? 0)}<span className="muted" style={{ fontSize: 15 }}>/min</span></div>
                </div>
                <div>
                  <div className="stat-label"><MetricHint detail={metric.overLimit}>Over the limit</MetricHint></div>
                  <div className="stat-value">{limit ? `${above} of ${points.length}` : '—'} <span className="muted" style={{ fontSize: 12.5 }}>samples</span></div>
                </div>
                <div>
                  <div className="stat-label"><span style={{ color: 'var(--color-state-killed)' }}>- -</span> <MetricHint detail={metric.tokenLimit}>Limit</MetricHint></div>
                  <div className="stat-value">{limit ? `${fmtCompact(limit)}/min` : 'learning'}</div>
                </div>
                <div>
                  <div className="stat-label"><MetricHint detail={metric.tokenPeak}>Peak</MetricHint></div>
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

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 'var(--space-4)' }}>
            <section className="card card-pad" aria-label="Agent states">
              <CardHeader title={<MetricHint detail={metric.distribution}>Agent states</MetricHint>} sub="Where every agent is in the circuit breaker" to="/incidents" toLabel="Open incidents" />
              <StageBars
                stages={[
                  { label: 'Healthy', value: stateCounts.healthy || 0, color: 'var(--color-state-healthy)' },
                  { label: 'Probation', value: stateCounts.probation || 0, color: 'var(--color-state-probation)' },
                  { label: 'Suspicious', value: stateCounts.suspicious || 0, color: 'var(--color-state-suspicious)' },
                  { label: 'Paused', value: stateCounts.paused || 0, color: 'var(--color-state-paused)' },
                  { label: 'Killed', value: stateCounts.killed || 0, color: 'var(--color-state-killed)' },
                ]}
              />
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 20, paddingTop: 14, borderTop: '1px solid var(--color-border)' }}>
                <span className="muted" style={{ fontSize: 12.5, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <Clock size={13} /> {agents.length} Total · polled every second
                </span>
                <Link to="/incidents" className="btn btn-sm">Open incidents</Link>
              </div>
            </section>

            <section className="card card-pad" aria-label="Top spenders">
              <CardHeader title={<MetricHint detail={metric.spend}>Top spenders</MetricHint>} sub="Agents ranked by spend so far" to="/cost" toLabel="Open cost and ROI" />
              <ol style={{ listStyle: 'none', display: 'flex', flexDirection: 'column' }}>
                {spenders.map((a, i) => (
                  <li key={a.agent_id} style={{ display: 'grid', gridTemplateColumns: '16px 32px 1fr auto', alignItems: 'center', gap: 12, padding: '10px 0', borderTop: i ? '1px solid var(--color-border)' : undefined }}>
                    <span className="muted" style={{ fontSize: 12 }}>{i + 1}</span>
                    <span className="icon-tile"><Cpu size={15} /></span>
                    <span style={{ minWidth: 0 }}>
                      <span style={{ fontWeight: 600 }}>{a.agent_id.toUpperCase()}</span>
                      <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span className="muted" style={{ fontSize: 12 }}><MetricHint detail={metric.tokenRate}>{tok(a.tokens_per_min)} tokens/min</MetricHint></span>
                        <span style={{ width: 56, height: 3, borderRadius: 'var(--radius-indicator)', background: 'var(--color-fill)' }}>
                          <span className="meter-fill" style={{ display: 'block', height: '100%', borderRadius: 'var(--radius-indicator)', width: `${(a.spend_usd / maxSpend) * 100}%`, background: 'var(--chart-line)' }} />
                        </span>
                      </span>
                    </span>
                    <span className="mono" style={{ fontWeight: 700 }}>{fmtUsd(a.spend_usd)}</span>
                  </li>
                ))}
              </ol>
            </section>
          </div>

          <div id="agents-table">
            <Panel
              title="Fleet Node Telemetry"
              subtitle="Every monitored agent — halted first, then by burn rate"
              loading={fleetQ.isLoading || roiQ.isLoading}
              error={fleetQ.error || roiQ.error}
              empty={agents.length === 0}
              emptyTitle="No Agents Running"
              emptyMessage="No agents yet: start one with python -m brain --fake"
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
                      <th className="num"><MetricHint detail={metric.tokenRate}>Tokens/min</MetricHint></th>
                      <th><MetricHint detail={metric.budget}>Spend / budget</MetricHint></th>
                      <th className="num"><MetricHint detail={metric.loop}>Loop</MetricHint></th>
                      <th><MetricHint detail={metric.state}>State</MetricHint></th>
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
            <CardHeader title={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}><Wallet size={16} /> {halted} {halted === 1 ? 'agent halted' : 'agents halted'}</span>} sub="Fleet budget" to="/cost" toLabel="Open cost and ROI" />
            <div className="stat-label"><MetricHint detail={metric.budgetLeft}>Left to spend across the fleet</MetricHint></div>
            <div className="mono" style={{ fontSize: 32, fontWeight: 600, letterSpacing: '-0.02em', margin: '2px 0 10px' }}>{fmtUsd(budgetLeft)}</div>
            {spendSeries.length > 1 && <MiniSpark data={spendSeries} color="var(--chart-line)" id="budget-spend" height={56} />}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, margin: '14px 0 16px' }}>
              <div>
                <div className="stat-label"><MetricHint detail={metric.spend}>Spent</MetricHint></div>
                <div className="mono" style={{ fontWeight: 700 }}>{fmtUsd(totalSpend)}</div>
              </div>
              <div>
                <div className="stat-label"><MetricHint detail={metric.wasted}>Wasted in loops</MetricHint></div>
                <div className="mono" style={{ fontWeight: 700 }}>{fmtUsd(roi?.wasted_usd ?? 0)}</div>
              </div>
            </div>
            <Link to="/cost" className="btn-primary btn-block">
              <DollarSign size={15} /> Open cost report
            </Link>
            {overBudget.length > 0 ? (
              <button type="button" className="btn-warn btn-block" style={{ marginTop: 8 }} onClick={() => {
                  setFilterState('over');
                  document.getElementById('agents-table')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }}>
                <AlertTriangle size={14} /> {overBudget.length} agent{overBudget.length === 1 ? '' : 's'} over 80% of budget
              </button>
            ) : agents.length > 0 && halted === 0 && (
              <p className="muted fleet-budget-status">Every agent is under 80% of its budget</p>
            )}
          </section>

          <section className="card card-pad" aria-label="Task success">
            <CardHeader title={<MetricHint detail={metric.taskSuccess}>Task success</MetricHint>} sub="Tasks resolved in the ROI window" />
            <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-4)' }}>
              <TickGauge value={tasksTotal > 0 ? tasksOk / tasksTotal : 0} center={`${tasksTotal > 0 ? Math.round((tasksOk / tasksTotal) * 100) : 0}%`} caption={`${tasksOk} of ${tasksTotal}`} label="Task success rate" />
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <div>
                  <div className="stat-label"><MetricHint detail={metric.resolved}>Resolved</MetricHint></div>
                  <div style={{ fontWeight: 700, color: 'var(--color-state-healthy)' }}>{tasksOk}</div>
                </div>
                <div>
                  <div className="stat-label"><MetricHint detail={metric.unresolved}>Not resolved</MetricHint></div>
                  <div style={{ fontWeight: 700 }}>{Math.max(0, tasksTotal - tasksOk)}</div>
                </div>
                {costPerSuccess !== '$0.00' && (
                  <div>
                    <div className="stat-label"><MetricHint detail={metric.costPerSuccess}>Cost per success</MetricHint></div>
                    <div className="mono" style={{ fontWeight: 700 }}>{costPerSuccess}</div>
                  </div>
                )}
              </div>
            </div>
          </section>

          <section className="card card-pad" aria-label="Needs a human">
            <CardHeader title={<MetricHint detail={metric.held}>Needs a human</MetricHint>} sub="Tool calls and memory fixes held for a decision" right={<Link to="/approvals" style={{ color: 'var(--color-accent-text)', fontWeight: 600, fontSize: 13 }}>Approvals</Link>} />
            {pending.length === 0 ? (
              <p className="muted" style={{ fontSize: 13 }}>Nothing waiting for a human right now.</p>
            ) : (
              <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 12 }}>
                {pending.slice(0, 4).map((p) => {
                  const d = new Date(p.at);
                  return (
                    <li key={`${p.kind}-${p.id}`} style={{ display: 'grid', gridTemplateColumns: '44px 1fr auto', alignItems: 'center', gap: 12 }}>
                      <span style={{ width: 44, height: 48, borderRadius: 'var(--radius-md)', boxShadow: 'var(--ring)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', borderLeft: '3px solid var(--color-accent)' }}>
                        <strong style={{ fontSize: 14 }}>{Number.isFinite(d.getTime()) ? d.getHours().toString().padStart(2, '0') : '--'}</strong>
                        <span className="muted" style={{ fontSize: 10.5 }}>{Number.isFinite(d.getTime()) ? `:${d.getMinutes().toString().padStart(2, '0')}` : ''}</span>
                      </span>
                      <span style={{ minWidth: 0 }}>
                        <span style={{ fontWeight: 600, display: 'block' }}>{p.title}</span>
                        <span className="sub" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}><MetricHint detail={p.kind === 'heal' ? metric.confidence : metric.spendAtStake}>{p.sub}</MetricHint></span>
                      </span>
                      <span className="avatar" title={p.agent}>{p.agent.slice(0, 2).toUpperCase()}</span>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <section className="card card-pad" aria-label="Watch list">
            <CardHeader title="Watch list" sub="Halted, suspicious, or near the budget" />
            {watch.length === 0 ? (
              <p className="muted" style={{ fontSize: 13 }}>Every agent is healthy and under budget.</p>
            ) : (
              <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column' }}>
                {watch.map((a, i) => (
                  <li key={a.agent_id} style={{ display: 'grid', gridTemplateColumns: '32px 1fr auto', alignItems: 'center', gap: 12, padding: '10px 0', borderTop: i ? '1px solid var(--color-border)' : undefined }}>
                    <span className="icon-tile" style={{ color: a.state === 'killed' ? 'var(--color-state-killed)' : 'var(--color-accent-text)' }}><Cpu size={15} /></span>
                    <span style={{ minWidth: 0 }}>
                      <span style={{ fontWeight: 600 }}>{a.agent_id.toUpperCase()}</span>
                      <span className="sub" title={a.state === 'healthy' ? metric.budget : metric.loop}>
                        {a.state !== 'healthy' ? `${a.state} · loop ${a.loop_score.toFixed(2)}` : `${Math.round((a.spend_usd / a.budget_usd) * 100)}% of budget`}
                      </span>
                    </span>
                    <Link to={`/agents/${a.agent_id}`} className="btn btn-sm">Inspect</Link>
                  </li>
                ))}
              </ul>
            )}
            <p className="muted" style={{ fontSize: 12, marginTop: 12 }}>Updated {new Date().toLocaleTimeString()}</p>
          </section>
        </div>
      </div>
    </div>
  );
};
