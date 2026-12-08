import { MetricHint, metric } from './MetricHint';
import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ArrowUpRight, Database, X } from 'lucide-react';
import { api, similarIncidentsPath, type SimilarIncidentTarget } from '../api/client';
import type { SimilarIncidentItem, VerdictRow } from '../api/types';
import { historicalFix, type HistoricalFix } from '../utils/historicalFix';
import { FinalRoundEmpty, FinalRoundError, FinalRoundPanel, FinalRoundPending } from './FinalRoundPanel';

function ReadPostmortem({ incidentId, match, onClose }: {
  incidentId: number;
  match: SimilarIncidentItem;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const report = useQuery({
    queryKey: ['incident-postmortem', incidentId],
    queryFn: () => api.getIncidentPostmortem(incidentId),
    refetchInterval: false,
    retry: false,
  });
  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  return (
    <dialog className="fr-dialog" ref={dialog} onClose={onClose} aria-labelledby="archived-postmortem-title">
      <header className="fr-panel-head fr-between">
        <h2 id="archived-postmortem-title">Post-mortem · <code>{match.doc.agent_id ?? '—'}</code></h2>
        <button type="button" className="fr-button" aria-label="Close post-mortem" onClick={() => dialog.current?.close()}>
          <X size={16} strokeWidth={1.5} aria-hidden="true" />
        </button>
      </header>
      {report.isPending ? <FinalRoundPending label="Loading post-mortem" /> : report.error ? (
        <FinalRoundError title="Couldn’t load the post-mortem" path={`/v1/incidents/${incidentId}/postmortem`}
          error={report.error} onRetry={() => report.refetch()} />
      ) : (
        <div className="fr-panel-body fr-stack">
          <p className="fr-label">Archived incident <code>#{incidentId}</code></p>
          <div><h3>What happened</h3><p>{match.doc.text}</p></div>
          <div><h3>Root cause</h3><p>{report.data?.root_cause.reason || '—'}</p></div>
          <div><h3>What worked</h3><p>{match.doc.fix || '—'}</p></div>
          <div className="fr-inset"><strong>Outcome</strong><p>{report.data?.resolution || match.doc.outcome || '—'}</p></div>
        </div>
      )}
    </dialog>
  );
}

function MatchRow({ item, onOpen }: { item: SimilarIncidentItem; onOpen: (incidentId: number) => void }) {
  const { doc, score } = item;
  // Only first-party post-mortem routes from C2 are actionable.
  const incidentId = Number(item.postmortem_url?.match(/^\/v1\/incidents\/(\d+)\/postmortem$/)?.[1]);
  const matchDay = doc.created_at ? doc.created_at.slice(0, 10) : '';
  return (
    <li className="fr-match">
      <div className="fr-tight">
        <h3>
          {Number.isSafeInteger(incidentId) && incidentId > 0 ? (
            <button type="button" className="fr-chip fr-match-link" onClick={() => onOpen(incidentId)}>
              <code>{doc.pattern || '—'}</code>
              <ArrowUpRight size={16} strokeWidth={1.5} aria-hidden="true" />
              <span className="fr-visually-hidden">Open post-mortem for {doc.agent_id ?? 'unknown agent'}</span>
            </button>
          ) : <span className="fr-chip"><code>{doc.pattern || '—'}</code></span>}
        </h3>
        <p className="fr-match-meta"><code>{doc.agent_id ?? '—'}</code> · {matchDay ? <time dateTime={doc.created_at}>{matchDay}</time> : '—'}</p>
        <p className="fr-match-summary" title={doc.text}>{doc.text || '—'}</p>
        <p className="fr-match-fix"><strong>Fix</strong> {doc.fix || '—'}</p>
      </div>
      <div className="fr-match-score">
        <span className="fr-chip">{doc.outcome || '—'}</span>
        <div className="fr-between"><small><MetricHint detail={metric.similarity}>Similarity</MetricHint></small><strong className="fr-mono">{score.toFixed(2)}</strong></div>
        <meter min={0} max={1} value={score} aria-label="Similarity" />
      </div>
    </li>
  );
}

export function SimilarIncidents({ target }: { target: SimilarIncidentTarget | null }) {
  const path = target ? similarIncidentsPath(target) : '';
  const matches = useQuery({
    queryKey: ['similar-incidents', path],
    queryFn: () => api.getSimilarIncidents(target!),
    enabled: !!target,
    // An active agent can gain matches after its latest incident finishes indexing.
    refetchInterval: ({ state }) => target && 'agentId' in target && state.data?.enabled && !state.data.items.length
      ? 5000
      : false,
    retry: false,
  });
  const [opened, setOpened] = useState<{ incidentId: number; match: SimilarIncidentItem } | null>(null);
  const items = matches.data?.items.slice(0, 3) ?? [];
  return (
    <FinalRoundPanel id="similar-past-incidents" title="Similar past incidents">
      {!target ? (
        <FinalRoundEmpty title="No related incident to search" detail="Matches will appear when the selected replay has a recorded alert." />
      ) : matches.isPending ? <FinalRoundPending label="Loading similar incidents" /> : matches.error ? (
        <FinalRoundError title="Couldn’t load incident matches" path={path} error={matches.error} onRetry={() => matches.refetch()} />
      ) : !matches.data?.enabled ? (
        <FinalRoundEmpty title="Incident memory is off" detail="Enable incident memory on the server to retrieve matches." icon={Database} />
      ) : items.length === 0 ? (
        <FinalRoundEmpty title="No similar incidents yet" detail="Matches appear after similar incidents are indexed." />
      ) : (
        <ol className="fr-match-list" aria-label="Ranked incident matches">
          {items.map((match) => (
            <MatchRow key={match.doc.doc_id} item={match} onOpen={(incidentId) => setOpened({ incidentId, match })} />
          ))}
        </ol>
      )}
      {opened && <ReadPostmortem {...opened} onClose={() => setOpened(null)} />}
    </FinalRoundPanel>
  );
}

export function SeenBefore({ verdict, onUseFix }: { verdict: VerdictRow | null; onUseFix: (fix: HistoricalFix) => void }) {
  const matches = verdict?.similar_incidents ?? [];
  if (!matches.length) return null;
  const fix = historicalFix(matches);
  return (
    <section className="fr-callout fr-tight" aria-label="Seen before">
      <h3>Seen before: <span className="fr-mono"><MetricHint detail={metric.matching}>{matches.length}</MetricHint></span> similar {matches.length === 1 ? 'incident' : 'incidents'}</h3>
      <a className="fr-link" href="#similar-past-incidents">Review similar incidents</a>
      {fix ? (
        <>
          <p>History suggests updating <code>{fix.key}</code>. Review the draft in the memory editor before saving.</p>
          <button type="button" className="fr-button fr-primary" onClick={() => onUseFix(fix)}>Use this fix</button>
        </>
      ) : <p>Review the prior incidents for context before editing memory.</p>}
    </section>
  );
}
