import type { Event } from '@/models/event';

import { savedOrderLabel } from './orderTotal';
import { isRsvpRespondentStatus } from './rsvpQuestions';

export function MyOrderTotal({ event }: { event: Event }) {
  if (!event.myRsvp || !isRsvpRespondentStatus(event.myRsvp)) return null;
  const label = savedOrderLabel(event.rsvpQuestions, event.myQuestionnaireResponses);
  if (label === null) return null;
  return <p className="text-foreground text-center text-sm">{label}</p>;
}
