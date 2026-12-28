import { Order, OrderStatus } from './order.model';

/** The one button that moves an order forward. Delivered and cancelled have none. */
export const NEXT_ACTION: Partial<Record<OrderStatus, { label: string; target: OrderStatus }>> = {
  pending: { label: 'Confirm', target: 'confirmed' },
  confirmed: { label: 'Start prep', target: 'in_prep' },
  in_prep: { label: 'Mark delivered', target: 'delivered' },
};

export const STATUS_LABEL: Record<OrderStatus, string> = {
  pending: 'Pending',
  confirmed: 'Confirmed',
  in_prep: 'In prep',
  delivered: 'Delivered',
  cancelled: 'Cancelled',
};

export const ALL_STATUSES: OrderStatus[] = [
  'pending',
  'confirmed',
  'in_prep',
  'delivered',
  'cancelled',
];

/** Tailwind classes for the status chip. */
export const STATUS_CLASS: Record<OrderStatus, string> = {
  pending: 'bg-yellow-100 text-yellow-900',
  confirmed: 'bg-blue-100 text-blue-900',
  in_prep: 'bg-orange-100 text-orange-900',
  delivered: 'bg-green-100 text-green-900',
  cancelled: 'bg-gray-200 text-gray-700',
};

/** Same rule as the backend: items can change only before prep starts. */
export function isEditable(status: OrderStatus): boolean {
  return status === 'pending' || status === 'confirmed';
}

export function canCancel(status: OrderStatus): boolean {
  return status !== 'delivered' && status !== 'cancelled';
}

/** "20× Mini pav, 10× Medium pav" */
export function itemSummary(order: Order): string {
  return order.items.map((i) => `${i.quantity}× ${i.product_name}`).join(', ');
}
