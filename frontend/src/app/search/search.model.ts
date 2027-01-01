import { OrderStatus } from '../orders/order.model';

export type DocKind = 'customer' | 'order';

/** What the search page asks for. Every field comes from the URL. */
export interface SearchParams {
  q?: string;
  kind?: DocKind;
  status?: OrderStatus;
  /** "YYYY-MM" */
  month?: string;
}

export interface SearchHit {
  kind: DocKind;
  id: number;
  title: string;
  subtitle: string | null;
  delivery_date: string | null;
  status: OrderStatus | null;
  total_cents: number | null;
  /** Escaped by the backend; only <em> marks the matching words. Postgres search has none. */
  highlight: string | null;
}

export interface ProductTotal {
  product_code: string;
  product_name: string;
  quantity: number;
}

export interface Facets {
  kind: Record<string, number>;
  status: Record<string, number>;
  month: Record<string, number>;
}

export interface SearchResult {
  total: number;
  hits: SearchHit[];
  facets: Facets;
  product_totals: ProductTotal[];
}

export const EMPTY_RESULT: SearchResult = {
  total: 0,
  hits: [],
  facets: { kind: {}, status: {}, month: {} },
  product_totals: [],
};
