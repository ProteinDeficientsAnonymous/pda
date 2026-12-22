import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import type { MembershipStatusValue } from '@/models/user';

import { hasErrorCode } from './apiErrors';
import { type AttendedEvent, mapAttendedEvent, type WireAttendedEvent } from './attendedEvents';
import { apiClient } from './client';
import type { RejectionReason } from './rejectionEmail';
import type { components } from './types.gen';
import { Code } from './validationCodes.gen';

export type JoinQuestionType = components['schemas']['JoinFormQuestionType'];
export const DEFAULT_JOIN_QUESTION_TYPE: JoinQuestionType = 'text';
export type JoinAnswer = string | string[];

export interface JoinQuestion {
  id: string;
  label: string;
  fieldType: JoinQuestionType;
  options: string[];
  required: boolean;
  displayOrder: number;
  /** Built-in question owned by another admin screen (the clubs question); not editable here. */
  managed: boolean;
}

interface WireQuestion {
  id: string;
  label: string;
  field_type: JoinQuestionType;
  options?: string[];
  required?: boolean;
  display_order: number;
  managed?: boolean;
}

async function fetchJoinQuestions(): Promise<JoinQuestion[]> {
  const { data } = await apiClient.get<WireQuestion[]>('/api/community/join-form/');
  return data.map(fromWire).sort((a, b) => a.displayOrder - b.displayOrder);
}

export function useJoinQuestions() {
  return useQuery({ queryKey: ['join-questions'], queryFn: fetchJoinQuestions });
}

export interface SubmitJoinRequestPayload {
  firstName: string;
  lastName: string;
  phoneNumber: string;
  email: string;
  answers: Record<string, JoinAnswer>;
  smsConsent: boolean;
  guidelinesConsent: boolean;
  website: string;
}

export class AlreadyHasAccountError extends Error {
  constructor() {
    super('already_has_account');
    this.name = 'AlreadyHasAccountError';
  }
}

export class PendingJoinRequestError extends Error {
  constructor() {
    super('pending_join_request');
    this.name = 'PendingJoinRequestError';
  }
}

export function useSubmitJoinRequest() {
  return useMutation({
    mutationFn: async (payload: SubmitJoinRequestPayload) => {
      try {
        await apiClient.post('/api/community/join-request/', {
          first_name: payload.firstName,
          last_name: payload.lastName,
          phone_number: payload.phoneNumber,
          email: payload.email,
          answers: payload.answers,
          sms_consent: payload.smsConsent,
          guidelines_consent: payload.guidelinesConsent,
          website: payload.website,
        });
      } catch (err) {
        // A phone collision means this person already has an account — send
        // them to login. An email collision (or any other error) stays on the
        // form so they can correct it.
        if (
          hasErrorCode(err, Code.JoinRequest.PhoneAlreadyInvited) ||
          hasErrorCode(err, Code.JoinRequest.PhoneAlreadyTentative)
        ) {
          throw new AlreadyHasAccountError();
        }
        if (hasErrorCode(err, Code.JoinRequest.PhoneAlreadyPending)) {
          throw new PendingJoinRequestError();
        }
        throw err;
      }
    },
  });
}

// --- phone check -----------------------------------------------------------

export type CheckPhoneStatus = 'member' | 'pending' | 'unknown';

export async function checkPhone(phoneNumber: string): Promise<CheckPhoneStatus> {
  const { data } = await apiClient.post<{ status: CheckPhoneStatus }>(
    '/api/community/check-phone/',
    { phone_number: phoneNumber },
  );
  return data.status;
}

// --- admin ------------------------------------------------------------------

export const JoinRequestStatus = {
  PENDING: 'pending',
  TENTATIVE: 'tentative',
  APPROVED: 'approved',
  REJECTED: 'rejected',
  CLOSED: 'closed',
} as const;
export type JoinRequestStatus = (typeof JoinRequestStatus)[keyof typeof JoinRequestStatus];

/** Vetter decision events for PATCH /join-requests/{id}/ */
export const JoinRequestDecisionEvent = {
  MARK_TENTATIVE: 'mark_tentative',
  APPROVE: 'approve',
  REJECT: 'reject',
} as const;
export type JoinRequestDecisionEvent =
  (typeof JoinRequestDecisionEvent)[keyof typeof JoinRequestDecisionEvent];

export interface JoinRequestAnswer {
  questionId: string;
  label: string;
  answer: JoinAnswer;
}

export interface RsvpBreakdown {
  attendedOfficial: number;
  attendedClub: number;
  upcomingOfficial: number;
  upcomingClub: number;
}

export interface JoinRequestRsvpEvent {
  eventId: string;
  title: string;
  startDatetime: string | null;
}

export interface JoinRequestSummary {
  id: string;
  fullName: string;
  phoneNumber: string;
  email: string;
  answers: JoinRequestAnswer[];
  submittedAt: string;
  status: JoinRequestStatus;
  userId: string | null;
  previouslyArchived: boolean;
  previousArchive: PreviousArchive | null;
  emailArchive: PreviousArchive | null;
  previouslyRejected: boolean;
  previousRejection: PreviousRejection | null;
  statusChangedAt: string | null;
  statusChangedByName: string | null;
  approvedViaEventId: string | null;
  approvedViaEventTitle: string | null;
  rejectionReason: RejectionReason | null;
  rejectionNote: string;
  onboardedAt: string | null;
  userHasJoinedWhatsapp: boolean;
  alreadyInWhatsapp: boolean;
  rsvpBreakdown: RsvpBreakdown;
  rsvpEvents: JoinRequestRsvpEvent[];
  attendedEvents: AttendedEvent[];
}

export interface PreviousArchive {
  archivedAt: string | null;
  archivedByName: string | null;
  pausedStatus: MembershipStatusValue | null;
}

interface WirePreviousArchive {
  archived_at?: string | null;
  archived_by_name?: string | null;
  paused_status?: MembershipStatusValue | null;
}

export interface PreviousRejection {
  statusChangedAt: string | null;
  statusChangedByName: string | null;
  rejectionReason: RejectionReason | null;
  rejectionNote: string;
}

interface WirePreviousRejection {
  status_changed_at?: string | null;
  status_changed_by_name?: string | null;
  rejection_reason?: RejectionReason | '';
  rejection_note?: string;
}

function mapPreviousRejection(w: WirePreviousRejection): PreviousRejection {
  return {
    statusChangedAt: w.status_changed_at ?? null,
    statusChangedByName: w.status_changed_by_name ?? null,
    rejectionReason: w.rejection_reason === '' ? null : (w.rejection_reason ?? null),
    rejectionNote: w.rejection_note ?? '',
  };
}

interface WireAnswer {
  question_id: string;
  label: string;
  answer: JoinAnswer;
}

interface WireRsvpEvent {
  event_id: string;
  title: string;
  start_datetime: string | null;
}

interface WireJoinRequest {
  id: string;
  full_name: string;
  phone_number: string;
  email?: string;
  answers: WireAnswer[];
  submitted_at: string;
  status: JoinRequestStatus;
  user_id: string | null;
  previously_archived?: boolean;
  previous_archive?: WirePreviousArchive | null;
  email_archive?: WirePreviousArchive | null;
  previously_rejected?: boolean;
  previous_rejection?: WirePreviousRejection | null;
  status_changed_at?: string | null;
  status_changed_by_name?: string | null;
  approved_via_event_id?: string | null;
  approved_via_event_title?: string | null;
  rejection_reason?: RejectionReason | '';
  rejection_note?: string;
  onboarded_at?: string | null;
  user_has_joined_whatsapp?: boolean;
  already_in_whatsapp?: boolean;
  attended_official_count?: number;
  attended_club_count?: number;
  upcoming_official_count?: number;
  upcoming_club_count?: number;
  rsvp_events?: WireRsvpEvent[];
  attended_events?: WireAttendedEvent[];
}

function mapPreviousArchive(w: WirePreviousArchive): PreviousArchive {
  return {
    archivedAt: w.archived_at ?? null,
    archivedByName: w.archived_by_name ?? null,
    pausedStatus: w.paused_status ?? null,
  };
}

function mapJoinRequest(w: WireJoinRequest): JoinRequestSummary {
  return {
    id: w.id,
    fullName: w.full_name,
    phoneNumber: w.phone_number,
    email: w.email ?? '',
    answers: w.answers.map((a) => ({
      questionId: a.question_id,
      label: a.label,
      answer: a.answer,
    })),
    submittedAt: w.submitted_at,
    status: w.status,
    userId: w.user_id,
    previouslyArchived: w.previously_archived ?? false,
    previousArchive: w.previous_archive ? mapPreviousArchive(w.previous_archive) : null,
    emailArchive: w.email_archive ? mapPreviousArchive(w.email_archive) : null,
    previouslyRejected: w.previously_rejected ?? false,
    previousRejection: w.previous_rejection ? mapPreviousRejection(w.previous_rejection) : null,
    statusChangedAt: w.status_changed_at ?? null,
    statusChangedByName: w.status_changed_by_name ?? null,
    approvedViaEventId: w.approved_via_event_id ?? null,
    approvedViaEventTitle: w.approved_via_event_title ?? null,
    rejectionReason: w.rejection_reason === '' ? null : (w.rejection_reason ?? null),
    rejectionNote: w.rejection_note ?? '',
    onboardedAt: w.onboarded_at ?? null,
    userHasJoinedWhatsapp: w.user_has_joined_whatsapp ?? false,
    alreadyInWhatsapp: w.already_in_whatsapp ?? false,
    rsvpBreakdown: {
      attendedOfficial: w.attended_official_count ?? 0,
      attendedClub: w.attended_club_count ?? 0,
      upcomingOfficial: w.upcoming_official_count ?? 0,
      upcomingClub: w.upcoming_club_count ?? 0,
    },
    rsvpEvents: (w.rsvp_events ?? []).map((e) => ({
      eventId: e.event_id,
      title: e.title,
      startDatetime: e.start_datetime,
    })),
    attendedEvents: (w.attended_events ?? []).map(mapAttendedEvent),
  };
}

export function useJoinRequests() {
  return useQuery({
    queryKey: ['join-requests'],
    queryFn: async () => {
      const { data } = await apiClient.get<WireJoinRequest[]>('/api/community/join-requests/');
      return data.map(mapJoinRequest);
    },
  });
}

// --- join-form question admin -------------------------------------------

export interface JoinQuestionInput {
  label: string;
  fieldType: JoinQuestionType;
  options: string[];
  required: boolean;
}

function fromWire(w: WireQuestion): JoinQuestion {
  return {
    id: w.id,
    label: w.label,
    fieldType: w.field_type,
    options: w.options ?? [],
    required: w.required ?? false,
    displayOrder: w.display_order,
    managed: w.managed ?? false,
  };
}

export function useCreateJoinQuestion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: JoinQuestionInput) => {
      const { data } = await apiClient.post<WireQuestion>('/api/community/join-form/questions/', {
        label: input.label,
        field_type: input.fieldType,
        options: input.options,
        required: input.required,
      });
      return fromWire(data);
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['join-questions'] });
    },
  });
}

export function useUpdateJoinQuestion(questionId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: JoinQuestionInput) => {
      // Backend PATCH has PUT semantics — send all fields every time.
      const { data } = await apiClient.patch<WireQuestion>(
        `/api/community/join-form/questions/${questionId}/`,
        {
          label: input.label,
          field_type: input.fieldType,
          options: input.options,
          required: input.required,
        },
      );
      return fromWire(data);
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['join-questions'] });
    },
  });
}

export function useDeleteJoinQuestion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (questionId: string) => {
      await apiClient.delete(`/api/community/join-form/questions/${questionId}/`);
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['join-questions'] });
    },
  });
}

export function useReorderJoinQuestions() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (questionIds: string[]) => {
      const { data } = await apiClient.put<WireQuestion[]>(
        '/api/community/join-form/questions/order/',
        { question_ids: questionIds },
      );
      return data.map(fromWire);
    },
    onSuccess: (ordered) => {
      qc.setQueryData(['join-questions'], ordered);
    },
  });
}

export interface JoinRequestDecision {
  id: string;
  fullName: string;
  firstName: string;
  phoneNumber: string;
  status: JoinRequestStatus;
  /** Present when the decision provisioned a login — tentative, or a new/reactivated member. */
  magicLinkToken: string | null;
  userId: string | null;
}

interface WireDecision {
  id: string;
  first_name: string;
  full_name: string;
  phone_number: string;
  status: JoinRequestStatus;
  magic_link_token: string | null;
  user_id: string | null;
}

export function useDecideJoinRequest() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (args: {
      id: string;
      event: JoinRequestDecisionEvent;
      rejectionReason?: RejectionReason | null;
      rejectionNote?: string;
    }) => {
      const { data } = await apiClient.patch<WireDecision>(
        `/api/community/join-requests/${args.id}/`,
        {
          event: args.event,
          rejection_reason: args.rejectionReason ?? '',
          rejection_note: args.rejectionNote ?? '',
        },
      );
      return {
        id: data.id,
        fullName: data.full_name,
        firstName: data.first_name,
        phoneNumber: data.phone_number,
        status: data.status,
        magicLinkToken: data.magic_link_token,
        userId: data.user_id,
      } satisfies JoinRequestDecision;
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['join-requests'] });
    },
  });
}

export function useUnrejectJoinRequest() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await apiClient.patch(`/api/community/join-requests/${id}/unreject/`);
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['join-requests'] });
    },
  });
}

export function useResendMagicLink() {
  return useMutation({
    mutationFn: async (id: string) => {
      const { data } = await apiClient.post<WireDecision>(
        `/api/community/join-requests/${id}/resend-magic-link/`,
      );
      return {
        id: data.id,
        fullName: data.full_name,
        firstName: data.first_name,
        phoneNumber: data.phone_number,
        status: data.status,
        magicLinkToken: data.magic_link_token,
        userId: data.user_id,
      } satisfies JoinRequestDecision;
    },
  });
}
