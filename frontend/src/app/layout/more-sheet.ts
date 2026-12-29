import { Component, ElementRef, afterNextRender, inject, input, output } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { NavItem } from './nav-items';

/** The "More" menu on a phone: a panel that slides up from the bottom. */
@Component({
  selector: 'app-more-sheet',
  imports: [RouterLink, RouterLinkActive],
  host: { '(document:keydown.escape)': 'closed.emit()' },
  template: `
    <div class="fixed inset-0 z-40 bg-black/40" (click)="closed.emit()"></div>
    <div
      role="dialog"
      aria-modal="true"
      aria-label="More"
      class="fixed inset-x-0 bottom-0 z-50 rounded-t-2xl bg-white p-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] shadow-lg"
    >
      <ul>
        @for (item of items(); track item.path) {
          <li>
            <a
              [routerLink]="item.path"
              routerLinkActive="bg-amber-50 font-semibold text-amber-900"
              ariaCurrentWhenActive="page"
              (click)="closed.emit()"
              class="touch flex h-12 items-center rounded-lg px-4 text-gray-900"
              >{{ item.label }}</a
            >
          </li>
        }
        <li class="mt-1 border-t border-gray-100 pt-1">
          <button
            type="button"
            (click)="signOut.emit()"
            class="touch flex h-12 w-full items-center rounded-lg px-4 text-left text-red-700"
          >
            Sign out
          </button>
        </li>
      </ul>
    </div>
  `,
})
export class MoreSheet {
  readonly items = input.required<NavItem[]>();
  readonly closed = output<void>();
  readonly signOut = output<void>();

  constructor() {
    // Move keyboard focus into the sheet, so screen readers announce it.
    const host = inject(ElementRef<HTMLElement>);
    afterNextRender(() => host.nativeElement.querySelector('a, button')?.focus());
  }
}
