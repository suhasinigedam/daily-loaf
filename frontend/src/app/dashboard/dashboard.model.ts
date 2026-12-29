import { OrderStatus } from '../orders/order.model';

/** GET /dashboard: everything the morning screen needs, in one response. */
export interface Dashboard {
  /** Today in Berlin, "YYYY-MM-DD" */
  date: string;
  /** Today's orders per status; every status is present. */
  orders_by_status: Record<OrderStatus, number>;
  /** What still has to be baked today, in menu order. */
  baking_totals: { product_code: string; product_name: string; quantity: number }[];
  /** Everything customers owe; credits don't reduce it. */
  outstanding_cents: number;
}
