import { AlertTriangle, Inbox } from 'lucide-react';
import type { ReactNode } from 'react';
import { ApiError, BASE_URL } from '../api/client';

export function FinalRoundPanel({ id, title, subtitle, children }: { id?: string; title: string; subtitle?: string; children: ReactNode }) {
  return (
    <section id={id} className="fr-panel" aria-label={title}>
      <header className="fr-panel-head">
        <h2>{title}</h2>
        {subtitle && <p>{subtitle}</p>}
      </header>
      {children}
    </section>
  );
}

export function FinalRoundPending({ label, rows = 3 }: { label: string; rows?: number }) {
  return (
    <div className="fr-skeleton" role="status" aria-label={label}>
      {Array.from({ length: rows }, (_, index) => (
        <div className="fr-skeleton-row" key={index} aria-hidden="true">
          <div><span /><span /><span /></div><div><span /><span /></div>
        </div>
      ))}
    </div>
  );
}

export function FinalRoundEmpty({ title, detail, icon: Icon = Inbox }: { title: string; detail: string; icon?: typeof Inbox }) {
  return (
    <div className="fr-empty">
      <Icon size={24} strokeWidth={1.5} aria-hidden="true" />
      <strong>{title}</strong><p>{detail}</p>
    </div>
  );
}

export function FinalRoundError({ title, method = 'GET', path, error, onRetry }: {
  title: string;
  method?: string;
  path: string;
  error: Error;
  onRetry?: () => void;
}) {
  const status = error instanceof ApiError && error.status ? `HTTP ${error.status}` : 'Network error';
  return (
    <div className="fr-error" role="alert">
      <AlertTriangle size={18} strokeWidth={1.5} aria-hidden="true" />
      <div>
        <strong>{title}</strong>
        <p><code>{method} {BASE_URL}{path}</code> · <code>{status}</code></p>
        <p>{error instanceof ApiError ? error.detail : error.message}</p>
        {onRetry && <button type="button" className="fr-button" onClick={onRetry}>Retry</button>}
      </div>
    </div>
  );
}
