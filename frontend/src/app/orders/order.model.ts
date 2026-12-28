/** An order's life cycle: pending → confirmed → in_prep → delivered, or cancelled. */
export type OrderStatus = 'pending' | 'confirmed' | 'in_prep' | 'delivered' | 'cancelled';
export type OrderSource = 'whatsapp' | 'phone' | 'other';

export interface OrderItem {
  product_id: number;
  product_code: string;
  product_name: string;
  quantity: number;
  /** The price copied into the order when it was taken. Later price changes don't touch it. */
  unit_price_cents: number;
  line_total_cents: number;
}

/** An order as the API returns it. */
export interface Order {
  id: number;
  customer_id: number;
  customer_name: string;
  /** "YYYY-MM-DD" */
  delivery_date: string;
  source: OrderSource;
  status: OrderStatus;
  notes: string | null;
  items: OrderItem[];
  total_cents: number;
  created_at: string;
  created_by: string;
}

/** Sent to create an order, or to replace one (PUT). */
export interface OrderIn {
  customer_id: number;
  delivery_date: string;
  source: OrderSource;
  notes: string | null;
  items: { product_id: number; quantity: number }[];
}

export interface OrderFilter {
  dateFrom?: string;
  dateTo?: string;
  status?: OrderStatus[];
  customerId?: number;
}
