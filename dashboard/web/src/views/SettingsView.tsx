import { MetricHint, metric } from '../components/MetricHint';
import { useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, CircuitBoard, Database, Upload } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { api, settingsPaths } from '../api/client';
import type { AlertsConfigView, AlertSeverity, UpdateAlertsConfig } from '../api/types';
import { FinalRoundEmpty, FinalRoundError, FinalRoundPanel, FinalRoundPending } from '../components/FinalRoundPanel';
import { useToast } from '../components/Toast';

const tabs = [
  { id: 'judge', label: 'Judge', icon: CircuitBoard },
  { id: 'alerts', label: 'Alerts', icon: Bell },
  { id: 'import', label: 'Memory import', icon: Database },
] as const;
type SettingsTab = typeof tabs[number]['id'];

const providerLabels: Record<string, string> = {
  claude: 'Claude',
  gemini: 'Gemini',
  ollama: 'Ollama',
  openai_compat: 'OpenAI-compatible',
  fallback: 'Fallback',
};

function JudgeSettings() {
  const query = useQuery({ queryKey: ['judge-providers'], queryFn: () => api.getJudgeProviders(), refetchInterval: false, retry: false });
  return (
    <>
      <FinalRoundPanel title="Judge providers">
        {query.isPending ? <FinalRoundPending label="Loading judge providers" rows={6} /> : query.error ? (
          <FinalRoundError title="Couldn’t load judge providers" path={settingsPaths.judge} error={query.error} onRetry={() => query.refetch()} />
        ) : !query.data?.providers.length ? (
          <FinalRoundEmpty title="No judge providers returned" detail="Configured providers will appear after the brain starts." />
        ) : (
          <>
            <div className="fr-panel-body fr-between">
              <div><p className="fr-label">Active provider</p><strong className="fr-active-provider">{providerLabels[query.data.active] ?? query.data.active}</strong></div>
              <span className="fr-chip">Read-only</span>
            </div>
            <div className="fr-table-wrap">
              <table className="fr-table" aria-label="Judge providers">
                <thead><tr><th scope="col">Provider</th><th scope="col">Model</th><th scope="col">Availability</th></tr></thead>
                <tbody>
                  {query.data.providers.map((provider) => (
                    <tr key={provider.name}>
                      <th scope="row">{providerLabels[provider.name] ?? provider.name}</th>
                      <td><code>{provider.model || '—'}</code></td>
                      <td><span className="fr-chip">{provider.active ? 'Active' : provider.configured ? 'Configured' : 'Not configured'}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </FinalRoundPanel>
      <div className="fr-stack">
        <FinalRoundPanel title="Server configuration">
          <div className="fr-panel-body fr-stack">
            <p>Providers and models are set through environment variables on the server. Restart the brain after changing them.</p>
            <p>Only provider names, model names, and configuration status are shown here.</p>
          </div>
        </FinalRoundPanel>
        <div className="fr-projector-only">
          <FinalRoundPanel title="Judge routing">
            <div className="fr-panel-body fr-stack">
              <div><strong>Automatic selection</strong><p>With <code>JUDGE_PROVIDER=auto</code>, the server prefers a configured Claude provider, then Gemini.</p></div>
              <div><strong>Deterministic fallback</strong><p>If a provider cannot answer or times out, local rules can still return a verdict.</p></div>
            </div>
          </FinalRoundPanel>
        </div>
      </div>
    </>
  );
}

function AlertForm({ config }: { config: AlertsConfigView }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [draft, setDraft] = useState<UpdateAlertsConfig>({});
  const enabled = draft.enabled ?? config.enabled;
  const severity = draft.min_severity ?? config.min_severity;
  const url = draft.webhook_url ?? '';
  const saving = useRef(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<Error | null>(null);
  const send = useMutation({
    mutationFn: () => api.testAlert(),
    onSuccess: (result) => {
      if (result.ok) toast.success('Test alert delivered', result.status == null ? 'The receiver accepted the event.' : `Receiver responded with HTTP ${result.status}.`);
      else toast.error('Test alert failed', [result.status == null ? '' : `HTTP ${result.status}`, result.error].filter(Boolean).join(' · '));
    },
    onError: () => toast.error('Test alert failed', 'Review the API detail and retry.'),
  });
  const busy = isSaving || send.isPending;

  async function saveConfig() {
    if (saving.current || send.isPending) return;
    saving.current = true;
    setIsSaving(true);
    setSaveError(null);
    const changes: UpdateAlertsConfig = { enabled, min_severity: severity };
    if (url.trim()) changes.webhook_url = url.trim();
    try {
      // Keep the receiver URL out of React Query's cached mutation variables.
      const updated = await api.updateAlertsConfig(changes);
      queryClient.setQueryData(['alerts-config'], updated);
      setDraft({});
      toast.success('Alert settings saved', 'Changes apply to the running brain.');
    } catch (error) {
      setSaveError(error instanceof Error ? error : new Error("Alert settings request failed."));
      toast.error('Couldn’t save alert settings', 'Review the API detail and retry.');
    } finally {
      saving.current = false;
      setIsSaving(false);
    }
  }

  return (
    <div className="fr-panel-body fr-stack">
      <form className="fr-stack" onSubmit={(event) => { event.preventDefault(); saveConfig(); }}>
        <fieldset className="fr-fieldset fr-stack" disabled={busy}>
          <div className="fr-between">
            <div><h3>Webhook delivery</h3><p>Send operational alerts to a configured receiver.</p></div>
            <label className="fr-switch"><input type="checkbox" role="switch" checked={enabled}
              onChange={(event) => setDraft({ ...draft, enabled: event.target.checked })} /> Enabled</label>
          </div>
          <div className="fr-inset fr-between">
            <div><p className="fr-label">Current receiver</p><code>{config.webhook_host || '—'}</code></div>
            <span className="fr-chip">{config.secret_set ? 'Signing configured' : 'Signing unavailable'}</span>
          </div>
          <div className="fr-field">
            <label htmlFor="fr-webhook-url">New webhook URL</label>
            <input id="fr-webhook-url" type="url" autoComplete="off" value={url}
              placeholder="https://hooks.example.invalid/alerts" aria-describedby="fr-webhook-help"
              onChange={(event) => setDraft({ ...draft, webhook_url: event.target.value })} />
            <small id="fr-webhook-help">Leave blank to keep the current receiver.</small>
          </div>
          <label className="fr-field">
            <span>Minimum severity</span>
            <select value={severity} onChange={(event) => setDraft({ ...draft, min_severity: event.target.value as AlertSeverity })}>
              <option value="warn">Warning and critical</option><option value="critical">Critical only</option>
            </select>
          </label>
          <div className="fr-actions">
            <button type="submit" className="fr-button fr-primary">{isSaving ? 'Saving…' : 'Save settings'}</button>
            <button type="button" className="fr-button" onClick={() => send.mutate()}>{send.isPending ? 'Sending…' : 'Send test alert'}</button>
          </div>
        </fieldset>
      </form>
      {saveError != null && <FinalRoundError title="Couldn’t save alert settings" method="PUT" path={settingsPaths.alerts}
        error={saveError} onRetry={busy ? undefined : saveConfig} />}
      {send.error && <FinalRoundError title="Couldn’t send a test alert" method="POST" path={settingsPaths.testAlert}
        error={send.error} onRetry={busy ? undefined : () => send.mutate()} />}
    </div>
  );
}

function AlertsSettings() {
  const query = useQuery({ queryKey: ['alerts-config'], queryFn: () => api.getAlertsConfig(), refetchInterval: false, retry: false });
  return (
    <>
      <FinalRoundPanel title="Alert delivery">
        {query.isPending ? <FinalRoundPending label="Loading alert delivery" /> : query.error ? (
          <FinalRoundError title="Couldn’t load alert settings" path={settingsPaths.alerts} error={query.error} onRetry={() => query.refetch()} />
        ) : query.data ? <AlertForm config={query.data} /> : (
          <FinalRoundEmpty title="No alert configuration returned" detail="Receiver and severity settings appear when the server returns its alert configuration." />
        )}
      </FinalRoundPanel>
      <div className="fr-stack">
        <FinalRoundPanel title="Test delivery">
          <div className="fr-panel-body fr-stack">
            <p>Send one synthetic event to the saved receiver. Testing is available while delivery is off.</p>
            <p>Runtime changes are reset on server restart.</p>
          </div>
        </FinalRoundPanel>
        <div className="fr-projector-only">
          <FinalRoundPanel title="Receiver checklist">
            <div className="fr-panel-body fr-stack">
              <div><strong>Use HTTPS</strong><p>HTTP is accepted for loopback receivers during local development.</p></div>
              <div><strong>Set signing on the server</strong><p>Configure <code>CS_WEBHOOK_SECRET</code> and verify <code>X-CS-Signature</code> at the receiver.</p></div>
              <div><strong>Check the receiver first</strong><p>Send a test alert before enabling delivery.</p></div>
            </div>
          </FinalRoundPanel>
        </div>
      </div>
    </>
  );
}

function MemoryImportSettings() {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File>();
  const [fileError, setFileError] = useState('');
  const [dragging, setDragging] = useState(false);
  const toast = useToast();
  const upload = useMutation({
    mutationFn: (selected: File) => api.importMemory(selected),
    onSuccess: (result) => {
      if (result.errors.length) toast.info('Import returned line errors', 'Review the import results.');
      else if (result.simulated) toast.success('Import preview complete', 'The results show what would be imported.');
      else toast.success('Memory import complete', 'The result table is up to date.');
    },
  });

  function choose(selected?: File) {
    upload.reset();
    const error = !selected ? '' : !/\.(csv|jsonl)$/i.test(selected.name)
      ? 'Choose a CSV or JSONL file.'
      : selected.size > 5 * 1024 * 1024 ? 'File exceeds the 5 MB limit.' : '';
    setFile(error ? undefined : selected);
    setFileError(error);
  }

  const result = upload.data;
  return (
    <>
      <FinalRoundPanel title="Import incident history">
        <div className="fr-panel-body fr-stack">
          <div className={`fr-dropzone ${dragging ? 'fr-dragging' : ''}`}
            onDragOver={(event) => { event.preventDefault(); if (!upload.isPending) setDragging(true); }}
            onDragLeave={(event) => { if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) setDragging(false); }}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              if (upload.isPending) return;
              if (input.current) input.current.value = '';
              choose(event.dataTransfer.files[0]);
            }}>
            <Upload size={20} strokeWidth={1.5} aria-hidden="true" />
            <label htmlFor="fr-import-file">Drop an incident history file or browse</label>
            <input id="fr-import-file" ref={input} type="file" disabled={upload.isPending}
              accept=".csv,.jsonl,text/csv,application/x-ndjson" onChange={(event) => choose(event.target.files?.[0])} />
            <p>CSV or JSONL · up to <code>5 MB</code></p>
          </div>
          <div className="fr-between">
            <a className="fr-link" href={`${import.meta.env.BASE_URL}examples/incident-history.sample.csv`} download>Download sample CSV</a>
            <p className="fr-file-name">{file?.name ?? 'No file selected'}</p>
          </div>
          {fileError && <p className="fr-field-error" role="alert">{fileError}</p>}
          <div className="fr-actions">
            <button type="button" className="fr-button fr-primary" disabled={!file || upload.isPending}
              onClick={() => file && upload.mutate(file)}>{upload.isPending ? 'Importing…' : 'Import incidents'}</button>
          </div>
        </div>
        {upload.isPending ? <FinalRoundPending label="Importing incident history" /> : upload.error ? (
          <FinalRoundError title="Couldn’t import incidents" method="POST" path={settingsPaths.memoryImport} error={upload.error}
            onRetry={() => file && upload.mutate(file)} />
        ) : result ? (
          <div className="fr-panel-body fr-results fr-stack">
            <div>
              <h3>Import results</h3>
              {result.simulated && <p>Mock preview. The file was checked locally and no incidents were written to memory.</p>}
            </div>
            <div className="fr-table-wrap">
              <table className="fr-table" aria-label="Memory import results">
                <thead><tr><th scope="col">Result</th><th scope="col">Count</th><th scope="col">Line / detail</th></tr></thead>
                <tbody>
                  <tr><th scope="row"><MetricHint detail={metric.imported}>Imported</MetricHint></th><td className="fr-mono">{result.imported}</td><td>—</td></tr>
                  <tr><th scope="row"><MetricHint detail={metric.skipped}>Skipped</MetricHint></th><td className="fr-mono">{result.skipped}</td><td>{result.skipped ? 'Duplicate incidents' : '—'}</td></tr>
                  <tr><th scope="row"><MetricHint detail={metric.importErrors}>Errors</MetricHint></th><td className="fr-mono">{result.errors.length}</td><td>{result.errors.length ? 'See details below' : '—'}</td></tr>
                  {result.errors.map(({ line, message }, index) => (
                    <tr key={index}><th scope="row">Error detail</th><td>—</td><td>{line > 0 && <>Line <code>{line}</code> · </>}{message}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : (
          <FinalRoundEmpty title="No import results yet" detail="Choose a CSV or JSONL file to see imported, skipped, and invalid rows." />
        )}
      </FinalRoundPanel>
      <div className="fr-stack">
        <FinalRoundPanel title="Required columns">
          <div className="fr-panel-body fr-stack">
            <p>Include each required field once. Use a timestamp with a time zone.</p>
            <p><code>agent_id</code>, <code>pattern</code>, <code>symptoms</code>, <code>root_cause</code>, <code>fix</code>, <code>outcome</code>, <code>created_at</code></p>
          </div>
        </FinalRoundPanel>
        <div className="fr-projector-only">
          <FinalRoundPanel title="Resolve import results">
            <div className="fr-panel-body fr-stack">
              <div><strong>Skipped</strong><p>An identical incident already exists in memory.</p></div>
              <div><strong>Errors</strong><p>Correct the fields on the reported lines and try the import again.</p></div>
            </div>
          </FinalRoundPanel>
        </div>
      </div>
    </>
  );
}

const tabContents = { judge: JudgeSettings, alerts: AlertsSettings, import: MemoryImportSettings };

export function SettingsView() {
  const [search, setSearch] = useSearchParams();
  const active = tabs.find((option) => option.id === search.get('tab'))?.id ?? 'judge';
  const buttons = useRef<Record<string, HTMLButtonElement | null>>({});
  const activate = (id: SettingsTab) => setSearch({ tab: id }, { replace: true });
  return (
    <div className="fr-settings fr-stack">
      <header className="fr-page-title">
        <h1>Settings</h1>
        <p>Inspect the judge and manage alert delivery and incident imports.</p>
      </header>
      <div className="fr-tabs" role="tablist" aria-label="Settings sections">
        {tabs.map(({ id, label, icon: Icon }, index) => (
          <button key={id} ref={(button) => { buttons.current[id] = button; }} type="button" role="tab" id={`settings-tab-${id}`}
            aria-selected={id === active} aria-controls={`settings-panel-${id}`} tabIndex={id === active ? 0 : -1}
            onClick={() => activate(id)} onKeyDown={(event) => {
              const target = { ArrowLeft: (index + tabs.length - 1) % tabs.length, ArrowRight: (index + 1) % tabs.length,
                Home: 0, End: tabs.length - 1 }[event.key];
              if (target === undefined) return;
              event.preventDefault();
              activate(tabs[target].id);
              buttons.current[tabs[target].id]?.focus();
            }}>
            <Icon size={16} strokeWidth={1.5} aria-hidden="true" /> {label}
          </button>
        ))}
      </div>
      {tabs.map(({ id }) => {
        const Content = tabContents[id];
        return (
          <section key={id} role="tabpanel" tabIndex={0} id={`settings-panel-${id}`} className="fr-settings-grid"
            aria-labelledby={`settings-tab-${id}`} hidden={id !== active}>
            {id === active && <Content />}
          </section>
        );
      })}
    </div>
  );
}
