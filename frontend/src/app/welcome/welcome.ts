import { Component, inject } from '@angular/core';
import { AuthService } from '../auth/auth.service';
import { Router, RouterLink } from '@angular/router';

@Component({
  selector: 'app-welcome',
  imports: [RouterLink],
  template: `
    <div class="flex min-h-screen items-center justify-center p-4">
      <div class="w-full max-w-sm rounded-xl bg-white p-6 text-center shadow">
        <h1 class="text-2xl font-bold text-amber-900">Hello, {{ auth.user()?.username }}!</h1>
        <p class="mt-2 text-gray-600">You are signed in.</p>
        <a routerLink="/dashboard" class="mt-4 block text-amber-800 underline">Dashboard</a>
        <a routerLink="/orders" class="mt-4 block text-amber-800 underline">Orders</a>
        <a routerLink="/payments" class="mt-4 block text-amber-800 underline">Payments</a>
        <a routerLink="/bills" class="mt-4 block text-amber-800 underline">Bills</a>
        <a routerLink="/customers" class="mt-4 block text-amber-800 underline">Customers</a>
        <a routerLink="/products" class="mt-4 block text-amber-800 underline">Products</a>
        <button (click)="logout()" class="mt-4 min-h-11 rounded-md bg-amber-700 px-4 text-white">
          Sign out
        </button>
      </div>
    </div>
  `,
})
export class Welcome {
  readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  constructor() {
    if (!this.auth.user()) {
      this.auth.loadMe().subscribe({ error: () => this.router.navigate(['/login']) });
    }
  }

  logout(): void {
    this.auth.logout();
    this.router.navigate(['/login']);
  }
}
