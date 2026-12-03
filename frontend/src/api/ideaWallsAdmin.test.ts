import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { makeQueryClient, queryWrapper } from '@/test/render';

import { useAdminIdeaWalls, useCloseIdeaWall } from './ideaWallsAdmin';

vi.mock('@/api/client');

const mockedGet = vi.mocked(apiClient.get);
const mockedPost = vi.mocked(apiClient.post);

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
        },
      ],
    });
    const { result } = renderHook(() => useAdminIdeaWalls(), { wrapper: queryWrapper() });
    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });
    expect(result.current.data?.[0]).toMatchObject({
      closesAt: new Date('2027-01-04T17:00:00Z'),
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
