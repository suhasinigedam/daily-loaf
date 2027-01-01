import { Routes } from '@angular/router';
import { authGuard } from './auth/auth.guard';

export const routes: Routes = [
  {
    path: 'login',
    loadComponent: () => import('./login/login').then((m) => m.Login),
  },
  {
    // Every other page sits inside the shell and needs a signed-in user.
    path: '',
    loadComponent: () => import('./layout/shell').then((m) => m.Shell),
    canActivate: [authGuard],
    children: [
      {
        path: '',
        pathMatch: 'full',
        loadComponent: () => import('./dashboard/dashboard').then((m) => m.Dashboard),
      },
      // Old links: the dashboard is now the start page.
      { path: 'dashboard', redirectTo: '' },
      { path: 'welcome', redirectTo: '' },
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
        path: 'search',
        loadComponent: () => import('./search/search').then((m) => m.Search),
      },
      {
        path: 'products',
        loadComponent: () => import('./products/products').then((m) => m.Products),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
