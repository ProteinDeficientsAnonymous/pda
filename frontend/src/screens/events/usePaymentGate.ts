import { type Event, goingWouldWaitlist, type RsvpInputStatus, RsvpStatus } from '@/models/event';
import { eventRequiresPaymentConfirmation } from '@/utils/eventCost';

export function usePaymentGate(event: Event) {
  // orderCents: what the picks add up to; null when nothing is priced per option.
  return (status: RsvpInputStatus, hasPlusOne: boolean, orderCents: number | null = null) =>
    orderCents !== 0 &&
    eventRequiresPaymentConfirmation(event) &&
    status === RsvpStatus.Attending &&
    !goingWouldWaitlist(event, hasPlusOne) &&
    !event.myPaidConfirmed;
}
