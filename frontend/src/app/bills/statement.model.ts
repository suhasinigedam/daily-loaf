/** One customer's bill for one month, as the API returns it. */
export interface Statement {
  id: number;
  customer_id: number;
  customer_name: string;
  customer_phone: string | null;
  /** "YYYY-MM" */
  month: string;
  /** "YYYY-MM-<customer_id>" */
  invoice_number: string;
  opening_cents: number;
  orders_cents: number;
  payments_cents: number;
  adjustments_cents: number;
  /** What the customer owes; negative is a credit. */
  closing_cents: number;
  status: 'draft' | 'issued';
  issued_at: string | null;
  has_pdf: boolean;
}
