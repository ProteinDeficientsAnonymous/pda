import { useMemo, useState } from 'react';

import { SegmentedControl } from '@/components/ui/SegmentedControl';
import {
  DEFAULT_EVENT_DURATION_MS,
  eventClass,
  EventType,
  isOfficialOrClub,
  type Event as PdaEvent,
} from '@/models/event';
import { EventBadge } from '@/screens/events/EventBadge';
import { EventCardBadges } from '@/screens/events/EventCardBadges';
import { cn } from '@/utils/cn';
import { EVENT_TZ_LABEL, formatEventTime, isSameEventDay } from '@/utils/datetime';
import { locationLabel } from '@/utils/location';

type TypeFilter =
  | 'all'
  | typeof EventType.Official
  | typeof EventType.Club
  | typeof EventType.Community;

const FILTER_OPTIONS: { value: TypeFilter; label: string }[] = [
  { value: 'all', label: 'all' },
  { value: EventType.Official, label: 'pda official' },
  { value: EventType.Club, label: 'pda club' },
  { value: EventType.Community, label: 'member-hosted' },
];

interface Props {
  events: PdaEvent[];
  onSelectEvent: (event: PdaEvent) => void;
}

function buildWhenLabel(event: PdaEvent): string {
  const start = event.startDatetime;
  if (!start) return '';
  const startDate = formatEventTime(start, 'EEE, MMM d');
  const startTime = formatEventTime(start, 'h:mmaaa');
  const end = event.endDatetime;
  if (!end || isSameEventDay(start, end)) return `${startDate} · ${startTime} ${EVENT_TZ_LABEL}`;
  const endDate = formatEventTime(end, 'EEE, MMM d');
  return `${startDate} – ${endDate}`;
}

function upcomingEvents(events: PdaEvent[]): PdaEvent[] {
  const now = new Date();
  return events
    .filter((e) => {
      if (!e.startDatetime) return false;
      const end = e.endDatetime ?? new Date(e.startDatetime.getTime() + DEFAULT_EVENT_DURATION_MS);
      return end >= now;
    })
    .sort((a, b) => (a.startDatetime?.getTime() ?? 0) - (b.startDatetime?.getTime() ?? 0));
}

export function AgendaList({ events, onSelectEvent }: Props) {
  const [typeFilter, setTypeFilter] = useState<TypeFilter>('all');
  const upcoming = useMemo(() => upcomingEvents(events), [events]);
  const filtered = useMemo(
    () => (typeFilter === 'all' ? upcoming : upcoming.filter((e) => e.eventType === typeFilter)),
    [upcoming, typeFilter],
  );

  return (
    <div className="flex flex-col">
      <div className="flex justify-center px-3 pt-3">
        <SegmentedControl<TypeFilter>
          name="agenda-type-filter"
          ariaLabel="event type filter"
          options={FILTER_OPTIONS}
          value={typeFilter}
          onChange={setTypeFilter}
        />
      </div>
      {filtered.length === 0 ? (
        <EmptyState filter={typeFilter} />
      ) : (
        <ul className="flex flex-col gap-2.5 p-3">
          {filtered.map((event) => (
            <li key={event.id}>
              <AgendaCard event={event} onSelect={onSelectEvent} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function emptyMessage(filter: TypeFilter): string {
  if (filter === EventType.Official) return 'no pda official events coming up';
  if (filter === EventType.Club) return 'no pda club events coming up';
  if (filter === EventType.Community) return 'no member-hosted events coming up';
  return 'nothing on the horizon — pop back later';
}

function EmptyState({ filter }: { filter: TypeFilter }) {
  const message = emptyMessage(filter);
  return (
    <div className="text-muted flex min-h-[40vh] flex-col items-center justify-center">
      <span aria-hidden="true" className="mb-3 text-4xl">
        🌿
      </span>
      <p className="text-sm">{message}</p>
    </div>
  );
}

interface CardProps {
  event: PdaEvent;
  onSelect: (event: PdaEvent) => void;
}

function AgendaCard({ event, onSelect }: CardProps) {
  const when = buildWhenLabel(event);
  return (
    <button
      type="button"
      onClick={() => {
        onSelect(event);
      }}
      aria-label={event.title}
      className={cn(
        eventClass(event),
        'block w-full rounded-lg px-3.5 py-3 text-left shadow-sm transition hover:shadow-md',
      )}
    >
      <div className="text-[15px] font-semibold">{event.title}</div>
      {isOfficialOrClub(event.eventType) ? (
        <div className="mt-1 flex flex-wrap gap-1.5">
          <EventBadge event={event} onCard />
        </div>
      ) : null}
      {when ? <div className="mt-1 text-[13px] opacity-90">{when}</div> : null}
      {event.location ? (
        <div className="mt-0.5 flex items-center gap-1 text-xs opacity-90">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-3 w-3 shrink-0"
            aria-hidden="true"
          >
            <path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0116 0z" />
            <circle cx="12" cy="10" r="3" />
          </svg>
          <span className="truncate">{locationLabel(event.location)}</span>
        </div>
      ) : null}
      <EventCardBadges event={event} variant="card" className="mt-1.5" />
    </button>
  );
}
