import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { currentMonth, prevMonth } from '../shared/dates';
import { STATEMENT } from './testing';
import { Bills } from './bills';
import { Statement } from './statement.model';

const MONTH = prevMonth(currentMonth());
const DRAFT: Statement = { ...STATEMENT, status: 'draft', has_pdf: false, issued_at: null };
const listReq = (r: { url: string }) => r.url === '/api/v1/statements';

async function setup(statements: Statement[]) {
  await render(Bills, {
    providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  const http = TestBed.inject(HttpTestingController);
  const req = http.expectOne(listReq);
  expect(req.request.params.get('month')).toBe(MONTH);
  req.flush(statements);
  if (statements.length) await screen.findByText(statements[0].customer_name);
  return { http };
}

const conflict = (code: string) =>
  [
    { error: { code, message: code, field: null } },
    { status: 409, statusText: 'Conflict' },
  ] as const;

describe('Bills page', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('generate creates drafts for the month', async () => {
    const { http } = await setup([]);
    await userEvent.click(screen.getByRole('button', { name: 'Generate drafts' }));
    const req = http.expectOne('/api/v1/statements/generate');
    expect(req.request.body).toEqual({ month: MONTH });
    req.flush([DRAFT]);
    expect(await screen.findByText('Asha')).toBeTruthy();
    expect(screen.getByText('Draft')).toBeTruthy();
    expect(screen.getByText('Amount due 8,50 €')).toBeTruthy();
  });

  it('issue asks for confirmation, then posts', async () => {
    const { http } = await setup([{ ...DRAFT, month: '2026-10' }]);
    await userEvent.click(screen.getByRole('button', { name: 'Issue bill for Asha' }));
    expect(screen.getByRole('dialog').textContent).toContain('Issuing locks');
    http.expectNone((r) => r.url.endsWith('/issue'));
    await userEvent.click(screen.getByRole('button', { name: 'Issue' }));
    http.expectOne('/api/v1/statements/1/issue').flush(STATEMENT);
    expect(await screen.findByText('Issued')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Share bill for Asha on WhatsApp' })).toBeTruthy();
  });

  it('confirmation names the month', async () => {
    await setup([DRAFT]);
    await userEvent.click(screen.getByRole('button', { name: 'Issue bill for Asha' }));
    const { formatMonth } = await import('../shared/dates');
    expect(screen.getByRole('dialog').textContent).toContain(formatMonth(MONTH));
  });

  it('issue all stops at the first error', async () => {
    const { http } = await setup([DRAFT, { ...DRAFT, id: 2, customer_name: 'Ravi' }]);
    await userEvent.click(screen.getByRole('button', { name: 'Issue all drafts (2)' }));
    await userEvent.click(screen.getByRole('button', { name: 'Issue' }));
    http.expectOne('/api/v1/statements/1/issue').flush(...conflict('MONTH_NOT_ENDED'));
    http.expectNone('/api/v1/statements/2/issue');
    expect(await screen.findByRole('alert')).toBeTruthy();
  });

  it('month not ended shows the alert', async () => {
    const { http } = await setup([DRAFT]);
    await userEvent.click(screen.getByRole('button', { name: 'Issue bill for Asha' }));
    await userEvent.click(screen.getByRole('button', { name: 'Issue' }));
    http.expectOne('/api/v1/statements/1/issue').flush(...conflict('MONTH_NOT_ENDED'));
    expect((await screen.findByRole('alert')).textContent).toContain(
      'Bills can be issued after the month ends.',
    );
  });

  it('download opens the presigned url', async () => {
    const open = vi.spyOn(window, 'open').mockReturnValue(null);
    const { http } = await setup([STATEMENT]);
    await userEvent.click(screen.getByRole('button', { name: 'Download PDF for Asha' }));
    http.expectOne('/api/v1/statements/1/pdf').flush({ url: 'https://s3.example/bill.pdf' });
    expect(open).toHaveBeenCalledWith('https://s3.example/bill.pdf', '_blank', 'noopener');
    expect((await screen.findByRole('link', { name: 'Open PDF' })).getAttribute('href')).toBe(
      'https://s3.example/bill.pdf',
    );
  });

  it('share uses the share sheet with the PDF on phones', async () => {
    const share = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal('navigator', { ...navigator, canShare: () => true, share });
    const { http } = await setup([STATEMENT]);
    await userEvent.click(screen.getByRole('button', { name: 'Share bill for Asha on WhatsApp' }));
    const req = http.expectOne('/api/v1/statements/1/pdf/file');
    expect(req.request.responseType).toBe('blob');
    req.flush(new Blob(['%PDF'], { type: 'application/pdf' }));
    await vi.waitFor(() => expect(share).toHaveBeenCalled());
    const { files, text } = share.mock.calls[0][0];
    expect(files).toHaveLength(1);
    expect(files[0].type).toBe('application/pdf');
    expect(files[0].name).toBe('daily-loaf-bill-2026-10-7.pdf');
    expect(text).toContain('October 2026');
    expect(text).toContain('8,50 €');
  });

  it('a second tap is asked for when the browser wants one, and uses the saved file', async () => {
    const share = vi
      .fn()
      .mockRejectedValueOnce(Object.assign(new Error('x'), { name: 'NotAllowedError' }))
      .mockResolvedValueOnce(undefined);
    vi.stubGlobal('navigator', { ...navigator, canShare: () => true, share });
    const { http } = await setup([STATEMENT]);
    const button = screen.getByRole('button', { name: 'Share bill for Asha on WhatsApp' });
    await userEvent.click(button);
    http.expectOne('/api/v1/statements/1/pdf/file').flush(new Blob(['%PDF']));
    expect(await screen.findByText('Ready: tap again')).toBeTruthy();
    await userEvent.click(button);
    http.expectNone('/api/v1/statements/1/pdf/file'); // no second download
    await vi.waitFor(() => expect(share).toHaveBeenCalledTimes(2));
    expect(await screen.findByText('Share on WhatsApp')).toBeTruthy();
  });

  it('share falls back to wa.me on desktop', async () => {
    vi.stubGlobal('navigator', { ...navigator, canShare: undefined });
    const open = vi.spyOn(window, 'open').mockReturnValue(null);
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:bill');
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
    const { http } = await setup([STATEMENT]);
    await userEvent.click(screen.getByRole('button', { name: 'Share bill for Asha on WhatsApp' }));
    http.expectOne('/api/v1/statements/1/pdf/file').flush(new Blob(['%PDF']));
    await vi.waitFor(() => expect(open).toHaveBeenCalled());
    const [url, target, features] = open.mock.calls[0];
    expect(String(url)).toMatch(/^https:\/\/wa\.me\/491511234567\?text=/);
    expect([target, features]).toEqual(['_blank', 'noopener']);
    expect(
      await screen.findByText(/PDF downloaded\. Attach it in the WhatsApp chat\./),
    ).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Open WhatsApp chat' })).toBeTruthy();
  });

  it('a cancelled share shows no error', async () => {
    const share = vi.fn().mockRejectedValue(Object.assign(new Error('x'), { name: 'AbortError' }));
    vi.stubGlobal('navigator', { ...navigator, canShare: () => true, share });
    const { http } = await setup([STATEMENT]);
    await userEvent.click(screen.getByRole('button', { name: 'Share bill for Asha on WhatsApp' }));
    http.expectOne('/api/v1/statements/1/pdf/file').flush(new Blob(['%PDF']));
    await vi.waitFor(() => expect(share).toHaveBeenCalled());
    expect(await screen.findByText('Share on WhatsApp')).toBeTruthy();
    expect(screen.queryByRole('alert')).toBeNull();
  });
});
