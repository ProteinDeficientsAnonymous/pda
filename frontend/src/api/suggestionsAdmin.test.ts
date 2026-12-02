import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { makeQueryClient, queryWrapper } from '@/test/render';

import {
  INBOX_ALL,
  useCloseSuggestionQuestion,
  useCreateSuggestionQuestion,
  useSaveRecap,
  useSuggestionInbox,
  useSuggestionQuestions,
  useUpdateSuggestionQuestion,
} from './suggestionsAdmin';

vi.mock('@/api/client');
const mockedGet = vi.mocked(apiClient.get);
const inboxUrl = '/api/community/suggestions/admin/inbox/';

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
