import { ChangeDetectionStrategy, Component, computed, effect, inject } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  filter,
  map,
  of,
  scan,
  startWith,
  switchMap,
} from 'rxjs';
import { OrderStatus } from '../orders/order.model';
import { ALL_STATUSES, STATUS_CLASS, STATUS_LABEL } from '../orders/status-actions';
import { messageFor } from '../shared/api-error';
import { formatMonth } from '../shared/dates';
import { DeDatePipe, EurPipe } from '../shared/format.pipes';
import { DocKind, EMPTY_RESULT, SearchParams, SearchResult } from './search.model';
import { SearchService } from './search.service';

export const DEBOUNCE_MS = 300;

const KINDS: DocKind[] = ['customer', 'order'];
const KIND_LABEL: Record<DocKind, string> = { customer: 'Customers', order: 'Orders' };
const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;

/**
 * The URL → what to search for. Values the API would reject (a hand-edited or
 * old link) are dropped, so the page still shows results instead of an error.
 */
export function toSearchParams(p: ParamMap): SearchParams {
  const out: SearchParams = {};
  const q = p.get('q')?.trim();
  const kind = p.get('kind') as DocKind | null;
  const status = p.get('status') as OrderStatus | null;
  const month = p.get('month');
  if (q) out.q = q.slice(0, 200);
  if (kind && KINDS.includes(kind)) out.kind = kind;
  if (status && ALL_STATUSES.includes(status)) out.status = status;
  if (month && MONTH.test(month)) out.month = month;
  return out;
}

const sameParams = (a: SearchParams, b: SearchParams) => JSON.stringify(a) === JSON.stringify(b);

type FilterKey = 'kind' | 'status' | 'month';

interface Chip {
  key: FilterKey;
  value: string;
  label: string;
  count: number;
  selected: boolean;
}

interface State {
  result: SearchResult | null;
  error: string | null;
  loading: boolean;
}

/** Search customers and orders, narrow down with the filter chips, and add up the products. */
@Component({
  selector: 'app-search',
  imports: [ReactiveFormsModule, RouterLink, DeDatePipe, EurPipe],
  templateUrl: './search.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Search {
  private readonly service = inject(SearchService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly statusLabel = STATUS_LABEL;
  readonly statusClass = STATUS_CLASS;

  /** The URL is the only place the search lives: reload, Back and shared links all work. */
  private readonly params$ = this.route.queryParamMap.pipe(
    map(toSearchParams),
    distinctUntilChanged(sameParams),
  );
  readonly params = toSignal(this.params$, { initialValue: {} as SearchParams });

  readonly state = toSignal(
    this.params$.pipe(
      // switchMap: an older, slower search can't overwrite a newer one.
      switchMap((p) =>
        this.service.search(p).pipe(
          map((result): State => ({ result, error: null, loading: false })),
          // A failed search shows the empty state; the next one is tried as usual.
          catchError((err) =>
            of<State>({ result: EMPTY_RESULT, error: messageFor(err), loading: false }),
          ),
          startWith<Partial<State>>({ loading: true }),
        ),
      ),
      // While a new search runs, the last results stay on screen.
      scan((prev: State, next) => ({ ...prev, ...next }), {
        result: null,
        error: null,
        loading: true,
      }),
    ),
    { initialValue: { result: null, error: null, loading: true } as State },
  );

  readonly result = computed(() => this.state().result);

  readonly box = new FormControl('', { nonNullable: true });

  readonly chipGroups = computed(() => {
    const facets = this.result()?.facets ?? EMPTY_RESULT.facets;
    const p = this.params();
    return [
      {
        label: 'Type',
        chips: this.chips('kind', KINDS, facets.kind, p.kind, (k) => KIND_LABEL[k as DocKind]),
      },
      {
        label: 'Status',
        chips: this.chips(
          'status',
          ALL_STATUSES,
          facets.status,
          p.status,
          (s) => STATUS_LABEL[s as OrderStatus],
        ),
      },
      {
        label: 'Month',
        // The API sends months newest first.
        chips: this.chips('month', Object.keys(facets.month), facets.month, p.month, formatMonth),
      },
    ].filter((g) => g.chips.length > 0);
  });

  readonly hasFilters = computed(() => {
    const p = this.params();
    return !!(p.kind || p.status || p.month);
  });

  constructor() {
    // Back/forward or a link: show the URL's text in the box (without searching again).
    effect(() => {
      const q = this.params().q ?? '';
      if (this.box.value.trim() !== q) this.box.setValue(q, { emitEvent: false });
    });

    // Typing: wait for a pause, then put the text in the URL, which runs the search.
    this.box.valueChanges
      .pipe(
        debounceTime(DEBOUNCE_MS),
        map((v) => v.trim()),
        filter((q) => q !== (this.params().q ?? '')),
        takeUntilDestroyed(),
      )
      .subscribe((q) =>
        this.router.navigate([], {
          relativeTo: this.route,
          queryParams: { q: q || null },
          queryParamsHandling: 'merge',
          // Each keystroke pause would otherwise be its own Back step.
          replaceUrl: true,
        }),
      );
  }

  /** Selecting a chip sets its filter; selecting it again removes it. */
  toggle(chip: Chip): void {
    this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { [chip.key]: chip.selected ? null : chip.value },
      queryParamsHandling: 'merge',
    });
  }

  clearFilters(): void {
    this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { kind: null, status: null, month: null },
      queryParamsHandling: 'merge',
    });
  }

  private chips(
    key: FilterKey,
    order: readonly string[],
    counts: Record<string, number>,
    selected: string | undefined,
    label: (value: string) => string,
  ): Chip[] {
    // Values with matches, plus the selected one even when nothing matches it now.
    const values = order.filter((v) => counts[v] || v === selected);
    if (selected && !values.includes(selected)) values.push(selected);
    return values.map((value) => ({
      key,
      value,
      label: label(value),
      count: counts[value] ?? 0,
      selected: value === selected,
    }));
  }
}
