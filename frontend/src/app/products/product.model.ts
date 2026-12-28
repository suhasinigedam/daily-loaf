/** A product as GET /api/v1/products returns it: the price is the one on the requested date. */
export interface Product {
  id: number;
  code: string;
  name: string;
  sort_order: number;
  /** Null when no price has started yet on that date. */
  price_cents: number | null;
}

/** One price in a product's history. */
export interface Rate {
  id: number;
  price_cents: number;
  /** "YYYY-MM-DD": the first day this price applies. */
  effective_from: string;
}

/** Sent to POST /api/v1/rates to set a new price from a date. */
export interface RateInput {
  product_id: number;
  price_cents: number;
  effective_from: string;
}
