export interface NavItem {
  label: string;
  path: string;
}

/** The bottom tabs on a phone: what is used every day. */
export const PRIMARY: NavItem[] = [
  { label: 'Dashboard', path: '/' },
  { label: 'Orders', path: '/orders' },
  { label: 'Customers', path: '/customers' },
];

/** Behind "More" on a phone. Search joins in FE-11. */
export const MORE: NavItem[] = [
  { label: 'Payments', path: '/payments' },
  { label: 'Bills', path: '/bills' },
  { label: 'Products', path: '/products' },
];
