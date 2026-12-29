export type PaymentMethod = 'cash' | 'bank_transfer' | 'other';

/** A payment as the API returns it. */
export interface Payment {
  id: number;
  customer_id: number;
  customer_name: string;
  amount_cents: number;
  /** "YYYY-MM-DD", a Berlin date */
  paid_on: string;
  method: PaymentMethod;
  note: string | null;
  created_by: string;
}

export interface PaymentIn {
  customer_id: number;
  amount_cents: number;
  paid_on: string;
  method: PaymentMethod;
  note: string | null;
}

export const METHOD_LABEL: Record<PaymentMethod, string> = {
  cash: 'Cash',
  bank_transfer: 'Bank transfer',
  other: 'Other',
};
