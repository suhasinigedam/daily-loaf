import { Statement } from './statement.model';

/** A sample issued bill for tests. */
export const STATEMENT: Statement = {
  id: 1,
  customer_id: 7,
  customer_name: 'Asha',
  customer_phone: '0151 1234567',
  month: '2026-10',
  invoice_number: '2026-10-7',
  opening_cents: 0,
  orders_cents: 1350,
  payments_cents: 500,
  adjustments_cents: 0,
  closing_cents: 850,
  status: 'issued',
  issued_at: '2026-11-01T00:30:00Z',
  has_pdf: true,
};
