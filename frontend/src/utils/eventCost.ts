import type { Event } from '@/models/event';

export function eventRequiresPaymentConfirmation(event: Event): boolean {
  const hasPrice =
    event.price.trim().length > 0 ||
    event.priceNote.trim().length > 0 ||
    event.rsvpQuestions.some((q) => q.optionPrices?.length);
  const hasPaymentMethod = [event.venmoLink, event.cashappLink, event.zelleInfo].some(
    (value) => value.trim().length > 0,
  );
  return hasPrice && hasPaymentMethod;
}

// A bare number gets a "$" prefix unless the user already typed one.
// Anything else (e.g. "sliding scale") passes through as-written.
export function formatPrice(price: string): string {
  const trimmed = price.trim();
  if (!trimmed) return trimmed;
  if (/^\$/.test(trimmed)) return trimmed;
  if (/^\d/.test(trimmed)) return `$${trimmed}`;
  return trimmed;
}

export function formatPriceWithNote(event: Pick<Event, 'price' | 'priceNote'>): string {
  return [formatPrice(event.price), event.priceNote.trim()].filter(Boolean).join(' · ');
}
