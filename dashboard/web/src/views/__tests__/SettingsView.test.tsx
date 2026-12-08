import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError } from '../../api/client';
import { ToastProvider } from '../../components/Toast';
import { SettingsView } from '../SettingsView';

function renderSettings(tab = 'judge', client = new QueryClient()) {
  return render(<QueryClientProvider client={client}>
    <ToastProvider>
      <MemoryRouter initialEntries={[`/settings?tab=${tab}`]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <SettingsView />
      </MemoryRouter>
    </ToastProvider>
  </QueryClientProvider>);
}

afterEach(() => vi.restoreAllMocks());

describe('settings states', () => {
  it('shows the judge skeleton while providers load', () => {
    vi.spyOn(api, 'getJudgeProviders').mockImplementation(() => new Promise(() => {}));
    renderSettings();
    expect(screen.getByRole('status', { name: 'Loading judge providers' })).toBeVisible();
  });

  it('shows the empty judge result', async () => {
    vi.spyOn(api, 'getJudgeProviders').mockResolvedValue({ active: '', providers: [] });
    renderSettings();
    expect(await screen.findByText('No judge providers returned')).toBeVisible();
  });

  it('retries a provider error and renders read-only details', async () => {
    vi.spyOn(api, 'getJudgeProviders').mockRejectedValueOnce(new ApiError(503, 'Brain unavailable'))
      .mockResolvedValue({ active: 'fallback', providers: [{ name: 'fallback', model: '', configured: true, active: true }] });
    renderSettings();
    expect(await screen.findByRole('alert')).toHaveTextContent('Brain unavailable');
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByRole('table', { name: 'Judge providers' })).toHaveTextContent('Fallback');
    expect(screen.getByText('Read-only')).toBeVisible();
  });

  it('shows a loading shell and can recover when alert settings fail to load', async () => {
    let rejectLoad: (error: Error) => void = () => {};
    vi.spyOn(api, 'getAlertsConfig')
      .mockImplementationOnce(() => new Promise((_, reject) => { rejectLoad = reject; }))
      .mockResolvedValue({ enabled: false, min_severity: 'warn', webhook_host: null, secret_set: false });
    renderSettings('alerts');
    expect(screen.getByRole('status', { name: 'Loading alert delivery' })).toBeVisible();
    rejectLoad(new ApiError(503, 'Alert configuration unavailable'));
    expect(await screen.findByRole('alert')).toHaveTextContent('GET /v1/alerts/config');
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText('Signing unavailable')).toBeVisible();
  });

  it('saves severity and shows success and failure from the signed test endpoint', async () => {
    const initial = { enabled: false, min_severity: 'warn', webhook_host: 'hooks.example.invalid', secret_set: true } as const;
    vi.spyOn(api, 'getAlertsConfig').mockResolvedValue(initial);
    const save = vi.spyOn(api, 'updateAlertsConfig').mockResolvedValue({ ...initial, enabled: true, min_severity: 'critical' });
    const send = vi.spyOn(api, 'testAlert')
      .mockResolvedValueOnce({ ok: true, status: 200, error: '' })
      .mockResolvedValueOnce({ ok: false, status: 503, error: 'Receiver unavailable' });
    renderSettings('alerts');
    fireEvent.click(await screen.findByRole('switch', { name: 'Enabled' }));
    fireEvent.change(screen.getByLabelText('Minimum severity'), { target: { value: 'critical' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }));
    await waitFor(() => expect(save).toHaveBeenCalledWith({ enabled: true, min_severity: 'critical' }));
    await screen.findByText('Alert settings saved');
    expect(screen.getByLabelText('New webhook URL')).toHaveValue('');
    expect(screen.getByText('Signing configured')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Send test alert' }));
    expect(await screen.findByText('Test alert delivered')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Send test alert' }));
    expect(await screen.findByText('Test alert failed')).toBeVisible();
    expect(screen.getByText(/Receiver unavailable/)).toBeVisible();
    expect(send).toHaveBeenCalledTimes(2);
  });

  it('keeps the full receiver URL outside the React Query cache even while saving', async () => {
    const config = { enabled: true, min_severity: 'warn', webhook_host: 'example.invalid', secret_set: true } as const;
    vi.spyOn(api, 'getAlertsConfig').mockResolvedValue(config);
    let finish = () => {};
    const save = vi.spyOn(api, 'updateAlertsConfig').mockImplementation(() =>
      new Promise((resolve) => { finish = () => resolve(config); }),
    );
    const client = new QueryClient();
    renderSettings('alerts', client);
    const url = 'https://example.invalid/synthetic-receiver';
    const input = await screen.findByLabelText('New webhook URL');
    fireEvent.change(input, { target: { value: url } });
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }));
    expect(save).toHaveBeenCalledWith({ enabled: true, min_severity: 'warn', webhook_url: url });
    expect(client.getMutationCache().getAll()).toHaveLength(0);
    finish();
    await screen.findByText('Alert settings saved');
    expect(input).toHaveValue('');
    expect(client.getMutationCache().getAll()).toHaveLength(0);
    expect(JSON.stringify(client.getQueryData(['alerts-config']))).not.toContain(url);
  });

  it('disables a second upload and shows a loading skeleton until the upload returns', async () => {
    vi.spyOn(api, 'importMemory').mockImplementation(() => new Promise(() => {}));
    renderSettings('import');
    const input = screen.getByLabelText('Drop an incident history file or browse');
    fireEvent.change(input, { target: { files: [new File(['{}'], 'history.jsonl')] } });
    fireEvent.click(screen.getByRole('button', { name: 'Import incidents' }));
    expect(await screen.findByRole('status', { name: 'Importing incident history' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Importing…' })).toBeDisabled();
    expect(input).toBeDisabled();
  });

  it('handles empty, file validation, import errors and line-numbered results', async () => {
    const upload = vi.spyOn(api, 'importMemory').mockRejectedValueOnce(new ApiError(503, 'Memory disabled'))
      .mockResolvedValue({ imported: 1, skipped: 2, errors: [{ line: 4, message: 'Invalid fields: created_at' }] });
    renderSettings('import');
    expect(screen.getByLabelText('Drop an incident history file or browse')).toBeVisible();
    expect(screen.queryByRole('table', { name: 'Memory import results' })).toBeNull();
    const input = screen.getByLabelText('Drop an incident history file or browse');
    fireEvent.change(input, { target: { files: [new File([], 'notes.txt')] } });
    expect(screen.getByRole('alert')).toHaveTextContent('Choose a CSV or JSONL file.');
    expect(screen.getByRole('button', { name: 'Import incidents' })).toBeDisabled();
    fireEvent.change(input, { target: { files: [new File(['{}'], 'history.jsonl')] } });
    fireEvent.click(screen.getByRole('button', { name: 'Import incidents' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('POST /v1/memory/import');
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    const result = await screen.findByRole('table', { name: 'Memory import results' });
    expect(within(result).getByRole('row', { name: /Imported 1/ })).toBeVisible();
    expect(within(result).getByText(/Invalid fields: created_at/).closest('tr')).toHaveTextContent('Line 4');
    expect(upload).toHaveBeenCalledTimes(2);
  });
});
