import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { queryWrapper } from '@/test/render';

import { INBOX_ALL, useSuggestionInbox, useSuggestionQuestions } from './suggestionsAdmin';

vi.mock('@/api/client');
const mockedGet = vi.mocked(apiClient.get);
const inboxUrl = '/api/community/suggestions/admin/inbox/';

beforeEach(() => {
  vi.clearAllMocks();
});

describe('useSuggestionInbox', () => {
  it.each([
    [INBOX_ALL, {}],
    ['q1', { question_id: 'q1' }],
  ])('filter %s sends params %o and maps rows', async (filter, params) => {
    const row = { id: 'i1', body: 'hi', question_id: null, question_text: null, author_name: null };
    mockedGet.mockResolvedValueOnce({ data: [{ ...row, created_at: '2026-03-05T05:00:00Z' }] });
    const { result } = renderHook(() => useSuggestionInbox(filter), { wrapper: queryWrapper() });
    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });
    expect(mockedGet).toHaveBeenCalledWith(inboxUrl, { params });
    expect(result.current.data?.[0]?.createdAt).toEqual(new Date('2026-03-05T05:00:00Z'));
  });
});

describe('useSuggestionQuestions', () => {
  it('maps dates, counts and a missing recap', async () => {
    const q = { id: 'q1', text: 'what?', is_open: true, suggestion_count: 2, recap: null };
    mockedGet.mockResolvedValueOnce({
      data: [{ ...q, closes_at: null, created_at: '2026-03-01T00:00:00Z' }],
    });
    const { result } = renderHook(() => useSuggestionQuestions(), { wrapper: queryWrapper() });
    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });
    expect(result.current.data?.[0]).toMatchObject({
      closesAt: null,
      suggestionCount: 2,
      recap: null,
    });
  });
});
