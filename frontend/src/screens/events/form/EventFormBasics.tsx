import { addMinutes } from 'date-fns';
import { useState } from 'react';

import type { EventFormValues } from '@/api/eventWrites';
import { Button } from '@/components/ui/Button';
import { DateTimePicker } from '@/components/ui/DateTimePicker';
import { LocationField } from '@/components/ui/LocationField';
import { TextField } from '@/components/ui/TextField';
import { Toggle } from '@/components/ui/Toggle';
import { EventType } from '@/models/event';
import { PollCreateDialog } from '@/screens/events/poll/PollCreateDialog';
import { EVENT_TZ_LABEL, formatEventTime } from '@/utils/datetime';

import { EventFormClub } from './EventFormClub';
import { EventFormType } from './EventFormType';

interface Props {
  values: EventFormValues;
  onChange: (patch: Partial<EventFormValues>) => void;
  errors: Partial<Record<keyof EventFormValues, string>>;
  canTagOfficial: boolean;
  canTagClub: boolean;
  allowedClubIds: readonly string[] | null;
  timeLocked?: boolean;
  existingEventId?: string | undefined;
  existingHasPoll?: boolean;
  bufferedPollOptions?: Date[] | null;
  onBufferPoll?: ((dates: Date[] | null) => void) | undefined;
}

export function EventFormBasics({
  values,
  onChange,
  errors,
  canTagOfficial,
  canTagClub,
  allowedClubIds,
  timeLocked = false,
  existingEventId,
  existingHasPoll = false,
  bufferedPollOptions,
  onBufferPoll,
}: Props) {
  const [pollOpen, setPollOpen] = useState(false);

  const isCreateFlow = !existingEventId;
  const startDate = values.startDatetime ? new Date(values.startDatetime) : null;
  // Until an end is set, guide the ends picker from the start: same day, +30m.
  const endsDefaultDate = startDate && !values.endDatetime ? addMinutes(startDate, 30) : null;
  const bufferedDates =
    bufferedPollOptions && bufferedPollOptions.length > 0 ? bufferedPollOptions : null;
  // Show the "poll for dates" button only when the time is tbd — a poll
  // only makes sense when the date isn't fixed. Beyond that, show it when:
  //   - edit flow, no poll yet (live mode), OR
  //   - create flow, nothing buffered yet (buffer mode).
  const canShowProposeButton =
    values.datetimeTbd && !timeLocked && (isCreateFlow ? !bufferedDates : !existingHasPoll);

  return (
    <div className="border-brand-100 bg-surface flex flex-col gap-4 rounded-[var(--radius-md)] border p-4 shadow-(--shadow-sm)">
      <TextField
        label="title"
        value={values.title}
        onChange={(e) => {
          onChange({ title: e.target.value });
        }}
        maxLength={200}
        placeholder="sunday potluck"
        error={errors.title}
        required
      />

      <EventFormType
        values={values}
        onChange={onChange}
        canTagOfficial={canTagOfficial}
        canTagClub={canTagClub}
      />
      {values.eventType === EventType.Club ? (
        <EventFormClub
          value={values.clubId}
          onChange={onChange}
          error={errors.clubId}
          allowedClubIds={allowedClubIds}
        />
      ) : null}

      {timeLocked ? (
        <p className="text-sm text-neutral-600">
          date locked — a poll is active. finalize it to set the time.
        </p>
      ) : bufferedDates ? (
        <BufferedPollSummary
          dates={bufferedDates}
          onEdit={() => {
            setPollOpen(true);
          }}
          onClear={() => {
            onBufferPoll?.(null);
          }}
        />
      ) : (
        <>
          <Toggle
            label="date & time tbd"
            checked={values.datetimeTbd}
            onChange={(checked) => {
              onChange({ datetimeTbd: checked });
            }}
          />

          {!values.datetimeTbd ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <DateTimePicker
                label="starts"
                value={values.startDatetime}
                onChange={(iso) => {
                  const patch: Partial<EventFormValues> = { startDatetime: iso };
                  const newStart = iso ? new Date(iso) : null;
                  // Moving the start past the existing end would strand it stale —
                  // re-anchor the end to the new start +30m (same default as the ends picker).
                  if (newStart && values.endDatetime && new Date(values.endDatetime) <= newStart) {
                    patch.endDatetime = addMinutes(newStart, 30).toISOString();
                  }
                  onChange(patch);
                }}
                error={errors.startDatetime}
                disablePast
              />
              <DateTimePicker
                label="ends"
                value={values.endDatetime}
                onChange={(iso) => {
                  onChange({ endDatetime: iso });
                }}
                error={errors.endDatetime}
                optional
                minDate={startDate}
                defaultDate={endsDefaultDate}
              />
            </div>
          ) : null}

          {canShowProposeButton ? (
            <Button
              variant="secondary"
              onClick={() => {
                setPollOpen(true);
              }}
              className="self-start"
            >
              poll for dates
            </Button>
          ) : null}
        </>
      )}

      <PollCreateDialog
        open={pollOpen}
        onClose={() => {
          setPollOpen(false);
        }}
        eventId={isCreateFlow ? undefined : existingEventId}
        onBuffer={
          isCreateFlow && onBufferPoll
            ? (dates) => {
                onBufferPoll(dates);
                // Force tbd on so the backend accepts the event without a time.
                onChange({ datetimeTbd: true, startDatetime: null, endDatetime: null });
              }
            : undefined
        }
        initialOptions={
          isCreateFlow && bufferedDates ? bufferedDates.map((d) => d.toISOString()) : undefined
        }
      />

      <LocationField
        label="location"
        value={values.location}
        latitude={values.latitude}
        longitude={values.longitude}
        onChange={(patch) => {
          onChange(patch);
        }}
        maxLength={300}
        placeholder="search an address or paste a map link"
        error={errors.location}
      />
      <TextField
        label="apt, unit, or floor"
        value={values.locationDetail}
        onChange={(e) => {
          onChange({ locationDetail: e.target.value });
        }}
        maxLength={100}
        placeholder="apt 4b, buzz 12"
      />
    </div>
  );
}

function BufferedPollSummary({
  dates,
  onEdit,
  onClear,
}: {
  dates: readonly Date[];
  onEdit: () => void;
  onClear: () => void;
}) {
  const sorted = [...dates].sort((a, b) => a.getTime() - b.getTime());
  return (
    <div className="border-brand-300 bg-brand-50 flex flex-col gap-2 rounded-md border border-dashed p-3">
      <p className="text-brand-900 text-sm font-medium">
        {dates.length} dates queued — vote opens after you save
      </p>
      <ul className="text-foreground-secondary flex flex-col gap-0.5 text-xs">
        {sorted.map((d) => (
          <li key={d.toISOString()}>
            {formatEventTime(d, 'EEE MMM d · h:mm a')} {EVENT_TZ_LABEL}
          </li>
        ))}
      </ul>
      <div className="flex gap-2 pt-1">
        <Button variant="ghost" onClick={onEdit}>
          edit
        </Button>
        <Button variant="ghost" onClick={onClear}>
          clear
        </Button>
      </div>
    </div>
  );
}
