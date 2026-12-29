import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { catchError, concatMap, from, map, of, switchMap, tap } from 'rxjs';
import { messageFor } from '../shared/api-error';
import { ConfirmDialog } from '../shared/confirm-dialog';
import { currentMonth, formatMonth, prevMonth } from '../shared/dates';
import { EurPipe } from '../shared/format.pipes';
import { ShareOutcome, billFile, shareBill, waLink } from '../shared/share-bill';
import { Statement } from './statement.model';
import { StatementsService } from './statements.service';

type Pending = { kind: 'one'; statement: Statement } | { kind: 'all'; drafts: Statement[] };

/** Monthly bills: generate drafts, issue them (locks the month), download, share on WhatsApp. */
@Component({
  selector: 'app-bills',
  imports: [EurPipe, ConfirmDialog],
  templateUrl: './bills.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Bills {
  private readonly service = inject(StatementsService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly formatMonth = formatMonth;
  readonly thisMonth = currentMonth();

  private readonly params = toSignal(this.route.queryParamMap);
  /** Default: last month, the one that is usually billed now. */
  readonly month = computed(() => this.params()?.get('month') || prevMonth(this.thisMonth));
  readonly monthName = computed(() => formatMonth(this.month()));

  readonly statements = signal<Statement[]>([]);
  readonly loading = signal(true);
  readonly busy = signal(false);
  readonly alert = signal<string | null>(null);
  readonly notice = signal<{ text: string; link?: { href: string; label: string } } | null>(null);
  readonly pending = signal<Pending | null>(null);
  /** Per bill: "Preparing…" while the PDF downloads, "again" when a second tap is needed. */
  readonly shareState = signal<Record<number, 'preparing' | 'again'>>({});
  /** PDFs already fetched, so a second tap shares at once (still counts as the user's tap). */
  private readonly files = new Map<number, File>();

  readonly drafts = computed(() => this.statements().filter((s) => s.status === 'draft'));
  readonly owed = computed(() =>
    this.statements().reduce((sum, s) => sum + Math.max(s.closing_cents, 0), 0),
  );

  readonly confirmText = computed(() => {
    const p = this.pending();
    const month = this.monthName();
    if (!p) return '';
    const who = p.kind === 'one' ? p.statement.customer_name : `${p.drafts.length} customers`;
    return `Issuing locks ${month} for ${who}. Corrections then go into the next month as adjustments.`;
  });

  constructor() {
    this.route.queryParamMap
      .pipe(
        map((p) => p.get('month') || prevMonth(this.thisMonth)),
        tap(() => {
          this.loading.set(true);
          this.alert.set(null);
          this.notice.set(null);
        }),
        switchMap((month) =>
          this.service.list({ month }).pipe(
            catchError((err) => {
              this.alert.set(messageFor(err));
              return of([] as Statement[]);
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((list) => {
        this.loading.set(false);
        this.statements.set(list);
      });
  }

  setMonth(month: string): void {
    if (month) this.router.navigate([], { queryParams: { month }, queryParamsHandling: 'merge' });
  }

  generate(): void {
    this.alert.set(null);
    this.notice.set(null);
    this.busy.set(true);
    this.service.generate(this.month()).subscribe({
      next: (list) => {
        this.busy.set(false);
        this.statements.set(list);
        const drafts = list.filter((s) => s.status === 'draft').length;
        this.notice.set({ text: `${drafts} draft bills for ${this.monthName()}.` });
      },
      error: (err) => {
        this.busy.set(false);
        this.alert.set(messageFor(err));
      },
    });
  }

  askIssue(statement: Statement): void {
    this.pending.set({ kind: 'one', statement });
  }

  askIssueAll(): void {
    this.pending.set({ kind: 'all', drafts: this.drafts() });
  }

  confirmIssue(): void {
    const p = this.pending();
    this.pending.set(null);
    if (!p) return;
    const drafts = p.kind === 'one' ? [p.statement] : p.drafts;
    this.alert.set(null);
    this.notice.set(null);
    this.busy.set(true);
    let issued = 0;
    // concatMap: one at a time, in order; the first error stops the rest.
    from(drafts)
      .pipe(concatMap((d) => this.service.issue(d.id)))
      .subscribe({
        next: (updated) => {
          issued++;
          this.replace(updated);
        },
        error: (err) => {
          this.busy.set(false);
          this.alert.set(issued ? `${issued} issued, then: ${messageFor(err)}` : messageFor(err));
        },
        complete: () => {
          this.busy.set(false);
          this.notice.set({ text: `${issued} bill${issued === 1 ? '' : 's'} issued.` });
        },
      });
  }

  download(statement: Statement): void {
    this.alert.set(null);
    this.service.pdfUrl(statement.id).subscribe({
      next: (url) => {
        window.open(url, '_blank', 'noopener');
        // Some browsers block a new tab opened after a network request: offer a link too.
        this.notice.set({
          text: `Bill for ${statement.customer_name} opened.`,
          link: { href: url, label: 'Open PDF' },
        });
      },
      error: (err) => this.alert.set(messageFor(err)),
    });
  }

  share(statement: Statement): void {
    this.alert.set(null);
    this.notice.set(null);
    const cached = this.files.get(statement.id);
    if (cached) {
      void this.runShare(statement, cached);
      return;
    }
    this.setShareState(statement.id, 'preparing');
    this.service.pdfFile(statement.id).subscribe({
      next: (blob) => {
        const file = billFile(statement, blob);
        this.files.set(statement.id, file);
        void this.runShare(statement, file);
      },
      error: (err) => {
        this.setShareState(statement.id, null);
        this.alert.set(messageFor(err));
      },
    });
  }

  private async runShare(statement: Statement, file: File): Promise<void> {
    let outcome: ShareOutcome;
    try {
      outcome = await shareBill(statement, file);
    } catch {
      this.setShareState(statement.id, null);
      this.alert.set('Could not share the bill. Download it instead.');
      return;
    }
    this.setShareState(statement.id, outcome === 'again' ? 'again' : null);
    if (outcome === 'downloaded') {
      this.notice.set({
        text: 'PDF downloaded. Attach it in the WhatsApp chat.',
        link: { href: waLink(statement), label: 'Open WhatsApp chat' },
      });
    }
  }

  private setShareState(id: number, state: 'preparing' | 'again' | null): void {
    this.shareState.update((s) => {
      const next = { ...s };
      if (state) next[id] = state;
      else delete next[id];
      return next;
    });
  }

  private replace(updated: Statement): void {
    this.statements.update((list) => list.map((s) => (s.id === updated.id ? updated : s)));
  }
}
