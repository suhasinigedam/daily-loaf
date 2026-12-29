import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { STATEMENT } from '../bills/testing';
import { Customer } from '../customers/customer.model';
import { Statement } from '../bills/statement.model';
import { currentMonth, todayBerlin } from '../shared/dates';
import { Payment } from './payment.model';
import { Payments } from './payments';

const MONTH = currentMonth();
const customer = (id: number, name: string, extra: Partial<Customer> = {}): Customer => ({
  id,
  name,
  phone: null,
  address: null,
  notes: null,
  is_active: true,
  anonymised_at: null,
  created_at: '2026-11-01T00:00:00Z',
  created_by: 'admin',
  ...extra,
});
const CUSTOMERS = [customer(7, 'Asha'), customer(8, 'Ravi', { is_active: false })];
const PAYMENT: Payment = {
  id: 1,
  customer_id: 7,
  customer_name: 'Asha',
  amount_cents: 500,
  paid_on: `${MONTH}-01`,
  method: 'cash',
  note: null,
  created_by: 'admin',
};

const paymentsReq = (r: { url: string; method: string }) =>
  r.url === '/api/v1/payments' && r.method === 'GET';
const statementsReq = (r: { url: string }) => r.url === '/api/v1/statements';

async function setup(payments: Payment[] = [], statements: Statement[] = []) {
  await render(Payments, {
    providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  const http = TestBed.inject(HttpTestingController);
  http.expectOne((r) => r.url === '/api/v1/customers').flush({ items: CUSTOMERS, total: 2 });
  flushLists(http, payments, statements);
  // Wait until the customer lists are rendered (form and filter both list Asha).
  await screen.findAllByRole('option', { name: 'Asha' });
  return { http };
}

function flushLists(http: HttpTestingController, payments: Payment[], statements: Statement[]) {
  const p = http.expectOne(paymentsReq);
  expect(p.request.params.get('month')).toBe(MONTH);
  p.flush(payments);
  http.expectOne(statementsReq).flush(statements);
}

const form = () => within(screen.getByRole('region', { name: 'Record a payment' }));

describe('Payments page', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('records payment in cents', async () => {
    const { http } = await setup();
    await userEvent.selectOptions(form().getByLabelText('Customer'), 'Asha');
    await userEvent.type(form().getByLabelText('Amount (€)'), '8,50');
    await userEvent.click(form().getByLabelText('Bank transfer'));
    await userEvent.click(form().getByRole('button', { name: 'Record payment' }));

    const req = http.expectOne((r) => r.url === '/api/v1/payments' && r.method === 'POST');
    expect(req.request.body).toEqual({
      customer_id: 7,
      amount_cents: 850,
      paid_on: todayBerlin(),
      method: 'bank_transfer',
      note: null,
    });
    req.flush({ ...PAYMENT, id: 2, amount_cents: 850, method: 'bank_transfer' });

    // The refresh$ subject fetches both lists again.
    flushLists(http, [{ ...PAYMENT, id: 2, amount_cents: 850, method: 'bank_transfer' }], []);
    expect(await screen.findByRole('status')).toHaveProperty(
      'textContent',
      expect.stringContaining('Recorded 8,50 € from Asha.'),
    );
    expect(screen.getByText(/Bank transfer/, { selector: 'p' })).toBeTruthy();
    expect((form().getByLabelText('Amount (€)') as HTMLInputElement).value).toBe('');
  });

  it('future date error under field', async () => {
    const { http } = await setup();
    await userEvent.selectOptions(form().getByLabelText('Customer'), 'Asha');
    await userEvent.type(form().getByLabelText('Amount (€)'), '2');
    await userEvent.click(form().getByRole('button', { name: 'Record payment' }));
    http
      .expectOne((r) => r.method === 'POST')
      .flush(
        {
          error: {
            code: 'VALIDATION_ERROR',
            message: "Value error, A payment can't be in the future",
            field: 'paid_on',
          },
        },
        { status: 422, statusText: 'Unprocessable Entity' },
      );
    const date = form().getByLabelText('Paid on');
    expect(await screen.findByText("A payment can't be in the future")).toBeTruthy();
    expect(date.getAttribute('aria-describedby')).toBe('payment-date-error');
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('a billed month shows the lock message under the date', async () => {
    const { http } = await setup();
    await userEvent.selectOptions(form().getByLabelText('Customer'), 'Asha');
    await userEvent.type(form().getByLabelText('Amount (€)'), '2');
    await userEvent.click(form().getByRole('button', { name: 'Record payment' }));
    http
      .expectOne((r) => r.method === 'POST')
      .flush(
        {
          error: {
            code: 'PERIOD_LOCKED',
            message: '10/2026 is already billed for this customer',
            field: 'paid_on',
          },
        },
        { status: 409, statusText: 'Conflict' },
      );
    expect(await screen.findByText('10/2026 is already billed for this customer')).toBeTruthy();
  });

  it('checks the amount and customer before sending', async () => {
    await setup();
    await userEvent.type(form().getByLabelText('Amount (€)'), 'abc');
    await userEvent.click(form().getByRole('button', { name: 'Record payment' }));
    expect(screen.getByText('Choose a customer', { selector: 'p' })).toBeTruthy();
    expect(screen.getByText('Enter an amount like 8,50')).toBeTruthy();
    // verify() in afterEach proves nothing was posted.
  });

  it('monthly balances listed', async () => {
    await setup([], [{ ...STATEMENT, month: MONTH, closing_cents: 600, status: 'draft' }]);
    const table = await screen.findByRole('table');
    const row = within(table).getByRole('row', { name: /Asha/ });
    expect(within(row).getAllByRole('cell').at(-1)?.textContent?.trim()).toBe('6,00 €');
    expect(screen.getByRole('link', { name: 'Generate again on the Bills page' })).toBeTruthy();
  });

  it('says when no bills are generated', async () => {
    await setup([PAYMENT]);
    expect(await screen.findByText('No bills generated for this month yet.')).toBeTruthy();
    expect(screen.getByRole('heading', { name: /Payments in .* · 1 · 5,00 €/ })).toBeTruthy();
  });

  it('delete asks first, then refreshes', async () => {
    const { http } = await setup([PAYMENT]);
    await userEvent.click(
      screen.getByRole('button', { name: 'Delete payment of 5,00 € from Asha' }),
    );
    expect(screen.getByRole('dialog').textContent).toContain('Delete 5,00 € from Asha?');
    http.expectNone((r) => r.method === 'DELETE');
    await userEvent.click(
      within(screen.getByRole('dialog')).getByRole('button', { name: 'Delete' }),
    );
    http.expectOne('/api/v1/payments/1').flush(null, { status: 204, statusText: 'No Content' });
    flushLists(http, [], []);
    expect(await screen.findByText(/No payments in/)).toBeTruthy();
  });

  it('delete in a billed month shows why', async () => {
    const { http } = await setup([PAYMENT]);
    await userEvent.click(
      screen.getByRole('button', { name: 'Delete payment of 5,00 € from Asha' }),
    );
    await userEvent.click(
      within(screen.getByRole('dialog')).getByRole('button', { name: 'Delete' }),
    );
    http
      .expectOne('/api/v1/payments/1')
      .flush(
        { error: { code: 'PERIOD_LOCKED', message: 'x', field: 'paid_on' } },
        { status: 409, statusText: 'Conflict' },
      );
    expect((await screen.findByRole('alert')).textContent).toContain(
      'This month is already billed for this customer.',
    );
    expect(screen.getByText('Asha', { selector: 'p' })).toBeTruthy();
  });

  it('customer filter refetches both lists and preselects the form', async () => {
    const { http } = await setup();
    const filter = screen.getByLabelText('Customer', { selector: '#payments-customer' });
    await userEvent.selectOptions(filter, 'Ravi');
    const p = await vi.waitFor(() => http.expectOne(paymentsReq));
    expect(p.request.params.get('customer_id')).toBe('8');
    p.flush([]);
    expect(http.expectOne(statementsReq).request.params.get('customer_id')).toBe('8');
    expect(
      (form().getByLabelText('Customer') as HTMLSelectElement).selectedOptions[0].textContent,
    ).toContain('Ravi (inactive)');
  });
});
