import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { queryWrapper } from '@/test/render';

import {
  AlreadyHasAccountError,
  PendingJoinRequestError,
  useJoinQuestions,
  useJoinRequests,
  useSubmitJoinRequest,
} from './join';

vi.mock('@/api/client');

const mockedGet = vi.mocked(apiClient.get);
const mockedPost = vi.mocked(apiClient.post);

/** Create an axios-style error with a given HTTP status. */
function makeAxiosError(status: number, data: Record<string, unknown> = {}): Error {
  return Object.assign(new Error(`HTTP ${status}`), {
    isAxiosError: true,
    response: { status, data },
  });
}

beforeEach(() => {
  vi.clearAllMocks();
});

// ---------------------------------------------------------------------------
// useJoinQuestions
// ---------------------------------------------------------------------------

describe('useJoinQuestions', () => {
  it('maps questions, defaults optional fields, and sorts by display order', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'q2',
          label: 'which clubs?',
          field_type: 'checkbox',
          options: ['book club'],
          required: true,
          display_order: 2,
          managed: true,
        },
        { id: 'q1', label: 'why join?', field_type: 'text', display_order: 1 },
      ],
    });

    const { result } = renderHook(() => useJoinQuestions(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(mockedGet).toHaveBeenCalledWith('/api/community/join-form/');
    expect(result.current.data).toEqual([
      {
        id: 'q1',
        label: 'why join?',
        fieldType: 'text',
        options: [],
        required: false,
        displayOrder: 1,
        managed: false,
      },
      {
        id: 'q2',
        label: 'which clubs?',
        fieldType: 'checkbox',
        options: ['book club'],
        required: true,
        displayOrder: 2,
        managed: true,
      },
    ]);
  });
});

// ---------------------------------------------------------------------------
// useJoinRequests (admin list)
// ---------------------------------------------------------------------------

describe('useJoinRequests', () => {
  it('returns mapped list of join requests on success', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'jr-1',
          full_name: 'Alex Smith',
          phone_number: '+12125551234',
          answers: [{ question_id: 'q-1', label: 'Why join?', answer: 'Community' }],
          submitted_at: '2024-04-01T09:00:00Z',
          status: 'pending',
          user_id: null,
          previously_archived: false,
        },
      ],
    });

    const { result } = renderHook(() => useJoinRequests(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual([
      {
        id: 'jr-1',
        fullName: 'Alex Smith',
        phoneNumber: '+12125551234',
        email: '',
        answers: [{ questionId: 'q-1', label: 'Why join?', answer: 'Community' }],
        submittedAt: '2024-04-01T09:00:00Z',
        status: 'pending',
        userId: null,
        previouslyArchived: false,
        previousArchive: null,
        emailArchive: null,
        previouslyRejected: false,
        previousRejection: null,
        statusChangedAt: null,
        statusChangedByName: null,
        approvedViaEventId: null,
        approvedViaEventTitle: null,
        rejectionReason: null,
        rejectionNote: '',
        onboardedAt: null,
        userHasJoinedWhatsapp: false,
        alreadyInWhatsapp: false,
        rsvpBreakdown: {
          attendedOfficial: 0,
          attendedClub: 0,
          upcomingOfficial: 0,
          upcomingClub: 0,
        },
        rsvpEvents: [],
        attendedEvents: [],
      },
    ]);

    expect(mockedGet).toHaveBeenCalledWith('/api/community/join-requests/');
  });

  it('maps rsvp_events from the wire', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'jr-3',
          full_name: 'Sam Rivera',
          phone_number: '+12125550111',
          answers: [],
          submitted_at: '2024-04-01T09:00:00Z',
          status: 'tentative',
          user_id: 'user-3',
          rsvp_events: [
            { event_id: 'evt-1', title: 'Potluck', start_datetime: '2026-03-01T18:00:00Z' },
          ],
        },
      ],
    });

    const { result } = renderHook(() => useJoinRequests(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.[0]?.rsvpEvents).toEqual([
      { eventId: 'evt-1', title: 'Potluck', startDatetime: '2026-03-01T18:00:00Z' },
    ]);
  });

  it('maps previous_rejection from the wire', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'jr-5',
          full_name: 'Lee Park',
          phone_number: '+12125550333',
          answers: [],
          submitted_at: '2024-04-01T09:00:00Z',
          status: 'pending',
          user_id: null,
          previous_rejection: {
            status_changed_at: '2023-11-02T18:00:00Z',
            status_changed_by_name: 'Sam Vettor',
            rejection_reason: '',
            rejection_note: '',
          },
        },
      ],
    });

    const { result } = renderHook(() => useJoinRequests(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.[0]?.previousRejection).toEqual({
      statusChangedAt: '2023-11-02T18:00:00Z',
      statusChangedByName: 'Sam Vettor',
      rejectionReason: null,
      rejectionNote: '',
    });
  });

  it('maps previous_archive from the wire and fills missing fields with null', async () => {
    const wire = {
      full_name: 'Lee Park',
      phone_number: '+12125550333',
      answers: [],
      submitted_at: '2024-04-01T09:00:00Z',
      status: 'pending',
      user_id: null,
    };
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          ...wire,
          id: 'jr-6',
          previous_archive: {
            archived_at: '2023-08-01T12:00:00Z',
            archived_by_name: 'Sam Vettor',
            paused_status: 'attendance_paused',
          },
          previous_rejection: {},
        },
        {
          ...wire,
          id: 'jr-7',
          previous_archive: {},
          email_archive: { paused_status: 'guidelines_paused' },
        },
      ],
    });

    const { result } = renderHook(() => useJoinRequests(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.[0]?.previousArchive).toEqual({
      archivedAt: '2023-08-01T12:00:00Z',
      archivedByName: 'Sam Vettor',
      pausedStatus: 'attendance_paused',
    });
    expect(result.current.data?.[0]?.previousRejection).toEqual({
      statusChangedAt: null,
      statusChangedByName: null,
      rejectionReason: null,
      rejectionNote: '',
    });
    expect(result.current.data?.[1]?.previousArchive).toEqual({
      archivedAt: null,
      archivedByName: null,
      pausedStatus: null,
    });
    expect(result.current.data?.[1]?.emailArchive).toEqual({
      archivedAt: null,
      archivedByName: null,
      pausedStatus: 'guidelines_paused',
    });
  });

  it('maps attended_events from the wire', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'jr-4',
          full_name: 'Jo Diaz',
          phone_number: '+12125550222',
          answers: [],
          submitted_at: '2024-04-01T09:00:00Z',
          status: 'pending',
          user_id: null,
          attended_events: [
            {
              event_id: 'evt-2',
              title: 'Community Hang',
              start_datetime: '2026-02-01T18:00:00Z',
              event_type: 'community',
            },
          ],
        },
      ],
    });

    const { result } = renderHook(() => useJoinRequests(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.[0]?.attendedEvents).toEqual([
      {
        eventId: 'evt-2',
        title: 'Community Hang',
        startDatetime: new Date('2026-02-01T18:00:00Z'),
        eventType: 'community',
      },
    ]);
  });

  it('maps the rsvp breakdown buckets from the wire', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'jr-2',
          full_name: 'Kim Rivera',
          phone_number: '+12125550000',
          answers: [],
          submitted_at: '2024-04-01T09:00:00Z',
          status: 'pending',
          user_id: 'user-9',
          attended_official_count: 4,
          attended_club_count: 2,
          upcoming_official_count: 1,
          upcoming_club_count: 3,
        },
      ],
    });

    const { result } = renderHook(() => useJoinRequests(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toHaveLength(1);
    expect(result.current.data?.[0]?.rsvpBreakdown).toEqual({
      attendedOfficial: 4,
      attendedClub: 2,
      upcomingOfficial: 1,
      upcomingClub: 3,
    });
  });

  it('surfaces a 403 error distinctly when the user lacks permission', async () => {
    const forbidden = makeAxiosError(403, { detail: 'Permission denied' });
    mockedGet.mockRejectedValueOnce(forbidden);

    const { result } = renderHook(() => useJoinRequests(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isError).toBe(true));

    // The hook re-throws the raw axios error — callers inspect .response.status
    const err = result.current.error as { response?: { status?: number } };
    expect(err.response?.status).toBe(403);
  });

  it('re-throws other API errors unchanged', async () => {
    const serverError = makeAxiosError(500, { detail: 'Internal error' });
    mockedGet.mockRejectedValueOnce(serverError);

    const { result } = renderHook(() => useJoinRequests(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isError).toBe(true));

    const err = result.current.error as { response?: { status?: number } };
    expect(err.response?.status).toBe(500);
  });
});

// ---------------------------------------------------------------------------
// useSubmitJoinRequest
// ---------------------------------------------------------------------------

const validPayload = {
  firstName: 'Sam',
  lastName: 'Green',
  phoneNumber: '+12125559876',
  email: 'sam@example.com',
  answers: { 'q-1': 'Because community', 'q-2': 'A friend' },
  smsConsent: true,
  guidelinesConsent: true,
  website: '',
};

describe('useSubmitJoinRequest', () => {
  it('throws AlreadyHasAccountError on a phone_already_invited 409', async () => {
    const conflict = makeAxiosError(409, {
      detail: [{ code: 'join_request.phone_already_invited', field: null }],
    });
    mockedPost.mockRejectedValueOnce(conflict);

    const { result } = renderHook(() => useSubmitJoinRequest(), {
      wrapper: queryWrapper(),
    });

    await expect(result.current.mutateAsync(validPayload)).rejects.toBeInstanceOf(
      AlreadyHasAccountError,
    );

    await waitFor(() => expect(result.current.error).toBeInstanceOf(AlreadyHasAccountError));
    expect((result.current.error as AlreadyHasAccountError).name).toBe('AlreadyHasAccountError');
  });

  it.each([
    ['join_request.phone_already_pending', PendingJoinRequestError],
    ['join_request.phone_already_tentative', AlreadyHasAccountError],
  ])('maps %s to its error', async (code, ErrorClass) => {
    mockedPost.mockRejectedValueOnce(makeAxiosError(400, { detail: [{ code, field: null }] }));
    const { result } = renderHook(() => useSubmitJoinRequest(), { wrapper: queryWrapper() });

    await expect(result.current.mutateAsync(validPayload)).rejects.toBeInstanceOf(ErrorClass);
  });

  it('does not redirect on an email.already_exists 409 — stays on the form', async () => {
    const conflict = makeAxiosError(409, {
      detail: [{ code: 'email.already_exists', field: 'email' }],
    });
    mockedPost.mockRejectedValueOnce(conflict);

    const { result } = renderHook(() => useSubmitJoinRequest(), {
      wrapper: queryWrapper(),
    });

    await expect(result.current.mutateAsync(validPayload)).rejects.not.toBeInstanceOf(
      AlreadyHasAccountError,
    );
    expect(result.current.error).not.toBeInstanceOf(AlreadyHasAccountError);
  });

  it('surfaces validation detail string when server responds with 400', async () => {
    const badRequest = makeAxiosError(400, {
      detail: 'A join request for this phone number is already pending.',
    });
    mockedPost.mockRejectedValueOnce(badRequest);

    const { result } = renderHook(() => useSubmitJoinRequest(), {
      wrapper: queryWrapper(),
    });

    await expect(result.current.mutateAsync(validPayload)).rejects.toMatchObject({
      response: { status: 400, data: { detail: expect.stringContaining('already pending') } },
    });
  });

  it('propagates network errors without wrapping', async () => {
    const networkError = new Error('Network Error');
    mockedPost.mockRejectedValueOnce(networkError);

    const { result } = renderHook(() => useSubmitJoinRequest(), {
      wrapper: queryWrapper(),
    });

    await expect(result.current.mutateAsync(validPayload)).rejects.toThrow('Network Error');
    expect(result.current.error).not.toBeInstanceOf(AlreadyHasAccountError);
  });
});
