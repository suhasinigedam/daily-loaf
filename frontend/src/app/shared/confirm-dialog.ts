import { Component, input, output } from '@angular/core';

@Component({
  selector: 'app-confirm-dialog',
  templateUrl: './confirm-dialog.html',
  host: { '(document:keydown.escape)': 'cancelled.emit()' },
})
export class ConfirmDialog {
  title = input.required<string>();
  message = input.required<string>();
  confirmLabel = input('Confirm');

  confirmed = output<void>();
  cancelled = output<void>();
}