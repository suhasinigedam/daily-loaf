import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'login',
    loadComponent: () => import('./login/login').then((m) => m.Login),
  },
  {
    path: 'welcome',
    loadComponent: () => import('./welcome/welcome').then((m) => m.Welcome),
  },
  { path: '', pathMatch: 'full', redirectTo: 'login' },
  {
    path: 'dashboard',
    loadComponent: () => import('./dashboard/dashboard').then((m) => m.Dashboard),
  },
  {
    path: 'customers',
    loadComponent: () => import('./customers/customers').then((m) => m.Customers),
  },
  {
    path: 'customers/new',
    loadComponent: () => import('./customers/customer-form').then((m) => m.CustomerForm),
  },
  {
    path: 'orders',
    loadComponent: () => import('./orders/orders').then((m) => m.Orders),
  },
  {
    path: 'orders/new',
    loadComponent: () => import('./orders/new-order').then((m) => m.NewOrder),
  },
  {
    path: 'orders/:id',
    loadComponent: () => import('./orders/order-detail').then((m) => m.OrderDetail),
  },
  {
    path: 'payments',
    loadComponent: () => import('./payments/payments').then((m) => m.Payments),
  },
  {
    path: 'bills',
    loadComponent: () => import('./bills/bills').then((m) => m.Bills),
  },
  {
    path: 'products',
    loadComponent: () => import('./products/products').then((m) => m.Products),
  },
];
