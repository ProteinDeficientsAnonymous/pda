import { renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { makeQueryClient, queryWrapper } from '@/test/render';

import { useCloseSuggestionQuestion } from './suggestionsAdmin';

vi.mock('@/api/client');

beforeEach(() => {
  vi.clearAllMocks();
});

describe('useCloseSuggestionQuestion', () => {
  it('posts to close, maps the question, and refreshes suggestions', async () => {
    vi.mocked(apiClient.post).mockResolvedValueOnce({
      data: {
        id: 'q1',
        text: 'what next?',
        closes_at: '2026-12-01T00:00:00Z',
        is_open: false,
        created_at: '2026-11-01T00:00:00Z',
        suggestion_count: 2,
        recap: null,
      },
    });
    const qc = makeQueryClient();
    const spy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useCloseSuggestionQuestion(), {
      wrapper: queryWrapper(qc),
    });
    const closed = await result.current.mutateAsync('q1');
    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/community/suggestions/admin/questions/q1/close/',
    );
    expect(closed).toMatchObject({ isOpen: false, closesAt: new Date('2026-12-01T00:00:00Z') });
    expect(spy).toHaveBeenCalledWith({ queryKey: ['suggestions'] });
  });
});
