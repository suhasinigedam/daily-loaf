import { DestroyRef, Signal, inject, signal } from '@angular/core';

/**
 * A signal that is true while the CSS media query matches, e.g. "(min-width: 1024px)".
 * Call it in an injection context (a constructor or field initializer).
 */
export function mediaQuery(query: string): Signal<boolean> {
  const list = window.matchMedia(query);
  const matches = signal(list.matches);
  const onChange = (e: MediaQueryListEvent) => matches.set(e.matches);
  list.addEventListener('change', onChange);
  inject(DestroyRef).onDestroy(() => list.removeEventListener('change', onChange));
  return matches.asReadonly();
}
