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
    path: 'customers',
    loadComponent: () => import('./customers/customers').then((m) => m.Customers),
  },
  {
    path: 'customers/new',
    loadComponent: () => import('./customers/customer-form').then((m) => m.CustomerForm),
  },
  {
    path: 'products',
    loadComponent: () => import('./products/products').then((m) => m.Products),
  },
];
