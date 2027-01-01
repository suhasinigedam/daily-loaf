import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { APP_CONFIG } from '../app-config';
import { AuthService } from '../auth/auth.service';
import { Shell } from './shell';

@Component({ template: '<h1>Page</h1>' })
class Page {}

const ROUTES = ['', 'orders', 'customers', 'payments', 'bills', 'products', 'search', 'login'].map(
  (path) => ({ path, component: Page }),
);

/** jsdom has no matchMedia: answer every query with `matches`. */
function stubScreen(matches: boolean) {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches,
    media: query,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  }));
}

async function setup(opts: { desktop: boolean; url?: string; demo?: boolean }) {
  stubScreen(opts.desktop);
  const logout = vi.fn();
  const view = await render(Shell, {
    providers: [
      provideRouter(ROUTES),
      { provide: AuthService, useValue: { user: () => ({ username: 'admin' }), logout } },
      { provide: APP_CONFIG, useValue: { demo: opts.demo ?? false } },
    ],
  });
  const router = TestBed.inject(Router);
  await router.navigateByUrl(opts.url ?? '/orders');
  view.fixture.detectChanges();
  return { router, logout, view };
}

const labels = (links: HTMLElement[]) => links.map((l) => l.textContent?.trim());

describe('Shell', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('phone nav has primary tabs and More', async () => {
    await setup({ desktop: false });
    const nav = screen.getByRole('navigation', { name: 'Main (mobile)' });
    expect(labels(within(nav).getAllByRole('link'))).toEqual(['Dashboard', 'Orders', 'Customers']);
    expect(within(nav).getByRole('link', { name: 'Orders' }).getAttribute('aria-current')).toBe(
      'page',
    );
    // "/" must not count as active on every page.
    expect(within(nav).getByRole('link', { name: 'Dashboard' }).hasAttribute('aria-current')).toBe(
      false,
    );
    await userEvent.click(within(nav).getByRole('button', { name: 'More' }));
    const sheet = screen.getByRole('dialog', { name: 'More' });
    expect(labels(within(sheet).getAllByRole('link'))).toEqual([
      'Search',
      'Payments',
      'Bills',
      'Products',
    ]);
    expect(within(sheet).getByRole('button', { name: 'Sign out' })).toBeTruthy();
  });

  it('the More sheet closes after choosing a page, and on Escape', async () => {
    const { router, view } = await setup({ desktop: false });
    const more = screen.getByRole('button', { name: 'More' });
    await userEvent.click(more);
    await userEvent.click(screen.getByRole('link', { name: 'Bills' }));
    view.fixture.detectChanges();
    expect(router.url).toBe('/bills');
    expect(screen.queryByRole('dialog')).toBeNull();
    // On a "More" page, the More tab is the highlighted one.
    expect(more.className).toContain('font-semibold');

    await userEvent.click(more);
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('the More sheet closes on any navigation, like the Back button', async () => {
    const { router, view } = await setup({ desktop: false });
    await userEvent.click(screen.getByRole('button', { name: 'More' }));
    await router.navigateByUrl('/customers');
    view.fixture.detectChanges();
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('desktop shows sidenav instead', async () => {
    await setup({ desktop: true, url: '/' });
    expect(screen.queryByRole('navigation', { name: 'Main (mobile)' })).toBeNull();
    const nav = screen.getByRole('navigation', { name: 'Main' });
    expect(labels(within(nav).getAllByRole('link'))).toEqual([
      'Dashboard',
      'Orders',
      'Customers',
      'Search',
      'Payments',
      'Bills',
      'Products',
    ]);
    expect(within(nav).getByRole('link', { name: 'Dashboard' }).getAttribute('aria-current')).toBe(
      'page',
    );
    expect(within(nav).getByText('admin')).toBeTruthy();
  });

  it('sign out clears the session and goes to login', async () => {
    const { router, logout } = await setup({ desktop: true });
    await userEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(logout).toHaveBeenCalled();
    expect(router.url).toBe('/login');
  });

  it('demo banner in demo', async () => {
    await setup({ desktop: true, demo: true });
    expect(screen.getByRole('note').textContent).toContain('Demo — data resets nightly');
  });

  it('no demo banner otherwise', async () => {
    await setup({ desktop: true, demo: false });
    expect(screen.queryByRole('note')).toBeNull();
  });
});
