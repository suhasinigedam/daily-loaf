import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { DEBOUNCE_MS, Search } from './search';
import { EMPTY_RESULT, SearchHit, SearchResult } from './search.model';

const API = '/api/v1/search';

const ORDER_HIT: SearchHit = {
  kind: 'order',
  id: 12,
  title: 'Order #12 · Asha',
  subtitle: '20× Mini pav, 10× Roti',
  delivery_date: '2026-11-05',
  status: 'delivered',
  total_cents: 1350,
  highlight: null,
};
const CUSTOMER_HIT: SearchHit = {
  kind: 'customer',
  id: 7,
  title: 'Asha',
  subtitle: '0151 1234567',
  delivery_date: null,
  status: null,
  total_cents: null,
  highlight: null,
};
const RESULT: SearchResult = {
  total: 3,
  hits: [CUSTOMER_HIT, ORDER_HIT, { ...ORDER_HIT, id: 13, title: 'Order #13 · Asha' }],
  facets: {
    kind: { customer: 1, order: 2 },
    status: { delivered: 2 },
    month: { '2026-11': 1, '2026-10': 1 },
  },
  product_totals: [
    { product_code: 'MINI_PAV', product_name: 'Mini pav', quantity: 30 },
    { product_code: 'ROTI', product_name: 'Roti', quantity: 10 },
  ],
};

async function setup(url = '/search') {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([{ path: 'search', component: Search }]),
    ],
  });
  const harness = await RouterTestingHarness.create(url);
  const http = TestBed.inject(HttpTestingController);
  const router = TestBed.inject(Router);
  /** Answer the one open search and update the screen. */
  const respond = async (body: SearchResult, opts?: { status: number; statusText: string }) => {
    const req = http.expectOne((r) => r.url === API);
    req.flush(body, opts);
    harness.detectChanges();
    await harness.fixture.whenStable();
    return req.request;
  };
  const query = () => new URL(router.url, 'http://x').searchParams;
  return { harness, http, router, respond, query };
}

describe('Search page', () => {
  afterEach(() => {
    vi.useRealTimers();
    TestBed.inject(HttpTestingController).verify();
  });

  it('typing updates the URL after 300 ms, once', async () => {
    const { harness, http, router, respond, query } = await setup();
    await respond(RESULT);
    const navigate = vi.spyOn(router, 'navigate');
    vi.useFakeTimers();

    const box = screen.getByRole('searchbox', { name: 'Search customers and orders' });
    for (const text of ['a', 'as', 'ash', 'asha '])
      fireEvent.input(box, { target: { value: text } });
    vi.advanceTimersByTime(DEBOUNCE_MS - 1);
    expect(navigate).not.toHaveBeenCalled();
    vi.advanceTimersByTime(1);
    expect(navigate).toHaveBeenCalledTimes(1);
    expect(navigate.mock.calls[0][1]).toMatchObject({
      queryParams: { q: 'asha' },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });

    vi.useRealTimers();
    await harness.fixture.whenStable();
    expect(query().get('q')).toBe('asha');
    const req = http.expectOne((r) => r.url === API);
    expect(req.request.params.get('q')).toBe('asha');
    req.flush(RESULT);
  });

  it('loading with query params searches once, with exactly those filters', async () => {
    const { respond } = await setup('/search?q=asha&kind=order&status=bogus&month=2026-13');
    const req = await respond(RESULT);
    // Invalid values from a hand-edited link are dropped instead of failing the search.
    expect(req.params.keys().sort()).toEqual(['kind', 'q']);
    expect(req.params.get('q')).toBe('asha');
    expect(req.params.get('kind')).toBe('order');
    expect((screen.getByRole('searchbox') as HTMLInputElement).value).toBe('asha');
  });

  it('facet chips show counts and toggle filters', async () => {
    const { harness, http, respond, query } = await setup('/search?q=asha');
    await respond(RESULT);
    const type = within(screen.getByRole('group', { name: 'Type' }));
    const chipText = (el: HTMLElement) => el.textContent?.replace(/\s+/g, ' ').trim();
    expect(type.getAllByRole('button').map(chipText)).toEqual(['Customers 1', 'Orders 2']);
    expect(
      within(screen.getByRole('group', { name: 'Month' }))
        .getAllByRole('button')
        .map(chipText),
    ).toEqual(['November 2026 1', 'October 2026 1']);

    await userEvent.click(type.getByRole('button', { name: /Orders/ }));
    await harness.fixture.whenStable();
    expect(query().get('kind')).toBe('order');
    expect(query().get('q')).toBe('asha'); // the text is kept
    await respond({ ...RESULT, facets: { ...RESULT.facets, kind: { order: 2 } } });

    const orders = within(screen.getByRole('group', { name: 'Type' })).getByRole('button', {
      name: /Orders/,
    });
    expect(orders.getAttribute('aria-pressed')).toBe('true');
    await userEvent.click(orders);
    await harness.fixture.whenStable();
    expect(query().has('kind')).toBe(false);
    http.expectOne((r) => r.url === API).flush(RESULT);
  });

  it('a selected filter stays visible even when nothing matches it', async () => {
    const { respond } = await setup('/search?status=cancelled');
    await respond(EMPTY_RESULT);
    const chip = within(screen.getByRole('group', { name: 'Status' })).getByRole('button');
    expect(chip.textContent?.replace(/\s+/g, ' ').trim()).toBe('Cancelled 0');
    expect(chip.getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByText('No matches. Try fewer words or remove a filter.')).toBeTruthy();
  });

  it('clear filters keeps the search text', async () => {
    const { harness, http, respond, query } = await setup(
      '/search?q=asha&kind=order&month=2026-11',
    );
    await respond(RESULT);
    await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
    await harness.fixture.whenStable();
    expect([...query().keys()]).toEqual(['q']);
    http.expectOne((r) => r.url === API).flush(RESULT);
  });

  it('product totals table', async () => {
    const { respond } = await setup();
    await respond(RESULT);
    const table = within(screen.getByRole('region', { name: 'Product totals' }));
    const rows = table.getAllByRole('row').slice(1);
    expect(
      rows.map((r) =>
        within(r)
          .getAllByRole('cell')
          .map((c) => c.textContent?.trim()),
      ),
    ).toEqual([
      ['Mini pav', '30'],
      ['Roti', '10'],
    ]);
  });

  it('results link to the order, and a customer to their orders', async () => {
    const { respond } = await setup();
    await respond(RESULT);
    const results = within(screen.getByRole('list', { name: 'Results' }));
    const order = results.getByRole('link', { name: /Order #12/ });
    expect(order.getAttribute('href')).toBe('/orders/12');
    expect(order.textContent).toContain('05.11.2026');
    expect(order.textContent).toContain('20× Mini pav, 10× Roti');
    expect(order.textContent).toContain('Delivered');
    const customer = results.getByRole('link', { name: /Asha.*Customer/ });
    expect(customer.getAttribute('href')).toBe('/search?q=Asha&kind=order');
    expect(screen.getByText('3 matches')).toBeTruthy();
    expect(screen.queryByText(/Showing/)).toBeNull();
  });

  it('says when only some matches are shown', async () => {
    const { respond } = await setup();
    await respond({ ...RESULT, total: 57 });
    expect(screen.getByText(/Showing 3 of 57 matches/)).toBeTruthy();
  });

  it('highlight cannot inject script', async () => {
    const { harness, respond } = await setup('/search?q=asha');
    await respond({
      ...RESULT,
      hits: [{ ...CUSTOMER_HIT, highlight: '<em>Asha</em><img src=x onerror=alert(1)>' }],
    });
    const el = harness.routeNativeElement!;
    expect(el.querySelector('em')?.textContent).toBe('Asha');
    expect(el.querySelector('[onerror]')).toBeNull();
    expect(el.innerHTML).not.toContain('onerror');
  });

  it('search error shows empty state, page keeps working', async () => {
    const { harness, http, respond, router } = await setup('/search?q=asha');
    await respond(EMPTY_RESULT, { status: 500, statusText: 'Server Error' });
    expect(screen.getByText('No matches. Try fewer words or remove a filter.')).toBeTruthy();
    expect(screen.getByRole('alert')).toBeTruthy();

    await router.navigateByUrl('/search?q=ravi');
    harness.detectChanges();
    const req = http.expectOne((r) => r.url === API);
    expect(req.request.params.get('q')).toBe('ravi');
    req.flush(RESULT);
    harness.detectChanges();
    expect(screen.queryByRole('alert')).toBeNull();
    expect(screen.getByRole('link', { name: /Order #12/ })).toBeTruthy();
  });

  it('Back to an earlier URL puts its text back in the box', async () => {
    const { harness, http, respond, router } = await setup('/search?q=asha');
    await respond(RESULT);
    await router.navigateByUrl('/search?q=ravi');
    harness.detectChanges();
    http.expectOne((r) => r.url === API).flush(RESULT);
    harness.detectChanges();
    expect((screen.getByRole('searchbox') as HTMLInputElement).value).toBe('ravi');
  });
});
