/** A customer as the API returns it. */
export interface Customer {
  id: number;
  name: string;
  phone: string | null;
  address: string | null;
  notes: string | null;
  is_active: boolean;
  anonymised_at: string | null;
  created_at: string;
  created_by: string;
}

/** One page of a list from the API. */
export interface Page<T> {
  items: T[];
  total: number;
}

export interface CustomerInput {
  name: string;
  phone: string | null;
  address: string | null;
  notes: string | null;
}
