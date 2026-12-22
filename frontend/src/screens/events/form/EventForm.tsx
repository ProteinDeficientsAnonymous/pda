import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';

import { getErrorParams, getFieldError, hasErrorCode } from '@/api/apiErrors';
import { apiClient } from '@/api/client';
import { useEventDescriptionTemplates } from '@/api/eventDescriptionTemplates';
import { syncEventRsvpQuestions } from '@/api/eventRsvpQuestions';
import {
  emptyEventFormValues,
  type EventFormValues,
  eventToFormValues,
  extractEventError,
  useCreateEvent,
  useUpdateEvent,
  useUploadEventPhoto,
} from '@/api/eventWrites';
import { useOfficialEventDefaults } from '@/api/officialEventDefaults';
import type { MemberSearchResult } from '@/api/userSearch';
import { Code } from '@/api/validationCodes';
import { useAuthStore } from '@/auth/store';
import { MemberPicker } from '@/components/MemberPicker';
import { Button } from '@/components/ui/Button';
import { CollapsibleCard } from '@/components/ui/CollapsibleCard';
import { useConfirm } from '@/components/ui/useConfirm';
import { type Event, eventHostCount, eventPath, EventType, isOfficialOrClub } from '@/models/event';
import { hasPermission, Permission } from '@/models/permissions';
import type { User } from '@/models/user';

import { EventHostSection } from '../EventHostSection';
import { eventMemberSectionFlags } from '../eventMemberFlags';
import { isPricedQuestion } from '../orderTotal';
import type { RsvpQuestionDraft } from '../rsvpQuestions';
import { withDescriptionTemplate } from './descriptionTemplate';
import { EventFormBasics } from './EventFormBasics';
import { EventFormDetails } from './EventFormDetails';
import { EventFormLinks, EventFormMoney } from './EventFormLinksAndCost';
import { EventFormPhoto } from './EventFormPhoto';
import { EventFormQuestions } from './EventFormQuestions';
import { EventFormRsvp } from './EventFormRsvp';
import { EventFormSlug } from './EventFormSlug';
import { EventFormTags } from './EventFormTags';
import { officialExtras } from './officialQuestions';
import { typeDefaults } from './typeDefaults';
import { validateEventForm } from './validateEventForm';

interface Props {
  existing?: Event;
  initial?: Partial<EventFormValues>;
  onCreated?: (event: Event) => Promise<void>;
}

// Field → section map. Drives which CollapsibleCard opens on validation
// errors — keeping it in one place makes it easy to audit which fields
// surface where.
const DETAILS_FIELDS: readonly (keyof EventFormValues)[] = [
  'slug',
  'description',
  'visibility',
  'eventType',
  'invitePermission',
];
const RSVP_FIELDS: readonly (keyof EventFormValues)[] = [
  'rsvpEnabled',
  'allowPlusOnes',
  'maxAttendees',
  'rsvpDeadline',
];
const LINK_FIELDS: readonly (keyof EventFormValues)[] = [
  'whatsappLink',
  'partifulLink',
  'otherLink',
];

function countFilled(values: EventFormValues, fields: readonly (keyof EventFormValues)[]) {
  return fields.filter((k) => {
    const v = values[k];
    return typeof v === 'string' && v.trim().length > 0;
  }).length;
}

function hasAnyError(
  errors: Partial<Record<keyof EventFormValues, string>>,
  fields: readonly (keyof EventFormValues)[],
) {
  return fields.some((k) => errors[k]);
}

export function EventForm({ existing, initial, onCreated }: Props) {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const canTagOfficial = hasPermission(user, Permission.TagOfficialEvent);
  const canTagAnyClub = hasPermission(user, Permission.TagClubEvent);
  const repClubIds = user?.repClubIds ?? [];
  const canTagClub = canTagAnyClub || repClubIds.length > 0;
  const existingClubId = existing?.club?.id;
  const allowedClubIds = canTagAnyClub
    ? null
    : [...repClubIds, ...(existingClubId ? [existingClubId] : [])];
  const formRef = useRef<HTMLFormElement | null>(null);

  const [values, setValues] = useState<EventFormValues>(() => {
    if (existing) return eventToFormValues(existing);
    const base = { ...emptyEventFormValues(), ...initial };
    return { ...base, ...typeDefaults(base.eventType) };
  });
  const [coHosts, setCoHosts] = useState<MemberSearchResult[]>([]);
  // On edit, pre-run validation so issues in the loaded values (e.g. a stale
  // draft whose start is now in the past) are visible immediately instead of
  // waiting for the first save attempt.
  const [errors, setErrors] = useState<Partial<Record<keyof EventFormValues, string>>>(() =>
    existing
      ? validateEventForm(
          eventToFormValues(existing),
          existing.startDatetime ? existing.startDatetime.toISOString() : null,
          existing.slug,
        )
      : {},
  );
  const [serverError, setServerError] = useState<string | null>(null);
  const [pendingPhoto, setPendingPhoto] = useState<Blob | null>(null);
  const pendingPhotoUrl = useMemo(
    () => (pendingPhoto ? URL.createObjectURL(pendingPhoto) : null),
    [pendingPhoto],
  );
  useEffect(() => {
    if (!pendingPhotoUrl) return;
    return () => {
      URL.revokeObjectURL(pendingPhotoUrl);
    };
  }, [pendingPhotoUrl]);
  // Buffered poll options — create-flow only. On submit we fire create-event
  // then POST the poll. If the poll POST fails we still land on the new
  // event's detail page and the host can retry from there.
  const [bufferedPollOptions, setBufferedPollOptions] = useState<Date[] | null>(null);
  const [rsvpQuestions, setRsvpQuestions] = useState<RsvpQuestionDraft[]>(
    () => existing?.rsvpQuestions ?? [],
  );
  const [savedRsvpQuestions, setSavedRsvpQuestions] = useState<RsvpQuestionDraft[]>(
    () => existing?.rsvpQuestions ?? [],
  );

  const create = useCreateEvent();
  const update = useUpdateEvent(existing?.id ?? '');
  const uploadPhoto = useUploadEventPhoto();
  const { confirm, element: confirmElement } = useConfirm();
  const { data: templates } = useEventDescriptionTemplates(
    !existing && (canTagOfficial || canTagClub),
  );
  const { data: officialDefaults } = useOfficialEventDefaults(canTagOfficial);

  const saving = create.isPending || update.isPending || uploadPhoto.isPending;
  const isDraft = values.status === 'draft';

  const pendingOfficialPrefill = useRef(!existing && initial?.eventType === EventType.Official);
  useEffect(() => {
    if (!pendingOfficialPrefill.current || !officialDefaults || !templates) return;
    pendingOfficialPrefill.current = false;
    const extras = officialExtras(officialDefaults, true, values.cashappLink);
    setRsvpQuestions(extras.questions);
    setValues((v) => withDescriptionTemplate({ ...v, ...extras.values }, templates));
  }, [officialDefaults, templates, values.cashappLink]);

  function patch(input: Partial<EventFormValues>) {
    let p = input;
    if (p.eventType !== undefined && p.eventType !== values.eventType) {
      pendingOfficialPrefill.current = false;
      if (officialDefaults) {
        const official = p.eventType === EventType.Official;
        const extras = officialExtras(officialDefaults, official, values.cashappLink);
        setRsvpQuestions(extras.questions);
        p = { ...p, ...extras.values };
      }
    }
    setValues((v) => {
      const next = { ...v, ...p };
      if (existing || (!('eventType' in p) && !('eventFormat' in p))) return next;
      return withDescriptionTemplate(next, templates);
    });
  }

  function showFieldErrors(errs: Partial<Record<keyof EventFormValues, string>>) {
    setErrors(errs);
    // Let the sections open first (via forceOpen), then scroll to the
    // first invalid field.
    requestAnimationFrame(() => {
      const firstInvalid = formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]');
      firstInvalid?.scrollIntoView({ block: 'center', behavior: 'smooth' });
      firstInvalid?.focus();
    });
  }

  async function submit(nextStatus: 'active' | 'draft') {
    setServerError(null);
    const timeLocked = !!existing?.hasPoll && !existing.startDatetime;
    const coHostIds = coHosts.map((m) => m.id);
    const merged: EventFormValues = {
      ...values,
      coHostIds,
      status: nextStatus,
    };
    const errs = validateEventForm(
      merged,
      existing?.startDatetime ? existing.startDatetime.toISOString() : undefined,
      existing?.slug,
    );
    if (Object.keys(errs).length > 0) {
      showFieldErrors(errs);
      return;
    }
    setErrors({});
    try {
      if (existing) {
        // While a poll is active, the poll owns the time, so start/end/tbd are
        // omitted (backend rejects those edits).
        // On edit, omit coHostIds so the backend preserves existing invites/co-hosts.
        // An unchanged slug is omitted so legacy slugs that fail today's format still save.
        const {
          coHostIds: _c,
          slug,
          clubId,
          startDatetime,
          endDatetime,
          datetimeTbd,
          ...rest
        } = merged;
        // The club is sent only when it changed or the event just became a club event; the server clears it for other types.
        const clubChanged =
          merged.eventType === EventType.Club &&
          (existing.eventType !== EventType.Club || clubId !== (existing.club?.id ?? ''));
        const patchBody: Partial<EventFormValues> = {
          ...rest,
          ...(clubChanged ? { clubId } : {}),
          ...(timeLocked ? {} : { startDatetime, endDatetime, datetimeTbd }),
          ...(slug === existing.slug ? {} : { slug }),
        };
        let saved: Event;
        try {
          saved = await update.mutateAsync(patchBody);
        } catch (err) {
          if (!hasErrorCode(err, Code.Event.WouldRemoveNonMembers)) throw err;
          const count = getErrorParams(err, Code.Event.WouldRemoveNonMembers)?.count;
          const message =
            count === 1
              ? "1 non-member is rsvp'd or waitlisted on this event — turning this off will remove them and email them that they've been removed."
              : `${String(count)} non-members are rsvp'd or waitlisted on this event — turning this off will remove them and email them that they've been removed.`;
          const ok = await confirm({
            title: 'remove non-members?',
            message,
            confirmLabel: 'remove them',
            destructive: true,
          });
          if (!ok) return;
          saved = await update.mutateAsync({ ...patchBody, force: true });
        }
        // The server adds the official questions when an event becomes official with none.
        const becameOfficial =
          existing.eventType !== EventType.Official && saved.eventType === EventType.Official;
        const expected = becameOfficial
          ? [...savedRsvpQuestions, ...saved.rsvpQuestions.slice(savedRsvpQuestions.length)]
          : savedRsvpQuestions;
        try {
          const synced = await syncEventRsvpQuestions(existing.id, rsvpQuestions, expected);
          setRsvpQuestions(synced);
          setSavedRsvpQuestions(synced);
        } catch (err) {
          setServerError(extractEventError(err));
          return;
        }
        if (nextStatus === 'draft') toast.success('saved draft');
        void navigate(eventPath(saved));
        return;
      }
      const created = await create.mutateAsync({ ...merged, rsvpQuestions });
      if (pendingPhoto) {
        try {
          await uploadPhoto.mutateAsync({ eventId: created.id, blob: pendingPhoto });
        } catch {
          // Event saved; only the photo failed. Surface it so the host knows
          // to re-add it from edit instead of the photo silently vanishing.
          toast.error("event saved, but the photo didn't upload — add it again from edit");
        }
      }
      if (bufferedPollOptions && bufferedPollOptions.length >= 2) {
        try {
          await apiClient.post(`/api/community/events/${created.id}/poll/`, {
            options: bufferedPollOptions.map((d) => d.toISOString()),
          });
        } catch {
          toast.error("event saved, but couldn't create the poll — try from the event page");
        }
      }
      await onCreated?.(created);
      if (nextStatus === 'draft') toast.success('saved draft');
      void navigate(eventPath(created));
    } catch (err) {
      const slugError = getFieldError(err, 'slug');
      if (slugError) showFieldErrors({ slug: slugError });
      else setServerError(extractEventError(err));
    }
  }

  async function onCropPhoto(blob: Blob) {
    if (existing) {
      await uploadPhoto.mutateAsync({ eventId: existing.id, blob });
    } else {
      setPendingPhoto(blob);
    }
  }

  // Summary helpers — small labels shown on collapsed section headers so the
  // user sees what's already filled without expanding.
  const detailsFilled = values.description.trim().length > 0;
  const linkCount = countFilled(values, LINK_FIELDS);
  const moneyFilled =
    values.price.trim().length > 0 ||
    values.priceNote.trim().length > 0 ||
    values.venmoLink.trim().length > 0 ||
    values.cashappLink.trim().length > 0 ||
    values.zelleInfo.trim().length > 0;
  const hostsCount = existing ? eventHostCount(existing) : coHosts.length;

  // Enter must never implicitly submit (#1496) — saving is button-only.
  // Listener (not JSX onKeyDown) so the form stays a non-interactive element
  // under jsx-a11y; old WebKit marks IME with keyCode 229 while isComposing is false.
  useEffect(() => {
    const form = formRef.current;
    if (!form) return;
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target;
      if (!(target instanceof Element)) return;
      const keyCode = Reflect.get(e, 'keyCode');
      if (
        e.key === 'Enter' &&
        !(e.isComposing || keyCode === 229) &&
        target.closest('form') === form &&
        target.matches('input, select')
      ) {
        e.preventDefault();
      }
    };
    form.addEventListener('keydown', onKeyDown);
    return () => {
      form.removeEventListener('keydown', onKeyDown);
    };
  }, []);

  return (
    <form
      ref={formRef}
      onSubmit={(e) => {
        e.preventDefault();
        void submit('active');
      }}
      className="flex flex-col gap-6 lg:flex-row lg:items-start lg:gap-4"
    >
      {/* Sticky at top-[89px] (= header 57px + py-8 32px) so it pins with no
          scroll-up drift. Height is 100vh minus twice that offset so the flex
          box centers the photo on the true viewport middle (89 + (100vh-178)/2
          = 50vh), not the middle of the space below the header. */}
      <div className="lg:sticky lg:top-[89px] lg:flex lg:h-[calc(100vh-178px)] lg:w-full lg:flex-1 lg:items-center lg:justify-center lg:self-start">
        <div className="mx-auto w-full max-w-md">
          <EventFormPhoto
            photoUrl={existing?.photoUrl ?? pendingPhotoUrl ?? ''}
            photoUpdatedAt={existing?.photoUpdatedAt ?? null}
            onCrop={onCropPhoto}
            disabled={saving}
          />
        </div>
      </div>

      <div className="flex w-full min-w-0 flex-col gap-4 lg:max-w-3xl lg:flex-1">
        <EventFormBasics
          values={values}
          onChange={patch}
          errors={errors}
          canTagOfficial={canTagOfficial}
          canTagClub={canTagClub}
          allowedClubIds={allowedClubIds}
          timeLocked={!!existing?.hasPoll && !existing.startDatetime}
          existingEventId={existing?.id}
          existingHasPoll={!!existing?.hasPoll}
          bufferedPollOptions={bufferedPollOptions}
          onBufferPoll={setBufferedPollOptions}
        />

        <CollapsibleCard
          title="hosts"
          summary={
            hostsCount > 0
              ? `${String(hostsCount)} ${hostsCount === 1 ? 'person' : 'people'}`
              : undefined
          }
        >
          {existing ? (
            <ExistingEventHosts event={existing} user={user} />
          ) : (
            <MemberPicker
              label="co-hosts"
              selected={coHosts}
              onChange={setCoHosts}
              excludeIds={user ? [user.id] : []}
              hint="co-hosts get an invite — once they accept, they can edit the event and manage rsvps"
            />
          )}
        </CollapsibleCard>

        <CollapsibleCard
          title="details"
          summary={detailsFilled ? 'filled in' : undefined}
          error={hasAnyError(errors, DETAILS_FIELDS) ? 'needs attention' : undefined}
          forceOpen={hasAnyError(errors, DETAILS_FIELDS)}
        >
          <div className="flex flex-col gap-4">
            {existing ? (
              <EventFormSlug slug={values.slug} onChange={patch} error={errors.slug} />
            ) : null}
            <EventFormDetails
              values={values}
              onChange={patch}
              errors={errors}
              typeLocked={isOfficialOrClub(values.eventType)}
            />
          </div>
        </CollapsibleCard>

        <CollapsibleCard
          title="tags"
          summary={
            values.tagIds.length > 0
              ? `${String(values.tagIds.length)} tag${values.tagIds.length === 1 ? '' : 's'}`
              : undefined
          }
        >
          <EventFormTags values={values} onChange={patch} />
        </CollapsibleCard>

        <CollapsibleCard
          title="rsvp"
          summary={values.rsvpEnabled ? 'enabled' : undefined}
          error={hasAnyError(errors, RSVP_FIELDS) ? 'needs attention' : undefined}
          forceOpen={hasAnyError(errors, RSVP_FIELDS)}
        >
          <EventFormRsvp values={values} onChange={patch} errors={errors} />
        </CollapsibleCard>

        <CollapsibleCard
          title="questions"
          summary={
            rsvpQuestions.length > 0
              ? `${String(rsvpQuestions.length)} question${rsvpQuestions.length === 1 ? '' : 's'}`
              : undefined
          }
        >
          <EventFormQuestions
            rsvpEnabled={values.rsvpEnabled}
            questions={rsvpQuestions}
            onQuestionsChange={setRsvpQuestions}
          />
        </CollapsibleCard>

        <CollapsibleCard
          title="links"
          summary={
            linkCount > 0 ? `${String(linkCount)} link${linkCount === 1 ? '' : 's'}` : undefined
          }
          error={hasAnyError(errors, LINK_FIELDS) ? 'needs attention' : undefined}
          forceOpen={hasAnyError(errors, LINK_FIELDS)}
        >
          <EventFormLinks values={values} onChange={patch} errors={errors} />
        </CollapsibleCard>

        <CollapsibleCard title="money" summary={moneyFilled ? 'added' : undefined}>
          <EventFormMoney
            values={values}
            onChange={patch}
            errors={errors}
            optionsPriced={rsvpQuestions.some(isPricedQuestion)}
          />
        </CollapsibleCard>

        {serverError ? (
          <p
            role="alert"
            className="border-destructive-border bg-destructive-subtle text-destructive rounded-[var(--radius-md)] border p-3 text-sm"
          >
            {serverError}
          </p>
        ) : null}

        <div className="bg-background fixed inset-x-0 bottom-0 z-50 flex flex-row gap-2 px-4 py-3 sm:static sm:z-auto sm:mx-0 sm:justify-end sm:bg-transparent sm:p-0 sm:pt-2">
          <Button
            variant="secondary"
            onClick={() => void navigate(-1)}
            disabled={saving}
            type="button"
            className="flex-1"
          >
            cancel
          </Button>
          {!existing || isDraft ? (
            <Button
              variant="secondary"
              onClick={() => void submit('draft')}
              disabled={saving}
              type="button"
              className="flex-1"
            >
              save
            </Button>
          ) : null}
          <Button type="submit" disabled={saving} className="flex-1">
            {saving ? 'saving…' : !existing || isDraft ? 'publish' : 'save'}
          </Button>
        </div>
      </div>
      {confirmElement}
    </form>
  );
}

function ExistingEventHosts({ event, user }: { event: Event; user: User | null }) {
  const { isHostOrEventManager, canEdit } = eventMemberSectionFlags(event, user);
  return (
    <EventHostSection
      event={event}
      isHostOrEventManager={isHostOrEventManager}
      canEdit={canEdit}
      viewerId={user?.id ?? null}
    />
  );
}
