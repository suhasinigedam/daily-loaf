/** A customer as the API returns it. */
export interface Customer {
    id: number,
    name: string,
    phone: string | null,
    address: string | null,
    notes: string | null,
    is_active: boolean,
}

export interface CustomerInput {
    name: string,
    phone: string | null,
    address: string | null,
    notes: string | null,
}