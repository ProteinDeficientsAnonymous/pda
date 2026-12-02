import { renderHook, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { makeQueryClient, queryWrapper } from '@/test/render';

import { useSaveRecap } from './suggestionsAdmin';

vi.mock('@/api/client');

describe('useSaveRecap', () => {
  it('puts the recap, maps the response, and invalidates suggestions', async () => {
    const wire = { question_id: 'q1', question_text: 'q', intro: '', items: [] };
    vi.mocked(apiClient.put).mockResolvedValueOnce({
      data: { ...wire, posted_at: '2030-01-01T17:00:00Z' },
    });
    const qc = makeQueryClient();
    const spy = vi.spyOn(qc, 'invalidateQueries');
    const { result } = renderHook(() => useSaveRecap(), { wrapper: queryWrapper(qc) });
    const input = { question_id: 'q1', intro: '', items: [] };
    const recap = await result.current.mutateAsync(input);
    expect(apiClient.put).toHaveBeenCalledWith('/api/community/suggestions/admin/recaps/', input);
    expect(recap.postedAt).toEqual(new Date('2030-01-01T17:00:00Z'));
    await waitFor(() => expect(spy).toHaveBeenCalledWith({ queryKey: ['suggestions'] }));
  });
});
