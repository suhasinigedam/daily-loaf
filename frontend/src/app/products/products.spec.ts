import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { Product } from './product.model';
import { Products } from './products';

const PRODUCTS: Product[] = [
  { id: 1, code: 'MINI_PAV', name: 'Mini pav', sort_order: 1, price_cents: 40 },
  { id: 2, code: 'ROTI', name: 'Roti', sort_order: 2, price_cents: null },
];

async function setup() {
  await render(Products, {
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });
  const http = TestBed.inject(HttpTestingController);
  http.expectOne('/api/v1/products').flush(PRODUCTS);
  return { http };
}

async function openForm(http: HttpTestingController) {
  await userEvent.click(await screen.findByRole('button', { name: 'New price for Mini pav' }));
  http
    .expectOne('/api/v1/products/1/rates')
    .flush([{ id: 1, price_cents: 40, effective_from: '2026-01-01' }]);
}

describe('Products page', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('shows prices in German euro format, and a dash when there is no price', async () => {
    await setup();
    expect(await screen.findByText('0,40 €')).toBeTruthy();
    expect(screen.getByText('–')).toBeTruthy();
  });

  it('sends a new price from a date as cents, then reloads the list', async () => {
    const { http } = await setup();
    await openForm(http);
    expect(await screen.findByText('0,40 € from 01.01.2026')).toBeTruthy();

    const price = screen.getByLabelText('New price (€)');
    await userEvent.clear(price);
    await userEvent.type(price, '0,45');
    const from = screen.getByLabelText('Starts on');
    await userEvent.clear(from);
    await userEvent.type(from, '2026-11-10');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));

    const req = http.expectOne('/api/v1/rates');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      product_id: 1,
      price_cents: 45,
      effective_from: '2026-11-10',
    });
    req.flush({ id: 9, price_cents: 45, effective_from: '2026-11-10' });
    http.expectOne('/api/v1/products').flush(PRODUCTS);

    expect(await screen.findByText('Saved. Mini pav: 0,45 € from 10.11.2026')).toBeTruthy();
  });

  it('does not call the API for an invalid price', async () => {
    const { http } = await setup();
    await openForm(http);
    const price = screen.getByLabelText('New price (€)');
    await userEvent.clear(price);
    await userEvent.type(price, 'abc');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(await screen.findByText('Enter a price above 0, e.g. 0,45')).toBeTruthy();
    http.expectNone('/api/v1/rates');
  });

  it('explains a duplicate start date', async () => {
    const { http } = await setup();
    await openForm(http);
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));

    http
      .expectOne('/api/v1/rates')
      .flush(
        { error: { code: 'RATE_EXISTS', message: 'x', field: 'effective_from' } },
        { status: 409, statusText: 'Conflict' },
      );
    expect(
      await screen.findByText('A price already starts on this date. Pick another date.'),
    ).toBeTruthy();
  });
});
