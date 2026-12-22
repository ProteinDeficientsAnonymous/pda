import { useState } from 'react';
import { Link } from 'react-router-dom';

import { useMyEventFeedback } from '@/api/eventFeedbackHost';
import { useAuthStore } from '@/auth/store';
import { Button } from '@/components/ui/Button';
import type { Event } from '@/models/event';
import { areRsvpsClosed, eventHostCount, spotsLeft } from '@/models/event';
import { formatPriceWithNote } from '@/utils/eventCost';
import { buildEventLinks } from '@/utils/eventLinks';
import { isLocationUrl, locationHref, locationLabel } from '@/utils/location';
import { centsToDollars } from '@/utils/orderPrice';
import { toCashAppPayUrl } from '@/utils/paymentHandle';
import { ensureHttps } from '@/utils/url';

import { EventCommentsCard } from './comments/EventCommentsCard';
import { EmailBlastButton } from './EmailBlastButton';
import { EventAdminActions } from './EventAdminActions';
import { Card } from './EventDetailCard';
import { EventFlagDialog } from './EventFlagDialog';
import { EventHostSection } from './EventHostSection';
import { eventMemberSectionFlags } from './eventMemberFlags';
import { GroupTextButton } from './GroupTextButton';
import { InvitedList } from './GuestChip';
import { InviteDialog } from './InviteDialog';
import { OptionPriceList } from './OptionPriceList';
import { isPricedQuestion, savedOrderTotalCents } from './orderTotal';
import { RsvpGuestList } from './RsvpGuestList';
import { isRsvpRespondentStatus } from './rsvpQuestions';

interface Props {
  event: Event;
  token?: string;
}

export function EventMemberSection({ event, token }: Props) {
  const user = useAuthStore((s) => s.user);
  if (!user && !token) return null;

  const { isHostOrEventManager, canEdit, canInvite, showRsvp, showStandaloneInvited } =
    eventMemberSectionFlags(event, user);
  const hostCount = eventHostCount(event);

  return (
    <div className="mt-8 flex flex-col gap-6">
      {hostCount > 0 || isHostOrEventManager ? (
        <Card label={hostCount > 1 ? 'hosts' : 'host'}>
          <EventHostSection
            event={event}
            isHostOrEventManager={isHostOrEventManager}
            canEdit={canEdit}
            viewerId={user?.id ?? null}
          />
        </Card>
      ) : null}
      <LocationSection event={event} />
      <LinksSection event={event} />
      <CostSection event={event} />
      {showRsvp ? (
        <Card label="who's going">
          <CapacityNote event={event} />
          <RsvpGuestList
            event={event}
            canSeeInvited={isHostOrEventManager}
            canReorderWaitlist={isHostOrEventManager && !event.isPast && !token}
            {...(token ? { token } : {})}
          />
          {canInvite || isHostOrEventManager ? (
            <div className="mt-4 flex flex-col items-stretch gap-2">
              {canInvite ? <InviteSection event={event} /> : null}
              {isHostOrEventManager ? (
                <div className="flex flex-wrap justify-end gap-2">
                  <EmailBlastButton event={event} />
                  <GroupTextButton event={event} />
                </div>
              ) : null}
            </div>
          ) : null}
        </Card>
      ) : null}
      {showStandaloneInvited ? (
        <Card label="invited">
          <InvitedList event={event} />
        </Card>
      ) : null}
      {event.rsvpEnabled ? (
        <EventCommentsCard eventId={event.id} {...(token ? { token } : {})} />
      ) : null}
      <EventAdminActions event={event} />
      <ReportEventButton eventId={event.id} />
    </div>
  );
}

function CapacityNote({ event }: { event: Event }) {
  if (areRsvpsClosed(event)) {
    return <p className="text-muted -mt-2 mb-3 text-xs">rsvps closed</p>;
  }
  const { maxAttendees } = event;
  const left = spotsLeft(event);
  if (left === null || maxAttendees === null) return null;
  return (
    <p className="text-muted -mt-2 mb-3 text-xs">
      {left}/{maxAttendees} spots left
    </p>
  );
}

function ReportEventButton({ eventId }: { eventId: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="flex justify-center pt-2">
      <Button
        variant="ghost"
        className="text-xs text-neutral-500"
        onClick={() => {
          setOpen(true);
        }}
      >
        report this event
      </Button>
      <EventFlagDialog
        eventId={eventId}
        open={open}
        onClose={() => {
          setOpen(false);
        }}
      />
    </div>
  );
}

export function LocationSection({ event }: { event: Event }) {
  if (!event.location) return null;
  return (
    <Card label="location">
      <a
        href={locationHref(event.location)}
        target="_blank"
        rel="noopener noreferrer"
        aria-label={
          isLocationUrl(event.location)
            ? locationLabel(event.location)
            : `open ${event.location} in maps`
        }
        className="text-brand-700 hover:text-brand-900 text-sm [overflow-wrap:anywhere] break-words"
      >
        {locationLabel(event.location)}
      </a>
      {event.locationDetail && (
        <p className="text-foreground-secondary text-sm [overflow-wrap:anywhere]">
          {event.locationDetail}
        </p>
      )}
    </Card>
  );
}

export function LinksSection({ event }: { event: Event }) {
  const links = buildEventLinks(event);
  const isAuthed = useAuthStore((s) => s.user !== null);
  const feedbackToken = useMyEventFeedback(event.id, isAuthed && event.isPast).data?.token ?? null;

  if (links.length === 0 && !feedbackToken) return null;
  return (
    <Card label="links">
      <ul className="flex flex-col gap-2 text-sm">
        {links.map((l) => (
          <li key={l.url}>
            <a
              href={l.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-brand-700 hover:text-brand-900 [overflow-wrap:anywhere] break-words"
            >
              {l.label}
            </a>
          </li>
        ))}
        {feedbackToken ? (
          <li>
            <Link
              to={{ pathname: '/feedback', hash: feedbackToken }}
              className="text-brand-700 hover:text-brand-900"
            >
              leave feedback
            </Link>
          </li>
        ) : null}
      </ul>
    </Card>
  );
}

function myOrderDollars(event: Event): string {
  if (!event.myRsvp || !isRsvpRespondentStatus(event.myRsvp)) return '';
  const cents = savedOrderTotalCents(event.rsvpQuestions, event.myQuestionnaireResponses);
  return cents ? centsToDollars(cents) : '';
}

export function CostSection({ event }: { event: Event }) {
  const items: { label: string; url?: string }[] = [];
  const priced = event.rsvpQuestions.some(isPricedQuestion);
  // Option prices replace the event price, so showing both would overstate what guests pay.
  const price = priced ? myOrderDollars(event) : event.price;
  const label = priced ? event.priceNote.trim() : formatPriceWithNote(event);
  if (label) items.push({ label });
  if (event.venmoLink) items.push({ label: 'venmo', url: ensureHttps(event.venmoLink) });
  if (event.cashappLink) {
    items.push({
      label: 'cashapp',
      url: toCashAppPayUrl(event.cashappLink, { price }),
    });
  }
  if (event.zelleInfo) items.push({ label: `zelle: ${event.zelleInfo}` });
  if (items.length === 0 && !priced) return null;
  return (
    <Card label="cost">
      <OptionPriceList questions={event.rsvpQuestions} />
      <ul className="flex flex-col gap-2 text-sm">
        {items.map((item) => (
          <li key={item.label}>
            {item.url ? (
              <a
                href={item.url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-brand-700 hover:text-brand-900 [overflow-wrap:anywhere] break-words"
              >
                {item.label}
              </a>
            ) : (
              <span className="text-foreground [overflow-wrap:anywhere] break-words">
                {item.label}
              </span>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function InviteSection({ event }: { event: Event }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        variant="secondary"
        onClick={() => {
          setOpen(true);
        }}
      >
        invite members
      </Button>
      <InviteDialog
        event={event}
        open={open}
        onClose={() => {
          setOpen(false);
        }}
      />
    </>
  );
}
