import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { filter } from 'rxjs';
import { AuthService } from '../auth/auth.service';
import { DemoBanner } from './demo-banner';
import { mediaQuery } from './media';
import { MoreSheet } from './more-sheet';
import { MORE, PRIMARY } from './nav-items';

/** The frame around every signed-in page: sidebar on a desktop, bottom tabs on a phone. */
@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, DemoBanner, MoreSheet],
  templateUrl: './shell.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Shell {
  readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  readonly primary = PRIMARY;
  readonly more = MORE;
  readonly all = [...PRIMARY, ...MORE];

  /**
   * Decided in code, not only in CSS: the phone and desktop menus are different elements,
   * and only one of them should exist (for screen readers and keyboard focus).
   */
  readonly isDesktop = mediaQuery('(min-width: 1024px)');
  readonly moreOpen = signal(false);

  constructor() {
    // Close the sheet after any navigation, including the browser's back button.
    this.router.events
      .pipe(
        filter((e) => e instanceof NavigationEnd),
        takeUntilDestroyed(),
      )
      .subscribe(() => this.moreOpen.set(false));
  }

  /** "More" looks active when the current page is one of its items. */
  moreActive(): boolean {
    return this.more.some((item) =>
      this.router.isActive(item.path, {
        paths: 'subset',
        queryParams: 'ignored',
        fragment: 'ignored',
        matrixParams: 'ignored',
      }),
    );
  }

  signOut(): void {
    this.moreOpen.set(false);
    this.auth.logout();
    this.router.navigate(['/login']);
  }
}
