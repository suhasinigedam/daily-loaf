import { Component } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { QuantityStepper } from './quantity-stepper';

@Component({
  imports: [ReactiveFormsModule, QuantityStepper],
  template: `<app-quantity-stepper [formControl]="qty" label="Roti" />`,
})
class Host {
  readonly qty = new FormControl(0, { nonNullable: true });
}

async function setup(start = 0) {
  const { fixture } = await render(Host);
  const host = fixture.componentInstance;
  host.qty.setValue(start);
  fixture.detectChanges();
  return { host, input: screen.getByLabelText('Roti') as HTMLInputElement };
}

describe('QuantityStepper', () => {
  it('never goes below 0', async () => {
    const { host } = await setup(0);
    const less = screen.getByRole('button', { name: 'Less Roti' }) as HTMLButtonElement;
    expect(less.disabled).toBe(true);
    await userEvent.click(less);
    expect(host.qty.value).toBe(0);
  });

  it('+ and − change the form value', async () => {
    const { host, input } = await setup(2);
    await userEvent.click(screen.getByRole('button', { name: 'More Roti' }));
    expect(host.qty.value).toBe(3);
    await userEvent.click(screen.getByRole('button', { name: 'Less Roti' }));
    await userEvent.click(screen.getByRole('button', { name: 'Less Roti' }));
    expect(host.qty.value).toBe(1);
    expect(input.value).toBe('1');
  });

  it('typing keeps only digits', async () => {
    const { host, input } = await setup(0);
    await userEvent.clear(input);
    await userEvent.type(input, '1x2');
    expect(host.qty.value).toBe(12);
    expect(input.value).toBe('12');
  });
});
