import { Component, inject } from '@angular/core';
import { APP_CONFIG } from '../app-config';

@Component({
  selector: 'app-demo-banner',
  template: `
    @if (config.demo) {
      <p role="note" class="bg-amber-100 px-4 py-2 text-center text-sm text-amber-900">
        Demo — data resets nightly
      </p>
    }
  `,
})
export class DemoBanner {
  readonly config = inject(APP_CONFIG);
}
