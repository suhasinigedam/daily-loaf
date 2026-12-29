import { InjectionToken } from '@angular/core';

export interface AppConfig {
  /** The public demo: shows a banner that the data resets every night. */
  demo: boolean;
}

export const APP_CONFIG = new InjectionToken<AppConfig>('APP_CONFIG', {
  providedIn: 'root',
  factory: () => ({ demo: false }),
});
