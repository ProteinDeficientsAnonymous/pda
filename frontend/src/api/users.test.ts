import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { makeQueryClient, queryWrapper } from '@/test/render';

import {
  useArchiveUser,
  useMemberAttendedEvents,
  useSendMemberMagicLink,
  useUpdateMemberRoles,
  useUpdateUser,
  useUsers,
} from './users';

vi.mock('@/api/client');

const mockedGet = vi.mocked(apiClient.get);
const mockedPost = vi.mocked(apiClient.post);
const mockedPatch = vi.mocked(apiClient.patch);
const mockedDelete = vi.mocked(apiClient.delete);

beforeEach(() => {
  vi.clearAllMocks();
});

// ---------------------------------------------------------------------------
// useUsers
// ---------------------------------------------------------------------------

describe('useUsers', () => {
  it('returns a mapped list of members on success', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'u1',
          first_name: 'Ada',
          full_name: 'Ada',
          phone_number: '+15551230001',
          email: 'ada@example.com',
          bio: '',
          profile_photo_url: '',
          show_phone: true,
          show_email: false,
          is_superuser: false,
          needs_onboarding: false,
          login_link_requested: false,
          attended_count: 4,
          roles: [
            {
              id: 'r1',
              name: 'member',
              is_default: true,
              permissions: [],
            },
          ],
        },
      ],
    });

    const qc = makeQueryClient();
    const { result } = renderHook(() => useUsers(), { wrapper: queryWrapper(qc) });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(mockedGet).toHaveBeenCalledWith('/api/auth/users/', undefined);
    expect(result.current.data).toHaveLength(1);
    const [member] = result.current.data!;
    expect(member?.fullName).toBe('Ada');
    expect(member?.firstName).toBe('Ada');
    expect(member?.phoneNumber).toBe('+15551230001');
    expect(member?.email).toBe('ada@example.com');
    expect(member?.showPhone).toBe(true);
    expect(member?.showEmail).toBe(false);
    expect(member?.attendedCount).toBe(4);
    expect(member?.roles[0]).toEqual({
      id: 'r1',
      name: 'member',
      isDefault: true,
      permissions: [],
    });
  });

  it('requests non-members and maps is_member when opted in', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'u2',
          display_name: 'Guest',
          full_name: 'Guest',
          phone_number: '+15551230002',
          email: 'guest@example.com',
          is_member: false,
          roles: [],
        },
      ],
    });

    const qc = makeQueryClient();
    const { result } = renderHook(() => useUsers('non-members'), { wrapper: queryWrapper(qc) });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(mockedGet).toHaveBeenCalledWith('/api/auth/users/', {
      params: { include_non_members: true },
    });
    expect(result.current.data?.[0]?.isMember).toBe(false);
  });

  it('requests archived accounts and maps the status they were archived from', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'u3',
          full_name: 'Sam',
          phone_number: '+15551230003',
          membership_status: 'archived',
          status_before_archive: 'guidelines_paused',
          date_joined: '2026-01-01T00:00:00Z',
          roles: [],
        },
      ],
    });

    const { result } = renderHook(() => useUsers('archived'), {
      wrapper: queryWrapper(makeQueryClient()),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(mockedGet).toHaveBeenCalledWith('/api/auth/users/', { params: { archived: true } });
    expect(result.current.data?.[0]?.statusBeforeArchive).toBe('guidelines_paused');
  });

  it('propagates errors from the API', async () => {
    const apiError = new Error('network down');
    mockedGet.mockRejectedValueOnce(apiError);

    const qc = makeQueryClient();
    const { result } = renderHook(() => useUsers(), { wrapper: queryWrapper(qc) });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBe(apiError);
  });

  // React useUsers does not special-case 403 (route guards handle gating).
});

// ---------------------------------------------------------------------------
// useUpdateUser
// ---------------------------------------------------------------------------

describe('useUpdateUser', () => {
  it('patches the user and invalidates the users and attendance analytics queries', async () => {
    mockedPatch.mockResolvedValueOnce({
      data: {
        id: 'u1',
        full_name: 'Ada Lovelace',
        phone_number: '+15551230001',
        roles: [],
      },
    });

    const qc = makeQueryClient();
    const invalidateSpy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useUpdateUser('u1'), { wrapper: queryWrapper(qc) });

    await result.current.mutateAsync({
      firstName: 'Ada',
      lastName: 'Lovelace',
      guidelinesPaused: false,
      attendancePaused: true,
      hasJoinedWhatsapp: true,
    });

    expect(mockedPatch).toHaveBeenCalledWith('/api/auth/users/u1/', {
      first_name: 'Ada',
      last_name: 'Lovelace',
      guidelines_paused: false,
      attendance_paused: true,
      has_joined_whatsapp: true,
    });
    await waitFor(() => expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['users'] }));
    expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['member-attendance-analytics'] });
  });
});

describe('useArchiveUser', () => {
  it('calls delete endpoint and invalidates users query', async () => {
    mockedDelete.mockResolvedValueOnce({ data: undefined });

    const qc = makeQueryClient();
    const invalidateSpy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useArchiveUser(), { wrapper: queryWrapper(qc) });

    await result.current.mutateAsync('u-archive');

    expect(mockedDelete).toHaveBeenCalledWith('/api/auth/users/u-archive/');
    await waitFor(() => expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['users'] }));
  });
});

describe('useSendMemberMagicLink', () => {
  it('posts magic-link and maps token', async () => {
    mockedPost.mockResolvedValueOnce({
      data: { detail: 'Magic login link generated.', magic_link_token: 'tok-abc' },
    });
    const qc = makeQueryClient();
    const invalidateSpy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useSendMemberMagicLink('u9'), {
      wrapper: queryWrapper(qc),
    });
    const out = await result.current.mutateAsync();
    expect(mockedPost).toHaveBeenCalledWith('/api/auth/users/u9/magic-link/');
    expect(out.magicLinkToken).toBe('tok-abc');
    await waitFor(() => expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['users'] }));
  });
});

describe('useMemberAttendedEvents', () => {
  it('fetches and maps the member attended events', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          event_id: 'e1',
          title: 'Potluck',
          start_datetime: '2026-05-02T18:00:00Z',
          event_type: 'official',
        },
        { event_id: 'e2', title: 'Tbd', start_datetime: null, event_type: 'community' },
      ],
    });
    const { result } = renderHook(() => useMemberAttendedEvents('u9'), {
      wrapper: queryWrapper(),
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockedGet).toHaveBeenCalledWith('/api/auth/users/u9/attended-events/');
    expect(result.current.data).toEqual([
      {
        eventId: 'e1',
        title: 'Potluck',
        startDatetime: new Date('2026-05-02T18:00:00Z'),
        eventType: 'official',
      },
      { eventId: 'e2', title: 'Tbd', startDatetime: null, eventType: 'community' },
    ]);
  });
});

describe('useUpdateMemberRoles', () => {
  it('patches role_ids and maps member', async () => {
    mockedPatch.mockResolvedValueOnce({
      data: {
        id: 'u9',
        full_name: 'Ada',
        phone_number: '+1',
        roles: [
          { id: 'r2', name: 'vet', is_default: false, permissions: ['approve_join_requests'] },
        ],
      },
    });
    const qc = makeQueryClient();
    const invalidateSpy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useUpdateMemberRoles('u9'), { wrapper: queryWrapper(qc) });
    const member = await result.current.mutateAsync(['r2']);
    expect(mockedPatch).toHaveBeenCalledWith('/api/auth/users/u9/roles/', { role_ids: ['r2'] });
    expect(member.roles[0]?.name).toBe('vet');
    await waitFor(() => expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['users'] }));
  });
});
