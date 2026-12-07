import { MetricHint, metric } from '../components/MetricHint';
import { fmtUsd } from '../utils/costView';
import { livePoll } from '../utils/live';
import React, { useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { AlertTriangle, Link2, Play, Pause, ShieldCheck } from 'lucide-react';
import { api } from '../api/client';
import type { AgentState } from '../api/types';
import { Panel } from '../components/Panel';
import { SeenBefore, SimilarIncidents } from '../components/SimilarIncidents';
import { FinalRoundPanel } from '../components/FinalRoundPanel';
import { PageHeader } from '../components/ui';
import { StateBadge } from '../components/StateBadge';
import { GanttReplay, type GanttBar, type GanttKind } from '../components/viz';
import { buildIncidents, stateAt, type EventKind, type Outcome } from '../utils/incidents';

// event kind -> the replay chart's colour vocabulary
const KIND_TO_BAR: Record<EventKind, GanttKind> = { alert: 'error', verdict: 'llm', action: 'action', memory: 'tool' };

const OUTCOME_COLOR: Record<Outcome, string> = {
  killed: 'var(--color-state-killed-text)',
  paused: 'var(--color-state-paused-text)',
  healed: 'var(--color-state-healthy)',
  open: 'var(--color-state-suspicious)',
};

const KNOWN_STATES = ['healthy', 'suspicious', 'paused', 'probation', 'killed'];
const fmtTime = (ts: number) => new Date(ts).toLocaleTimeString();
const SPEED = 4; // replay at 4x
const TICK_MS = 100;
const TAIL_MS = 30_000; // keep replaying a little past the last event to see the aftermath

export const IncidentsView: React.FC = () => {
  const navigate = useNavigate();
  const poll = { refetchInterval: livePoll };
  const alertsQ = useQuery({ queryKey: ['alerts', 100], queryFn: () => api.getAlerts(100), ...poll });
  const actionsQ = useQuery({ queryKey: ['actions', 200], queryFn: () => api.getActions(200), ...poll });
  const verdictsQ = useQuery({ queryKey: ['verdicts', 100], queryFn: () => api.getVerdicts(100), ...poll });
  const metricsQ = useQuery({ queryKey: ['metrics', 60], queryFn: () => api.getMetrics(60), ...poll });

  // D16: /incidents/:incidentId?t=<epoch ms> opens the replay at that moment
  const { incidentId } = useParams();
  const [search] = useSearchParams();
  const [selectedId, setSelectedId] = useState<string | null>(incidentId ?? null);
  const [t, setT] = useState(() => Number(search.get('t')) || 0);
  const [copied, setCopied] = useState<'idle' | 'ok' | 'fail'>('idle');
  const [playing, setPlaying] = useState(false);

  const alerts = alertsQ.data?.items ?? [];
  const actions = actionsQ.data?.items ?? [];
  const verdicts = verdictsQ.data?.items ?? [];
  const metrics = metricsQ.data?.metrics ?? [];

  // first pass picks the selected agent; the memory edits of that agent are then added to its timeline
  const baseIncidents = useMemo(() => buildIncidents(actions, verdicts, alerts), [actions, verdicts, alerts]);
  const selected = baseIncidents.find((item) => item.id === selectedId);
  const latestAlerted = baseIncidents.find((item) => item.events.some((event) => event.alertId != null));
  const base = selected ?? latestAlerted ?? baseIncidents[0];
  const selectedAgent = base?.agent_id;
  const memoryQ = useQuery({
    queryKey: ['memory-history', selectedAgent],
    queryFn: () => api.getMemoryHistory(selectedAgent as string, 20),
    enabled: !!selectedAgent,
    refetchInterval: livePoll,
  });
  const memoryRows = useMemo(() => memoryQ.data?.items ?? [], [memoryQ.data]);

  const incidents = useMemo(
    () => buildIncidents(actions, verdicts, alerts, selectedAgent ? { [selectedAgent]: memoryRows } : {}),
    [actions, verdicts, alerts, selectedAgent, memoryRows]
  );
  // the same incident with the selected agent's memory edits merged in (its start may move, its identity does not)
  const incident = base ? incidents.find((i) => i.agent_id === base.agent_id && i.start <= base.end && i.end >= base.start) ?? base : undefined;

  // jump to the start of an incident when it is selected
  useEffect(() => {
    if (base && selectedId !== base.id) {
      setSelectedId(base.id);
      setT(base.start);
      setPlaying(false);
    }
  }, [base, selectedId]);

  // keep t inside the (possibly growing) incident window
  const start = incident?.start ?? 0;
  const end = incident ? incident.end + TAIL_MS : 1;
  const clamped = Math.min(Math.max(t, start), end);

  useEffect(() => {
    if (!playing) return;
    const h = setInterval(() => {
      setT((prev) => {
        const next = prev + TICK_MS * SPEED;
        if (next >= end) {
          setPlaying(false);
          return end;
        }
        return next;
      });
    }, TICK_MS);
    return () => clearInterval(h);
  }, [playing, end]);

  const snap = incident ? stateAt(clamped, incident.agent_id, metrics, verdicts, memoryRows) : null;
  const firstAlert = base?.events.find((event) => event.kind === 'alert');
  const recordedAlert = base?.events.find((event) => event.alertId != null)?.alertId;
  const intervention = firstAlert && base?.events.find((event) => event.kind === 'action'
    && (event.title === 'PAUSE' || event.title === 'KILL') && event.ts >= firstAlert.ts);
  const verdictTime = new Date(snap?.verdict?.created_at ?? '').getTime();
  const replayVerdict = snap && incident && verdictTime >= incident.start ? snap.verdict : null;
  const bars: GanttBar[] = (incident?.events ?? []).map((e, i, all) => {
    const next = all[i + 1]?.ts ?? e.ts + 4000;
    return {
      id: `${e.kind}-${i}`,
      start: e.ts,
      end: Math.max(e.ts + 1200, Math.min(next, e.ts + 8000)),
      kind: KIND_TO_BAR[e.kind],
      label: e.title,
      detail: e.detail,
      who: e.agent_id,
    };
  });

  const copyLink = async () => {
    if (!incident) return;
    const url = `${window.location.origin}/incidents/${encodeURIComponent(base?.id ?? incident.id)}?t=${Math.round(clamped)}`;
    try {
      await navigator.clipboard.writeText(url);
      setCopied('ok');
    } catch {
      setCopied('fail');
      window.prompt('Copy this link', url);
    }
    setTimeout(() => setCopied('idle'), 2200);
  };

  const onScrubKey = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      e.preventDefault();
      setPlaying(false);
      setT(Math.min(end, Math.max(start, clamped + (e.key === 'ArrowRight' ? 1000 : -1000))));
    }
  };

  const loading = alertsQ.isLoading || actionsQ.isLoading || verdictsQ.isLoading || metricsQ.isLoading;
  const error = alertsQ.error || actionsQ.error || verdictsQ.error || metricsQ.error;
  const retry = () => {
    alertsQ.refetch();
    actionsQ.refetch();
    verdictsQ.refetch();
    metricsQ.refetch();
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)', width: '100%' }}>
      <PageHeader
        title="Incident Replay & Interventions Timeline"
        summary={<>
          <MetricHint detail={metric.incidents}>{baseIncidents.length} {baseIncidents.length === 1 ? 'incident' : 'incidents'}</MetricHint>
          {' · '}<MetricHint detail={metric.interventions}>{actions.length} {actions.length === 1 ? 'intervention' : 'interventions'} logged</MetricHint>
          {' · Scrub any incident to see the agent’s state at that moment.'}
        </>}
      />

      <Panel
        title="Detected Incident Alerts"
        icon={<AlertTriangle size={18} />}
        loading={loading}
        error={error}
        empty={baseIncidents.length === 0}
        emptyTitle="Zero Active Incidents"
        emptyMessage="No anomaly flags or semantic loop alerts have tripped the circuit breaker."
        onRetry={retry}
      >
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(240px, 1fr) minmax(0, 2.4fr)', gap: 'var(--space-4)' }}>
          {/* Incident list */}
          <div role="listbox" aria-label="Incidents" style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)', maxHeight: 560, overflowY: 'auto', paddingRight: 4 }}>
            {baseIncidents.map((inc) => {
              const sel = inc.id === base?.id;
              return (
                <button
                  key={inc.id}
                  type="button"
                  role="option"
                  title={metric.savings}
                  aria-selected={sel}
                  data-testid={`incident-${inc.id}`}
                  onClick={() => {
                    setSelectedId(inc.id);
                    setT(inc.start);
                    setPlaying(false);
                  }}
                  style={{
                    textAlign: 'left',
                    padding: 'var(--space-3)',
                    backgroundColor: sel ? 'var(--color-surface-elevated)' : 'var(--color-fill)',
                    boxShadow: sel ? 'inset 0 0 0 2px var(--color-accent)' : 'none',
                    borderRadius: 'var(--radius-md)',
                    color: 'var(--color-text-primary)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 'var(--space-2)' }}>
                    <strong style={{ fontFamily: 'var(--font-mono)' }}><span className="fr-visually-hidden">Incident </span>{inc.agent_id}</strong>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--type-micro-size)', fontWeight: 700, textTransform: 'uppercase', color: OUTCOME_COLOR[inc.outcome] }}>
                      {inc.outcome}
                    </span>
                  </div>
                  <div className="tabular-nums" style={{ display: 'flex', justifyContent: 'space-between', fontSize: 'var(--type-micro-size)', color: 'var(--color-text-muted)', marginTop: 2 }}>
                    <span title={metric.events}>{fmtTime(inc.start)} · {inc.events.length} events</span>
                    <span style={{ color: inc.saved_usd > 0 ? 'var(--color-state-healthy)' : undefined }}>
                      {inc.saved_usd > 0 ? `+${fmtUsd(inc.saved_usd)} saved` : `${fmtUsd(0)} saved`}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Replay */}
          {incident && snap && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)', minWidth: 0 }}>
              <div data-testid="incident-timeline">
                <GanttReplay
                  title="Incident replay"
                  bars={bars}
                  domain={[start, end]}
                  scrub={clamped}
                  onScrub={(x) => {
                    setPlaying(false);
                    setT(Math.min(end, Math.max(start, x)));
                  }}
                  kinds={['error', 'llm', 'action', 'tool']}
                />
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}>
                <button
                  type="button"
                  onClick={() => {
                    if (!playing && clamped >= end) setT(start);
                    setPlaying((p) => !p);
                  }}
                  style={{ display: 'flex', alignItems: 'center', gap: 6, padding: 'var(--space-2) var(--space-3)', backgroundColor: 'var(--color-accent)', color: 'var(--color-action-ink)', borderRadius: 'var(--radius-sm)', fontWeight: 600, fontSize: 'var(--type-body-sm-size)' }}
                >
                  {playing ? <Pause size={13} /> : <Play size={13} fill="currentColor" />} {playing ? 'Pause' : 'Play 4×'}
                </button>
                <input
                  type="range"
                  aria-label="Replay scrubber"
                  min={start}
                  max={end}
                  step={50}
                  value={clamped}
                  onChange={(e) => {
                    setPlaying(false);
                    setT(Number(e.target.value));
                  }}
                  onKeyDown={onScrubKey}
                  style={{ flex: 1, accentColor: 'var(--color-accent)' }}
                />
                <span className="tabular-nums" style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--type-micro-size)', color: 'var(--color-text-secondary)' }}>
                  {fmtTime(clamped)}
                </span>
                <button
                  type="button"
                  aria-label="Copy share link"
                  onClick={copyLink}
                  style={{ display: 'flex', alignItems: 'center', gap: 6, padding: 'var(--space-2) var(--space-3)', border: '1px solid var(--color-border)', borderRadius: 'var(--radius-sm)', color: 'var(--color-text-primary)', fontSize: 'var(--type-body-sm-size)', fontWeight: 600 }}
                >
                  <Link2 size={13} /> {copied === 'ok' ? 'Link copied' : copied === 'fail' ? 'Copy blocked: link shown' : 'Share'}
                </button>
              </div>

              <div
                data-testid="incident-snapshot"
                style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 'var(--space-3)', backgroundColor: 'var(--color-fill)', borderRadius: 'var(--radius-md)', padding: 'var(--space-4)' }}
              >
                <div>
                  <div className="kpi-label"><MetricHint detail={metric.state}>STATE</MetricHint></div>
                  <div style={{ marginTop: 4 }}>
                    {KNOWN_STATES.includes(snap.state) ? <StateBadge state={snap.state as AgentState} /> : <span>{snap.state}</span>}
                  </div>
                </div>
                <div>
                  <div className="kpi-label"><MetricHint detail={metric.burn}>$/MIN</MetricHint></div>
                  <div className="tabular-nums" style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, marginTop: 4 }}>
                    {fmtUsd(snap.usd_per_min, 'rate')}
                  </div>
                </div>
                <div>
                  <div className="kpi-label"><MetricHint detail={metric.loop}>LOOP SCORE</MetricHint></div>
                  <div className="tabular-nums" style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, marginTop: 4 }}>
                    {snap.loop_score === null ? '—' : snap.loop_score.toFixed(2)}
                  </div>
                </div>
                <div>
                  <div className="kpi-label"><MetricHint detail={metric.memoryVersion}>MEMORY</MetricHint></div>
                  <div className="tabular-nums" style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, marginTop: 4 }}>
                    {snap.memory_version === null ? '—' : `v${snap.memory_version}`}
                  </div>
                </div>
                <div style={{ gridColumn: '1 / -1' }}>
                  <div className="kpi-label"><MetricHint detail={metric.verdict}>VERDICT AT THIS MOMENT</MetricHint></div>
                  <div style={{ marginTop: 4, fontSize: 'var(--type-body-sm-size)' }}>
                    {snap.verdict ? (
                      <>
                        <strong style={{ fontFamily: 'var(--font-mono)' }}>{snap.verdict.action}</strong>{' '}
                        <span style={{ color: 'var(--color-text-secondary)' }}>{snap.verdict.reason}</span>
                      </>
                    ) : (
                      <span style={{ color: 'var(--color-text-muted)' }}>No verdict yet at this moment.</span>
                    )}
                  </div>
                </div>
              </div>
              <SeenBefore verdict={replayVerdict} onUseFix={(fix) => navigate(
                `/agents/${encodeURIComponent(incident.agent_id)}`,
                { state: { historicalFix: fix } },
              )} />
            </div>
          )}
        </div>
      </Panel>

      {incident && (
        <div className={firstAlert && intervention ? 'fr-replay-review' : undefined}>
          <SimilarIncidents key={base?.id} target={recordedAlert == null ? null : { incidentId: recordedAlert }} />
          {firstAlert && intervention && (
            <div className="fr-projector-only">
              <FinalRoundPanel title="Containment">
                <dl className="fr-panel-body fr-stack fr-containment">
                  <div className="fr-between"><dt>Breaker action</dt>
                    <dd><StateBadge state={intervention.title === 'PAUSE' ? 'paused' : 'killed'} /></dd>
                  </div>
                  <div className="fr-between"><dt><MetricHint detail={metric.containment}>First alert to intervention</MetricHint></dt>
                    <dd className="fr-mono">{Math.round((intervention.ts - firstAlert.ts) / 1000)} s</dd>
                  </div>
                  <div className="fr-between"><dt><MetricHint detail={metric.actionTime}>Time of intervention</MetricHint></dt>
                    <dd><time dateTime={new Date(intervention.ts).toISOString()}>
                      {new Date(intervention.ts).toISOString().slice(11, 19)} UTC
                    </time></dd>
                  </div>
                </dl>
              </FinalRoundPanel>
            </div>
          )}
        </div>
      )}

      <Panel
        title="Automated Interventions Log"
        icon={<ShieldCheck size={18} />}
        loading={actionsQ.isLoading}
        error={actionsQ.error}
        empty={actions.length === 0}
        emptyTitle="No Actions Logged"
        emptyMessage="Circuit breaker has not intervened on any running agent containers."
        onRetry={() => actionsQ.refetch()}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
          {actions.slice(0, 20).map((act) => (
            <div
              key={act.id}
              style={{ backgroundColor: 'var(--color-fill)', borderRadius: 'var(--radius-md)', padding: 'var(--space-3) var(--space-4)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}
            >
              <div>
                <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: act.action === 'KILL' ? 'var(--color-state-killed-text)' : 'var(--color-state-paused-text)', marginRight: 'var(--space-2)' }}>
                  [{act.action}]
                </span>
                <span style={{ fontWeight: 600 }}>{act.agent_id}: </span>
                <span style={{ color: 'var(--color-text-secondary)' }}>{act.reason}</span>
              </div>
              {act.usd_saved_estimate > 0 && (
                <span className="tabular-nums" style={{ color: 'var(--color-state-healthy)', fontWeight: 600, fontSize: 'var(--type-micro-size)' }}>
                  <MetricHint detail={metric.savings}>+{fmtUsd(act.usd_saved_estimate)} Saved</MetricHint>
                </span>
              )}
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
};
