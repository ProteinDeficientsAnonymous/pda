import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { makeQueryClient, queryWrapper } from '@/test/render';
import { reportError } from '@/utils/errorReporter';

import { queryClient } from './queryClient';
import { mapRecap, useSubmitSuggestion, useSuggestionBox } from './suggestions';

vi.mock('@/api/client');
vi.mock('@/utils/errorReporter', () => ({ reportError: vi.fn() }));

const mockedGet = vi.mocked(apiClient.get);
const mockedPost = vi.mocked(apiClient.post);

beforeEach(() => {
  vi.clearAllMocks();
});

describe('mapRecap', () => {
  it('converts the posted date and maps fields', () => {
    const recap = mapRecap({
      question_id: 'q1',
      question_text: 'what next?',
      wall_id: null,
      intro: 'thanks',
      items: [{ text: 'more tea', status: 'trying' }],
      posted_at: '2026-11-30T12:00:00Z',
    });
    expect(recap.questionId).toBe('q1');
    expect(recap.postedAt).toEqual(new Date('2026-11-30T12:00:00Z'));
    expect(recap.items).toEqual([{ text: 'more tea', status: 'trying' }]);
  });
});

describe('useSuggestionBox', () => {
  it('maps closes_at to a date or null and maps recaps', async () => {
    mockedGet.mockResolvedValueOnce({
      data: {
        questions: [
          { id: 'a', text: 'one', closes_at: '2026-12-01T00:00:00Z' },
          { id: 'b', text: 'two', closes_at: null },
        ],
        recaps: [],
      },
    });
    const { result } = renderHook(() => useSuggestionBox(), { wrapper: queryWrapper() });
    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });
    expect(result.current.data?.questions[0]?.closesAt).toEqual(new Date('2026-12-01T00:00:00Z'));
    expect(result.current.data?.questions[1]?.closesAt).toBeNull();
  });
});

describe('useSubmitSuggestion', () => {
  it('posts snake_case and does not refetch the box', async () => {
    mockedPost.mockResolvedValueOnce({ data: null });
    const qc = makeQueryClient();
    const spy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useSubmitSuggestion(), { wrapper: queryWrapper(qc) });
    await result.current.mutateAsync({ body: 'hi', questionId: 'q1', anonymous: true });
    expect(mockedPost).toHaveBeenCalledWith(
      '/api/community/suggestions/box/',
      { body: 'hi', question_id: 'q1', anonymous: true },
      { skipAuthReplay: true },
    );
    expect(spy).not.toHaveBeenCalled();
    expect(mockedGet).not.toHaveBeenCalled();
  });

  it('does not send an error report when an anonymous submit fails', async () => {
    mockedPost.mockRejectedValueOnce(new Error('boom'));
    const { result } = renderHook(() => useSubmitSuggestion(), {
      wrapper: queryWrapper(queryClient),
    });
    await expect(
      result.current.mutateAsync({ body: 'hi', questionId: null, anonymous: true }),
    ).rejects.toThrow('boom');
    expect(reportError).not.toHaveBeenCalled();
  });
});
