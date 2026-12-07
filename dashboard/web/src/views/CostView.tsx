import { livePoll } from '../utils/live';
import React, { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { DollarSign, Download, ChevronRight, Coins, Target, AlertTriangle } from 'lucide-react';
import { api } from '../api/client';
import { Panel } from '../components/Panel';
import { MetricHint, metric } from '../components/MetricHint';
import { CardHeader, KpiCard, PageHeader, Tabs } from '../components/ui';
import { Heatmap } from '../components/vizExtra';
import { burnHeatmap } from '../utils/burn';
import { fmtCompact } from '../components/charts';
import { AgentBudgetCards, SavingsPanel } from '../components/CostPanels';
import { fmtRoi, fmtUsd } from '../utils/costView';
import { useCountUp } from '../utils/useCountUp';
import { taskRowsByWasted } from '../utils/burndown';

/* ───────── helpers ───────── */
const INK = 'var(--color-text-primary)';
const MUTED = 'var(--color-text-muted)';
const ROSE = 'var(--color-state-killed)';
const CYAN = 'var(--color-state-probation)';
const MINT = 'var(--color-state-healthy)';
const AMBER = 'var(--color-state-suspicious)';

/* ───────── Syntax-highlighted formula ───────── */
const Formula: React.FC<{ text: string }> = ({ text }) => {
  const tokens = text.match(/[A-Za-z_]+|\d+(?:\.\d+)?|[=×−+()/]|\s+/g) ?? [];
  return (
    <code
      style={{
        fontFamily: 'var(--font-mono)',
        fontSize: 12,
        padding: '4px 9px',
        borderRadius: 'var(--radius-indicator)',
        background: 'var(--color-fill)',
        border: '1px solid var(--color-border)',
        whiteSpace: 'nowrap',
        justifySelf: 'start',
      }}
    >
      {tokens.map((t, i) => {
        const color = /^saved$/.test(t)
          ? MINT
          : /^[A-Za-z_]+$/.test(t)
          ? 'var(--color-state-probation)'
          : /^\d/.test(t)
          ? AMBER
          : /^[=×−+()/]$/.test(t)
          ? 'var(--color-state-paused)'
          : undefined;
        return (
          <span key={i} style={{ color }}>
            {t}
          </span>
        );
      })}
    </code>
  );
};

interface MethodRowProps {
  title: string;
  formula: string;
  detail: string;
  usd: number;
  share: number;
  color: string;
}

const MethodRow: React.FC<MethodRowProps> = ({ title, formula, detail, usd, share, color }) => {
  const [open, setOpen] = useState(false);
  return (
    <div style={{ borderTop: '1px solid var(--color-border)' }}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        style={{
          width: '100%',
          display: 'grid',
          gridTemplateColumns: '150px minmax(0, 290px) minmax(120px, 1fr) 96px 20px',
          alignItems: 'center',
          gap: 'var(--space-4)',
          padding: '14px 4px',
          textAlign: 'left',
          color: 'inherit',
        }}
      >
        <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: 13, color }}>{title}</span>
        <Formula text={formula} />
        <span style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span style={{ flex: 1, height: 4, background: 'var(--color-border)', borderRadius: 'var(--radius-indicator)' }}>
            <span
              style={{
                display: 'block',
                height: '100%',
                width: `${Math.max(share > 0 ? 1.5 : 0, share * 100)}%`,
                background: color,
                borderRadius: 'var(--radius-indicator)',
              }}
            />
          </span>
          <span
            className="tabular-nums"
            style={{ fontFamily: 'var(--font-mono)', fontSize: 12, width: 46, textAlign: 'right' }}
          >
            <span title={metric.share}>{(share * 100).toFixed(1)}%</span>
          </span>
        </span>
        <span
          className="tabular-nums"
          style={{ fontFamily: 'var(--font-mono)', fontSize: 12, textAlign: 'right', color: usd > 0 ? INK : MUTED }}
        >
          <span title={metric.savings}>{usd > 0 ? `+${fmtUsd(usd)}` : fmtUsd(0)}</span>
        </span>
        <ChevronRight
          size={15}
          color={MUTED}
          style={{ transform: open ? 'rotate(90deg)' : 'none', transition: 'transform 150ms' }}
        />
      </button>
      {open && (
        <p
          style={{
            padding: '0 4px 14px 166px',
            fontSize: 13,
            lineHeight: '20px',
            color: 'var(--color-text-secondary)',
            maxWidth: 760,
          }}
        >
          {detail}
        </p>
      )}
    </div>
  );
};

type CostTab = 'overview' | 'agents' | 'method';

/** CSV of the per-agent task economics (what the "Export CSV" button downloads). */
export function taskCsv(rows: { agent: string; tasks: number; succeeded: number; failed: number; success_rate: number; spend_usd: number; cost_per_success_usd: number; wasted_usd: number }[]): string {
  const head = 'agent,tasks,succeeded,failed,success_rate,spend_usd,cost_per_success_usd,wasted_usd';
  return [head, ...rows.map((r) => [r.agent, r.tasks, r.succeeded, r.failed, r.success_rate, r.spend_usd, r.cost_per_success_usd, r.wasted_usd].join(','))].join('\n');
}

export const CostView: React.FC = () => {
  const [tab, setTab] = useState<CostTab>('overview');
  const { data, isLoading, error, refetch } = useQuery({ queryKey: ['roi'], queryFn: api.getRoi, refetchInterval: livePoll });
  const { data: metricsData } = useQuery({ queryKey: ['metrics', 30], queryFn: () => api.getMetrics(30), refetchInterval: livePoll });
  const { data: actionsData } = useQuery({ queryKey: ['actions'], queryFn: () => api.getActions(50), refetchInterval: livePoll });
  const { data: fleetData } = useQuery({ queryKey: ['fleet'], queryFn: api.getFleet, refetchInterval: livePoll });

  const taskRows = useMemo(() => taskRowsByWasted(data?.tasks_by_agent), [data]);
  const heat = useMemo(() => burnHeatmap(metricsData?.metrics ?? [], 8), [metricsData]);
  const totalSaved = data?.saved_usd ?? 0;
  const totalSpend = data?.total_spend_usd ?? 0;
  const savedShown = useCountUp(totalSaved);
  const roiX = totalSpend > 0 ? totalSaved / totalSpend : 0;
  const tasksSucceeded = data?.tasks_succeeded ?? 0;
  const tasksTotal = data?.tasks_total ?? 0;
  const horizon = data?.horizon_minutes ?? 60;

  const byAction = (names: string[]) =>
    (data?.saved_by_action ?? []).filter((a) => names.includes(a.action)).reduce((acc, a) => acc + a.usd, 0);
  const share = (usd: number) => (totalSaved > 0 ? usd / totalSaved : 0);
  const killPause = byAction(['KILL', 'PAUSE']);
  const deny = byAction(['TOOL_DENY']);
  const rewrite = byAction(['TOOL_REWRITE']);

  const agentRows = useMemo(() => {
    if (!data) return [];
    const fleet = new Map((fleetData?.agents ?? []).map((a) => [a.agent_id, a]));
    return Object.keys(data.spend_by_agent)
      .map((id) => ({
        id,
        tasks: data.tasks_by_agent[id]?.tasks ?? 0,
        ok: data.tasks_by_agent[id]?.succeeded ?? 0,
        cps: data.tasks_by_agent[id]?.cost_per_success_usd ?? 0,
        spend: fleet.get(id)?.spend_usd ?? data.tasks_by_agent[id]?.spend_usd ?? data.spend_by_agent[id] ?? 0,
        budget: fleet.get(id)?.budget_usd ?? 0,
        saved: data.saved_by_action.filter((a) => a.agent_id === id).reduce((acc, a) => acc + a.usd, 0),
      }))
      .sort((a, b) => b.saved - a.saved || b.spend - a.spend);
  }, [data, fleetData]);

  const exportCsv = () => {
    const blob = new Blob([taskCsv(taskRows)], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'cloudsentinel-task-economics.csv';
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)', width: '100%' }}>
      <PageHeader
        title="Cost Burn-Down & ROI Attribution"
        summary="What the fleet spent, what the circuit breaker saved, and how each saved dollar is priced."
        actions={
          <>
            <button type="button" className="btn" onClick={() => refetch()} aria-label="Refresh financial metrics">
              Refresh
            </button>
            <button type="button" className="btn" onClick={exportCsv} aria-label="Export CSV" disabled={taskRows.length === 0}>
              <Download size={15} /> Export CSV
            </button>
          </>
        }
      >
        <Tabs<CostTab>
          label="Cost views"
          value={tab}
          onChange={setTab}
          tabs={[
            { value: 'overview', label: 'Overview' },
            { value: 'agents', label: 'By agent', count: agentRows.length || undefined },
            { value: 'method', label: 'Attribution' },
          ]}
        />
      </PageHeader>

      {isLoading || error || !data ? (
        <Panel title="Economic Return Summary" icon={<DollarSign size={18} />} loading={isLoading} error={error} onRetry={() => refetch()} />
      ) : tab === 'overview' ? (
        <>
          <section aria-label="Economic Return Summary" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <h2 className="kpi-label">Economic Return Summary</h2>
            <div style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr 1fr 1fr', gap: 18 }}>
              <KpiCard
                testId="roi-badge"
                label="Total value saved" detail={metric.savings}
                icon={<DollarSign size={15} />}
                value={fmtUsd(savedShown)}
                foot={`${fmtRoi(roiX)} ROI on ${fmtUsd(totalSpend)} of spend · ${data.interventions} ${data.interventions === 1 ? 'intervention' : 'interventions'}`}
              />
              <KpiCard label="Total fleet spend" detail={metric.spend} icon={<Coins size={15} />} value={fmtUsd(totalSpend)} foot={<span className="muted" style={{ fontSize: 'var(--type-micro-size)' }}>{agentRows.length} agents billed</span>} />
              {fmtUsd(data.cost_per_successful_task_usd) !== '$0.00' && <KpiCard label="Cost per success" detail={metric.costPerSuccess} icon={<Target size={15} />} value={fmtUsd(data.cost_per_successful_task_usd)} foot={<span className="muted" style={{ fontSize: 12 }}>{tasksSucceeded} / {tasksTotal} tasks resolved</span>} />}
              <KpiCard label="Wasted spend" detail={metric.wasted} icon={<AlertTriangle size={15} />} value={fmtUsd(data.wasted_usd)} foot={<span className="muted" style={{ fontSize: 12 }}>burned in loops</span>} />
            </div>
          </section>

          <section className="card card-pad" aria-label="What the circuit breaker saved">
            <CardHeader title={<MetricHint detail={metric.savings}>What the circuit breaker saved</MetricHint>} sub="Actual spend next to what the fleet would have spent if nothing had been stopped" />
            <SavingsPanel roi={data} actions={actionsData?.items ?? []} />
          </section>

          <div className="bento" style={{ alignItems: 'start' }}>
            <section className="card card-pad col-span-5" aria-label="When agents burn">
              <CardHeader title={<MetricHint detail={metric.tokenRate}>When agents burn</MetricHint>} sub="Average tokens per minute, last 30 minutes" />
              {heat.rows.length && heat.cols.length ? (
                <Heatmap testId="burn-heatmap" rows={heat.rows.map((r) => r.toUpperCase())} cols={heat.cols} values={heat.values} format={(v) => `${fmtCompact(v)}/min`} />
              ) : (
                <p className="muted">No metrics yet. The grid fills in once agents report spend.</p>
              )}
            </section>

            <section className="card col-span-7" aria-label="Spend vs Value Saved by Agent" style={{ padding: 'var(--space-6) 0 var(--space-2)' }}>
              <div style={{ padding: '0 var(--space-6)' }}>
                <CardHeader title="Spend vs. value saved by agent" sub="Ranked by dollars saved, against each agent's budget" />
              </div>
              <div data-testid="agent-spend-chart" style={{ overflowX: 'auto' }}>
                <table className="ui-table" aria-label="Agent spend and savings">
                  <thead>
                    <tr>
                      <th>Agent</th>
                      <th className="num"><MetricHint detail={metric.tasks}>Tasks</MetricHint></th>
                      <th className="num"><MetricHint detail={metric.costPerSuccess}>Cost / success</MetricHint></th>
                      <th><MetricHint detail={metric.budget}>Against budget</MetricHint></th>
                      <th className="num"><MetricHint detail={metric.savings}>Saved</MetricHint></th>
                    </tr>
                  </thead>
                  <tbody>
                    {agentRows.map((r) => {
                      const pct = r.budget > 0 ? r.spend / r.budget : 0;
                      return (
                        <tr key={r.id}>
                          <td>{r.id}</td>
                          <td className="num">{r.ok}/{r.tasks}</td>
                          <td className="num muted">{fmtUsd(r.cps)}</td>
                          <td style={{ minWidth: 170 }}>
                            <span style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                              <span style={{ flex: 1, height: 5, borderRadius: 'var(--radius-indicator)', background: 'var(--color-fill)' }}>
                                <span className="meter-fill" style={{ display: 'block', height: '100%', borderRadius: 'var(--radius-indicator)', width: `${Math.min(100, pct * 100)}%`, background: pct >= 0.8 ? 'var(--chart-alert)' : 'var(--chart-line)' }} />
                              </span>
                              <span style={{ fontSize: 12, width: 38, textAlign: 'right', color: pct >= 0.8 ? 'var(--color-state-killed)' : 'var(--color-state-healthy)' }}>{Math.round(pct * 100)}%</span>
                            </span>
                          </td>
                          <td className="num" style={{ color: r.saved > 0 ? 'var(--color-state-healthy)' : 'var(--color-text-muted)' }}>{r.saved > 0 ? `+${fmtUsd(r.saved)}` : '—'}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </>
      ) : tab === 'agents' ? (
        <>
          <section className="card card-pad" aria-label="Budget by Agent">
            <CardHeader title="Budget by agent" sub="How much of each agent's budget is used, and how long the rest lasts at its current rate" />
            <AgentBudgetCards agents={fleetData?.agents ?? []} roi={data} />
          </section>
          <section className="card" aria-label="Task Economics by Agent" style={{ padding: 'var(--space-6) 0 var(--space-2)' }}>
            <div style={{ padding: '0 var(--space-6)' }}>
              <CardHeader title="Task economics by agent" sub="Sorted by wasted spend" />
            </div>
            <div style={{ overflowX: 'auto' }}>
              <table className="ui-table" aria-label="Task economics">
                <thead>
                  <tr>
                    <th>Agent</th>
                    {([
                      ['Tasks', metric.tasks], ['Succeeded', metric.resolved], ['Failed', metric.failed],
                      ['Success rate', metric.taskSuccess], ['Spend', metric.spend],
                      ['Cost / success', metric.costPerSuccess], ['Wasted', metric.wasted],
                    ] as const).map(([label, detail]) => (
                      <th key={label} className="num"><MetricHint detail={detail}>{label}</MetricHint></th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {taskRows.length === 0 && (
                    <tr><td colSpan={8} className="muted">No task data yet.</td></tr>
                  )}
                  {taskRows.map((r) => (
                    <tr key={r.agent}>
                      <td>{r.agent}</td>
                      <td className="num">{r.tasks}</td>
                      <td className="num">{r.succeeded}</td>
                      <td className="num" style={{ color: r.failed > 0 ? 'var(--color-state-killed)' : undefined }}>{r.failed}</td>
                      <td className="num">{(r.success_rate * 100).toFixed(1)}%</td>
                      <td className="num">{fmtUsd(r.spend_usd)}</td>
                      <td className="num">{fmtUsd(r.cost_per_success_usd)}</td>
                      <td className="num" style={{ color: r.wasted_usd > 0 ? 'var(--color-state-suspicious)' : 'var(--color-text-muted)' }}>{fmtUsd(r.wasted_usd)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : (
        <section className="card card-pad" aria-label="Attribution Methodology">
          <CardHeader title="Attribution methodology" sub="How each saved dollar is priced. Select a row for the reasoning." />
          <div>
            <MethodRow
              title="KILL / PAUSE"
              formula={`saved = usd_per_min × ${horizon}`}
              detail="Priced at the agent's $/min at the moment of action, multiplied by the horizon: how long a runaway would have burned before a human noticed."
              usd={killPause}
              share={share(killPause)}
              color={ROSE}
            />
            <MethodRow
              title="TOOL_DENY"
              formula="saved = value_at_stake"
              detail="A denied tool call is credited with the full value that was at stake, such as the amount of a blocked refund or purchase."
              usd={deny}
              share={share(deny)}
              color="var(--color-state-paused)"
            />
            <MethodRow
              title="TOOL_REWRITE"
              formula="saved = value × (1 − new / old)"
              detail="A rewritten call is credited with the reduction only: the value at stake scaled by how much the amount was cut."
              usd={rewrite}
              share={share(rewrite)}
              color={CYAN}
            />
          </div>
        </section>
      )}
    </div>
  );
};
