import { renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { makeQueryClient, queryWrapper } from '@/test/render';

import { useCreateSuggestionQuestion, useUpdateSuggestionQuestion } from './suggestionsAdmin';

vi.mock('@/api/client');

beforeEach(() => {
  vi.clearAllMocks();
});

describe('useCreateSuggestionQuestion / useUpdateSuggestionQuestion', () => {
  const url = '/api/community/suggestions/admin/questions/';
  const data = { id: 'q1', text: 'what next?', closes_at: null, is_open: true, recap: null };

  it('posts a new question, maps it, and refreshes suggestions', async () => {
    vi.mocked(apiClient.post).mockResolvedValueOnce({ data });
    const qc = makeQueryClient();
    const spy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useCreateSuggestionQuestion(), {
      wrapper: queryWrapper(qc),
    });
    const body = { text: 'what next?', closes_at: null };
    expect(await result.current.mutateAsync(body)).toMatchObject({ id: 'q1', closesAt: null });
    expect(apiClient.post).toHaveBeenCalledWith(url, body);
    expect(spy).toHaveBeenCalledWith({ queryKey: ['suggestions'] });
  });

  it('patches only the given fields by id', async () => {
    vi.mocked(apiClient.patch).mockResolvedValueOnce({ data });
    const { result } = renderHook(() => useUpdateSuggestionQuestion('q1'), {
      wrapper: queryWrapper(makeQueryClient()),
    });
    await result.current.mutateAsync({ closes_at: null });
    expect(apiClient.patch).toHaveBeenCalledWith(`${url}q1/`, { closes_at: null });
  });
});
