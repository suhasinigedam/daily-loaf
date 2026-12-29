import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';
import { Dashboard, REFRESH_MS } from './dashboard';
import { Dashboard as DashboardData } from './dashboard.model';

const URL = '/api/v1/dashboard';
const DATA: DashboardData = {
  date: '2026-11-05',
  orders_by_status: { pending: 1, confirmed: 2, in_prep: 0, delivered: 3, cancelled: 0 },
  baking_totals: [
    { product_code: 'MINI_PAV', product_name: 'Mini pav', quantity: 30 },
    { product_code: 'ROTI', product_name: 'Roti', quantity: 5 },
  ],
  outstanding_cents: 600,
};

async function setup() {
  vi.useFakeTimers();
  const view = await render(Dashboard, {
    providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  const http = TestBed.inject(HttpTestingController);
  /** Run due timers, answer the request, and update the screen. */
  const respond = (body: DashboardData | null, opts?: { status: number; statusText: string }) => {
    vi.advanceTimersByTime(0);
    http.expectOne(URL).flush(body, opts);
    view.fixture.detectChanges();
  };
  return { http, view, respond };
}

function setHidden(hidden: boolean) {
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => hidden });
}

describe('Dashboard page', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    vi.useRealTimers();
    setHidden(false);
  });

  it('shows bake list and outstanding', async () => {
    const { respond } = await setup();
    respond(DATA);
    const heading = screen.getByRole('heading', { level: 1 }).textContent?.replace(/\s+/g, ' ');
    expect(heading?.trim()).toBe('Today · 05.11.2026');
    const bake = within(screen.getByRole('region', { name: 'To bake' }));
    const rows = bake
      .getAllByRole('listitem')
      .map((li) => [...li.querySelectorAll('span')].map((span) => span.textContent?.trim()));
    expect(rows).toEqual([
      ['Mini pav', '30'],
      ['Roti', '5'],
    ]);
    expect(screen.getByRole('region', { name: 'Outstanding' }).textContent).toContain('6,00 €');
    expect(screen.getByRole('link', { name: 'New order' }).getAttribute('href')).toBe(
      '/orders/new',
    );
  });

  it('status chip links to filtered orders', async () => {
    const { respond } = await setup();
    respond(DATA);
    const chip = screen.getByRole('link', { name: 'Pending 1' });
    expect(chip.getAttribute('href')).toBe('/orders?status=pending&date=2026-11-05');
    expect(screen.getByRole('link', { name: 'In prep 0' })).toBeTruthy();
  });

  it('says when there is nothing to bake', async () => {
    const { respond } = await setup();
    respond({ ...DATA, baking_totals: [] });
    expect(screen.getByText('Nothing to bake today')).toBeTruthy();
  });

  it('refreshes every minute', async () => {
    const { http, view, respond } = await setup();
    respond(DATA);
    vi.advanceTimersByTime(REFRESH_MS - 1);
    http.expectNone(URL);
    vi.advanceTimersByTime(1);
    http.expectOne(URL).flush({ ...DATA, outstanding_cents: 900 });
    view.fixture.detectChanges();
    expect(screen.getByRole('region', { name: 'Outstanding' }).textContent).toContain('9,00 €');
  });

  it('refreshes when the tab becomes visible, not while hidden', async () => {
    const { http, respond } = await setup();
    respond(DATA);
    setHidden(true);
    document.dispatchEvent(new Event('visibilitychange'));
    vi.advanceTimersByTime(REFRESH_MS);
    http.expectNone(URL);
    setHidden(false);
    document.dispatchEvent(new Event('visibilitychange'));
    http.expectOne(URL).flush(DATA);
  });

  it('a failed refresh keeps the last figures', async () => {
    const { http, view, respond } = await setup();
    respond(DATA);
    vi.advanceTimersByTime(REFRESH_MS);
    http.expectOne(URL).flush(null, { status: 0, statusText: 'Unknown Error' });
    view.fixture.detectChanges();
    expect(screen.getByRole('alert').textContent).toContain('Could not reach the server');
    expect(screen.getByRole('region', { name: 'Outstanding' }).textContent).toContain('6,00 €');
    // The next successful refresh clears the warning.
    vi.advanceTimersByTime(REFRESH_MS);
    http.expectOne(URL).flush(DATA);
    view.fixture.detectChanges();
    expect(screen.queryByRole('alert')).toBeNull();
  });
});
