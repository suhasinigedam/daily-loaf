import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { todayBerlin } from '../shared/dates';
import { Order } from './order.model';
import { Orders } from './orders';

const ORDER: Order = {
  id: 1,
  customer_id: 7,
  customer_name: 'Asha',
  delivery_date: todayBerlin(),
  source: 'whatsapp',
  status: 'pending',
  notes: null,
  items: [
    {
      product_id: 1,
      product_code: 'MINI_PAV',
      product_name: 'Mini pav',
      quantity: 20,
      unit_price_cents: 40,
      line_total_cents: 800,
    },
    {
      product_id: 2,
      product_code: 'MEDIUM_PAV',
      product_name: 'Medium pav',
      quantity: 10,
      unit_price_cents: 55,
      line_total_cents: 550,
    },
  ],
  total_cents: 1350,
  created_at: '',
  created_by: '',
};

const listReq = (r: { url: string }) => r.url === '/api/v1/orders';

async function setup(order: Order = ORDER) {
  await render(Orders, {
    providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  const http = TestBed.inject(HttpTestingController);
  const req = http.expectOne(listReq);
  expect(req.request.params.get('date_from')).toBe(todayBerlin());
  expect(req.request.params.get('date_to')).toBe(todayBerlin());
  req.flush({ items: [order], total: 1 });
  await screen.findByText('Asha');
  return { http };
}

describe('Orders page', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it("shows today's orders with an item summary and total", async () => {
    await setup();
    expect(screen.getByText('20× Mini pav, 10× Medium pav')).toBeTruthy();
    expect(screen.getAllByText('13,50 €').length).toBeGreaterThan(0);
    expect(screen.getByText('Pending', { selector: 'span' })).toBeTruthy();
  });

  it('next action advances the status', async () => {
    const { http } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Confirm: Asha' }));
    const req = http.expectOne('/api/v1/orders/1/status');
    expect(req.request.body).toEqual({ status: 'confirmed' });
    req.flush({ ...ORDER, status: 'confirmed' });
    expect(await screen.findByRole('button', { name: 'Start prep: Asha' })).toBeTruthy();
  });

  it('a locked month shows the reason', async () => {
    const { http } = await setup({ ...ORDER, status: 'in_prep' });
    await userEvent.click(screen.getByRole('button', { name: 'Mark delivered: Asha' }));
    http
      .expectOne('/api/v1/orders/1/status')
      .flush(
        { error: { code: 'PERIOD_LOCKED', message: 'x', field: 'status' } },
        { status: 409, statusText: 'Conflict' },
      );
    expect(
      await screen.findByText('Asha: This month is already billed for this customer.'),
    ).toBeTruthy();
  });

  it('cancel asks first', async () => {
    const { http } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Cancel order for Asha' }));
    expect(screen.getByRole('dialog')).toBeTruthy();
    http.expectNone('/api/v1/orders/1/status');
    await userEvent.click(screen.getByRole('button', { name: 'Cancel order' }));
    const req = http.expectOne('/api/v1/orders/1/status');
    expect(req.request.body).toEqual({ status: 'cancelled' });
    req.flush({ ...ORDER, status: 'cancelled' });
    expect(await screen.findByText('Cancelled', { selector: 'span' })).toBeTruthy();
  });

  it('status chips filter through the URL', async () => {
    const { http } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Pending' }));
    const req = await vi.waitFor(() => http.expectOne(listReq));
    expect(req.request.params.getAll('status')).toEqual(['pending']);
    req.flush({ items: [], total: 0 });
    expect(await screen.findByText('No orders for this day.')).toBeTruthy();
  });
});
