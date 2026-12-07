import { Info } from 'lucide-react';
import { useEffect, useId, useState, type FocusEvent, type MouseEvent, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

export const metric = {
  savings: 'Estimated spend or value preserved by circuit breaker interventions.',
  spend: 'Total spend recorded for the selected agents and time window.',
  burn: 'Estimated cost per minute at the current rate of activity.',
  interventions: 'Actions the circuit breaker took to stop or limit agent activity.',
  tokenRate: 'Tokens the selected agents used per minute.',
  tokenPeak: 'The highest tokens-per-minute sample in the selected window.',
  overLimit: 'The count of samples that exceeded the learned token limit.',
  tokenLimit: 'The learned ceiling for normal token use in the selected fleet.',
  loop: 'How strongly recent activity matches a repeating loop, from zero to one.',
  budget: 'Spend so far as a share of the configured agent budget.',
  budgetLeft: 'The configured budget minus spend already recorded.',
  state: 'The most recent breaker state for the agent or replay moment.',
  distribution: 'How many agents are in each breaker state.',
  taskSuccess: 'Successful tasks as a share of all recorded tasks.',
  tasks: 'Total tasks reported by this agent in the ROI window.',
  resolved: 'Tasks that completed successfully in the ROI window.',
  unresolved: 'Recorded tasks that did not complete successfully in the ROI window.',
  failed: 'Tasks that ended with a reported failure.',
  costPerSuccess: 'Spend divided by the number of successfully completed tasks.',
  wasted: 'Spend attributed to loops and unsuccessful work.',
  held: 'Tool calls and memory fixes awaiting an operator decision.',
  delta: 'Percent change between the first and last samples shown.',
  roi: 'Estimated value saved divided by recorded spend.',
  elapsed: 'Elapsed time for this operation.',
  spans: 'Tokens consumed and USD cost recorded for this execution span.',
  confidence: 'The judge’s confidence in its verdict.',
  calls: 'The number of observed calls across this connection.',
  memoryVersion: 'The saved working memory revision that existed at this moment.',
  similarity: 'How closely this earlier incident matches the current one, from zero to one.',
  avoidedProjection: 'Recorded spend plus the value estimated to have been lost without the breaker.',
  runway: 'Estimated time before the remaining budget is exhausted at the current burn rate.',
  share: 'This action’s share of the total estimated savings.',
  imported: 'Valid rows added to incident memory during this import.',
  skipped: 'Rows skipped because the same incident already exists.',
  importErrors: 'Rows or file checks that failed validation during the import.',
  containment: 'Elapsed time between the first recorded alert and the breaker action.',
  actionTime: 'The recorded UTC timestamp of the breaker intervention.',
  baseline: 'The current rate divided by the agent’s learned normal rate.',
  fleetSize: 'The count of agents currently reporting to the circuit breaker.',
  incidents: 'Recorded incidents available to replay.',
  events: 'The number of recorded alerts, verdicts, actions and other events in this incident.',
  verdict: 'The most recent judge decision at the selected replay moment.',
  graphCycles: 'Connections that form a path back to an earlier node.',
  graphStep: 'The position of this transition in the execution trace.',
  matching: 'Prior incidents identified as similar to the current one.',
  queued: 'Elapsed time since this request entered the queue.',
  fleetBudget: 'Recorded fleet spend compared with the total budget, alongside the count of paused or killed agents.',
  spendAtStake: 'The money associated with this tool call if it goes through.',
} as const;

export function useMetricTooltip(detail: string) {
  const id = useId();
  const [target, setTarget] = useState<HTMLElement | null>(null);
  const [bounds, setBounds] = useState<DOMRect | null>(null);

  useEffect(() => {
    if (!target) return;
    const measure = () => setBounds(target.getBoundingClientRect());
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setTarget(null);
    };
    measure();
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('resize', measure);
    window.addEventListener('scroll', measure, true);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('resize', measure);
      window.removeEventListener('scroll', measure, true);
    };
  }, [target]);

  const show = (event: FocusEvent<HTMLElement> | MouseEvent<HTMLElement>) => setTarget(event.currentTarget);
  const hide = (event: MouseEvent<HTMLElement>) => {
    const related = event.relatedTarget;
    if (related instanceof Element && related.closest('[role="tooltip"]')?.id === id) return;
    if (!event.currentTarget.matches(':focus-visible')) setTarget(null);
  };
  const rect = target && bounds && bounds.bottom > 0 && bounds.top < window.innerHeight ? bounds : null;
  const width = rect ? Math.min(240, window.innerWidth - 16) : undefined;
  const left = rect && width ? Math.max(8, Math.min(rect.left, window.innerWidth - width - 8)) : 0;
  const above = rect && rect.bottom > window.innerHeight - 84;

  return {
    trigger: {
      'aria-describedby': id,
      onFocus: show,
      onBlur: () => setTarget(null),
      onMouseEnter: show,
      onMouseLeave: hide,
    },
    tooltip: createPortal(
      <span
        id={id}
        className="metric-tip"
        role="tooltip"
        hidden={!rect}
        onMouseLeave={() => { if (!target?.matches(':focus-visible')) setTarget(null); }}
        style={{ left, width, top: above ? rect.top : rect?.bottom, transform: above ? 'translateY(-100%)' : undefined }}
      >{detail}</span>,
      document.body,
    ),
  };
}

export function MetricHint({ children, detail, inline = false }: { children: ReactNode; detail: string; inline?: boolean }) {
  const { trigger, tooltip } = useMetricTooltip(detail);
  return (
    <span className={inline ? 'metric-hint metric-hint-inline' : 'metric-hint'} tabIndex={0} {...trigger}>
      {children}{!inline && <Info aria-hidden="true" className="metric-info" size={13} />}{tooltip}
    </span>
  );
}
