import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { makeQueryClient, queryWrapper } from '@/test/render';

import {
  useAdminIdeaWalls,
  useCloseIdeaWall,
  useCreateIdeaWall,
  useSetNoteHidden,
  useSetWallInvites,
  useUpdateIdeaWall,
} from './ideaWallsAdmin';

vi.mock('@/api/client');

const mockedGet = vi.mocked(apiClient.get);
const mockedPost = vi.mocked(apiClient.post);
const mockedPatch = vi.mocked(apiClient.patch);
const mockedPut = vi.mocked(apiClient.put);

beforeEach(() => {
  vi.clearAllMocks();
});

describe('useAdminIdeaWalls', () => {
  it('maps walls into picker-shaped invitees', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'w1',
          prompt: 'p',
          closes_at: '2027-01-04T17:00:00Z',
          is_open: true,
          note_count: 2,
          hidden_count: 1,
          invited_users: [{ id: 'u1', full_name: 'Sam Lee', phone_number: '' }],
          invited_role_ids: ['r1'],
          recap: null,
        },
      ],
    });
    const { result } = renderHook(() => useAdminIdeaWalls(), { wrapper: queryWrapper() });
    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });
    expect(result.current.data?.[0]).toMatchObject({
      closesAt: new Date('2027-01-04T17:00:00Z'),
      isOpen: true,
      noteCount: 2,
      hiddenCount: 1,
      invitedUsers: [{ id: 'u1', fullName: 'Sam Lee', phoneNumber: '' }],
      invitedRoleIds: ['r1'],
    });
  });
});

describe('useCloseIdeaWall', () => {
  it('closes the wall and refreshes every wall query', async () => {
    mockedPost.mockResolvedValueOnce({ data: {} });
    const qc = makeQueryClient();
    const spy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useCloseIdeaWall(), { wrapper: queryWrapper(qc) });
    await result.current.mutateAsync('w1');
    expect(mockedPost).toHaveBeenCalledWith('/api/community/suggestions/admin/walls/w1/close/');
    expect(spy).toHaveBeenCalledWith({ queryKey: ['ideaWalls'] });
  });
});

const WIRE = {
  id: 'w1',
  prompt: 'p',
  closes_at: null,
  is_open: true,
  note_count: 0,
  hidden_count: 0,
  invited_users: [],
  invited_role_ids: [],
  recap: null,
};

describe('create and update', () => {
  it('posts a new wall and patches an existing one', async () => {
    mockedPost.mockResolvedValueOnce({ data: WIRE });
    mockedPatch.mockResolvedValueOnce({ data: { ...WIRE, prompt: 'q' } });
    const wrapper = queryWrapper();
    const created = renderHook(() => useCreateIdeaWall(), { wrapper });
    expect(await created.result.current.mutateAsync({ prompt: 'p' })).toMatchObject({ id: 'w1' });
    expect(mockedPost).toHaveBeenCalledWith('/api/community/suggestions/admin/walls/', {
      prompt: 'p',
    });
    const updated = renderHook(() => useUpdateIdeaWall('w1'), { wrapper });
    expect(await updated.result.current.mutateAsync({ prompt: 'q' })).toMatchObject({
      prompt: 'q',
    });
    expect(mockedPatch).toHaveBeenCalledWith('/api/community/suggestions/admin/walls/w1/', {
      prompt: 'q',
    });
  });
});

describe('useSetWallInvites', () => {
  it('puts the full people and role lists', async () => {
    mockedPut.mockResolvedValueOnce({ data: WIRE });
    const { result } = renderHook(() => useSetWallInvites(), { wrapper: queryWrapper() });
    await result.current.mutateAsync({ wallId: 'w1', userIds: ['u1'], roleIds: ['r1'] });
    expect(mockedPut).toHaveBeenCalledWith('/api/community/suggestions/admin/walls/w1/invites/', {
      user_ids: ['u1'],
      role_ids: ['r1'],
    });
  });
});

describe('useSetNoteHidden', () => {
  it('hides the note and refreshes the wall and the walls tab', async () => {
    mockedPost.mockResolvedValueOnce({ data: {} });
    const qc = makeQueryClient();
    const spy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useSetNoteHidden('w1'), { wrapper: queryWrapper(qc) });
    await result.current.mutateAsync({ noteId: 'n1', hidden: true });
    expect(mockedPost).toHaveBeenCalledWith(
      '/api/community/suggestions/admin/walls/notes/n1/hide/',
    );
    await waitFor(() => {
      expect(spy).toHaveBeenCalledWith({ queryKey: ['ideaWalls', 'w1'] });
      expect(spy).toHaveBeenCalledWith({ queryKey: ['ideaWalls', 'admin'] });
    });
  });
});
