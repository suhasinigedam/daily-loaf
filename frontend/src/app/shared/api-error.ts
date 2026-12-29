import { HttpErrorResponse } from '@angular/common/http';

/** The body every backend error has: {"error": {"code", "message", "field"}}. */
export interface ApiError {
  code: string;
  message: string;
  field: string | null;
}

export function apiError(err: unknown): ApiError | null {
  if (err instanceof HttpErrorResponse && err.error?.error?.code) {
    return err.error.error as ApiError;
  }
  return null;
}

const MESSAGES: Record<string, string> = {
  VALIDATION_ERROR: 'Please check the highlighted field.',
  UNAUTHORIZED: 'Your session has expired. Please sign in again.',
  NOT_FOUND: 'This item no longer exists.',
  NO_RATE_FOR_DATE: 'No price is set for this date. Add a rate first.',
  INVALID_STATUS_TRANSITION: "This order can't move to that status.",
  ORDER_NOT_EDITABLE: 'Orders can only be edited before prep starts.',
  CUSTOMER_INACTIVE: 'This customer is inactive.',
  PERIOD_LOCKED: 'This month is already billed for this customer.',
  RATE_EXISTS: 'A price already starts on this date.',
  PREVIOUS_MONTH_NOT_ISSUED: "Issue last month's bills first.",
  LATER_MONTH_GENERATED: 'A later month has already been generated.',
  MONTH_NOT_ENDED: 'Bills can be issued after the month ends.',
  STATEMENT_ALREADY_ISSUED: 'This bill is already issued.',
  STATEMENT_NOT_ISSUED: 'Issue this bill before downloading it.',
};

/** A sentence for the user, from the error code (table in the plan's "Error codes"). */
export function messageFor(err: unknown): string {
  const e = apiError(err);
  if (e && MESSAGES[e.code]) return MESSAGES[e.code];
  if (err instanceof HttpErrorResponse && err.status === 0) {
    return 'Could not reach the server. Is the backend running?';
  }
  return 'Something went wrong. Please try again.';
}
