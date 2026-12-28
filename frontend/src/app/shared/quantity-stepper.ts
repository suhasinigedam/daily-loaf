import { ChangeDetectionStrategy, Component, forwardRef, input, signal } from '@angular/core';
import { ControlValueAccessor, NG_VALUE_ACCESSOR } from '@angular/forms';

/**
 * − [ 20 ] +  for one product. A form control (ControlValueAccessor): the form sees a
 * whole number of 0 or more, and every button is big enough for a thumb.
 */
@Component({
  selector: 'app-quantity-stepper',
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [
    {
      provide: NG_VALUE_ACCESSOR,
      useExisting: forwardRef(() => QuantityStepper),
      multi: true,
    },
  ],
  template: `
    <div class="flex items-center gap-1">
      <button
        type="button"
        class="h-11 w-11 rounded-full border border-gray-300 text-xl text-gray-800 disabled:opacity-40"
        [attr.aria-label]="'Less ' + label()"
        [disabled]="disabled() || value() === 0"
        (click)="set(value() - 1)"
      >
        −
      </button>
      <input
        type="text"
        inputmode="numeric"
        class="h-11 w-14 rounded-md border border-gray-300 text-center text-base"
        [attr.aria-label]="label()"
        [value]="value()"
        [disabled]="disabled()"
        (input)="typed($any($event.target))"
        (blur)="onTouched()"
      />
      <button
        type="button"
        class="h-11 w-11 rounded-full border border-gray-300 text-xl text-gray-800 disabled:opacity-40"
        [attr.aria-label]="'More ' + label()"
        [disabled]="disabled()"
        (click)="set(value() + 1)"
      >
        +
      </button>
    </div>
  `,
})
export class QuantityStepper implements ControlValueAccessor {
  /** What is counted, e.g. "Mini pav". Used for the screen-reader labels. */
  readonly label = input.required<string>();

  readonly value = signal(0);
  readonly disabled = signal(false);

  private onChange: (v: number) => void = () => undefined;
  onTouched: () => void = () => undefined;

  // The four ControlValueAccessor methods: Angular calls these to talk to the component.
  writeValue(v: number | null): void {
    this.value.set(Math.max(0, Math.floor(v ?? 0)));
  }
  registerOnChange(fn: (v: number) => void): void {
    this.onChange = fn;
  }
  registerOnTouched(fn: () => void): void {
    this.onTouched = fn;
  }
  setDisabledState(isDisabled: boolean): void {
    this.disabled.set(isDisabled);
  }

  set(v: number): void {
    const next = Math.max(0, v);
    this.value.set(next);
    this.onChange(next);
    this.onTouched();
  }

  typed(el: HTMLInputElement): void {
    const digits = el.value.replace(/\D/g, '');
    const next = digits === '' ? 0 : Number(digits);
    el.value = digits; // drop anything that isn't a digit as it's typed
    this.value.set(next);
    this.onChange(next);
  }
}
