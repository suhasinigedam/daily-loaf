import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { Product } from '../products/product.model';
import { Order } from './order.model';
import { OrderForm } from './order-form';

const PRODUCTS: Product[] = [
  { id: 1, code: 'MINI_PAV', name: 'Mini pav', sort_order: 1, price_cents: 40 },
  { id: 2, code: 'MEDIUM_PAV', name: 'Medium pav', sort_order: 2, price_cents: 55 },
  { id: 5, code: 'ROTI', name: 'Roti', sort_order: 5, price_cents: 100 },
];
const CUSTOMERS = [{ id: 7, name: 'Asha Patil', phone: null, is_active: true }];

const productsReq =
  (on: string) => (r: { url: string; params: { get(k: string): string | null } }) =>
    r.url === '/api/v1/products' && r.params.get('on') === on;

async function setup(products: Product[] = PRODUCTS, inputs: Record<string, unknown> = {}) {
  const saved = vi.fn();
  await render(OrderForm, {
    inputs: { initialDate: '2026-11-05', customerId: 7, ...inputs },
    on: { saved },
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });
  const http = TestBed.inject(HttpTestingController);
  http.expectOne((r) => r.url === '/api/v1/customers').flush({ items: CUSTOMERS, total: 1 });
  http.expectOne(productsReq('2026-11-05')).flush(products);
  await screen.findByText('Mini pav');
  return { http, saved };
}

async function setQty(name: string, qty: number) {
  const input = screen.getByLabelText(name);
  await userEvent.clear(input);
  await userEvent.type(input, String(qty));
}

describe('OrderForm', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('shows a live total from the steppers', async () => {
    await setup();
    await setQty('Mini pav', 20);
    await setQty('Medium pav', 10);
    expect(screen.getByTestId('order-total').textContent).toContain('13,50 €');
  });

  it('blocks saving an order with no items', async () => {
    const { http } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByText('Add at least one item')).toBeTruthy();
    http.expectNone((r) => r.url === '/api/v1/orders');
  });

  it('sends only items above 0, in product order, then emits the saved order', async () => {
    const { http, saved } = await setup();
    await setQty('Roti', 2);
    await setQty('Mini pav', 20);
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));

    const req = http.expectOne('/api/v1/orders');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      customer_id: 7,
      delivery_date: '2026-11-05',
      source: 'whatsapp',
      notes: null,
      items: [
        { product_id: 1, quantity: 20 },
        { product_id: 5, quantity: 2 },
      ],
    });
    req.flush({ id: 1 });
    expect(saved).toHaveBeenCalledWith({ id: 1 });
  });

  it('shows a server field error under the right product', async () => {
    const { http } = await setup();
    await setQty('Mini pav', 3);
    await setQty('Medium pav', 5);
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    // Sent [Mini, Medium], so items.1 is Medium pav, not the second product on screen by chance.
    http
      .expectOne('/api/v1/orders')
      .flush(
        { error: { code: 'VALIDATION_ERROR', message: 'Too many', field: 'items.1.quantity' } },
        { status: 422, statusText: 'Unprocessable' },
      );
    const medium = document.querySelector('[data-product="MEDIUM_PAV"]') as HTMLElement;
    expect(await within(medium).findByText('Too many')).toBeTruthy();
    const mini = document.querySelector('[data-product="MINI_PAV"]') as HTMLElement;
    expect(within(mini).queryByText('Too many')).toBeNull();
  });

  it('a product without a price on that date disables Save once ordered', async () => {
    await setup([PRODUCTS[0], { ...PRODUCTS[2], price_cents: null }]);
    expect(screen.getByText('No price for this date')).toBeTruthy();
    const save = screen.getByRole('button', { name: 'Save' }) as HTMLButtonElement;
    expect(save.disabled).toBe(false);
    await setQty('Roti', 1);
    expect(save.disabled).toBe(true);
  });

  it('changing the date reloads prices and cancels the older request', async () => {
    const { http } = await setup();
    await setQty('Mini pav', 10);
    const date = screen.getByLabelText('Delivery date');
    fireEvent.input(date, { target: { value: '2026-11-20' } });
    const first = http.expectOne(productsReq('2026-11-20'));
    fireEvent.input(date, { target: { value: '2026-11-21' } });
    expect(first.cancelled).toBe(true);
    http.expectOne(productsReq('2026-11-21')).flush([{ ...PRODUCTS[0], price_cents: 45 }]);
    // The quantity stays; the total uses the new price.
    expect(
      await screen.findByText('4,50 €', { selector: '[data-testid="order-total"]' }),
    ).toBeTruthy();
  });

  it('edit mode fills the form and sends PUT', async () => {
    const order: Order = {
      id: 9,
      customer_id: 7,
      customer_name: 'Asha Patil',
      delivery_date: '2026-11-05',
      source: 'phone',
      status: 'confirmed',
      notes: 'Ring twice',
      items: [
        {
          product_id: 2,
          product_code: 'MEDIUM_PAV',
          product_name: 'Medium pav',
          quantity: 4,
          unit_price_cents: 55,
          line_total_cents: 220,
        },
      ],
      total_cents: 220,
      created_at: '',
      created_by: '',
    };
    const { http } = await setup(PRODUCTS, { initial: order, customerId: null, initialDate: null });
    expect((screen.getByLabelText('Medium pav') as HTMLInputElement).value).toBe('4');
    expect(screen.getByTestId('order-total').textContent).toContain('2,20 €');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    const req = http.expectOne('/api/v1/orders/9');
    expect(req.request.method).toBe('PUT');
    expect(req.request.body.source).toBe('phone');
    expect(req.request.body.notes).toBe('Ring twice');
    req.flush(order);
  });
});
