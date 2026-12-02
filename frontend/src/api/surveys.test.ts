import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { queryWrapper } from '@/test/render';
import { reportError } from '@/utils/errorReporter';

import { queryClient } from './queryClient';
import { mapQuestion, useSubmitSurvey } from './surveys';

vi.mock('@/api/client');
vi.mock('@/utils/errorReporter', () => ({ reportError: vi.fn() }));

const mockedPost = vi.mocked(apiClient.post);

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
});

describe('mapQuestion', () => {
  it('never marks a section header required', () => {
    const section = mapQuestion({
      id: 's1',
      label: 'about you',
      field_type: 'section',
      required: true,
      display_order: 0,
    });
    expect(section.required).toBe(false);
  });
});

describe('useSubmitSurvey', () => {
  const url = '/api/community/surveys/view/feedback/respond/';

  function submitFailing(anonymous: boolean) {
    mockedPost.mockRejectedValueOnce(new Error('boom'));
    const { result } = renderHook(() => useSubmitSurvey('feedback', null, anonymous), {
      wrapper: queryWrapper(queryClient),
    });
    result.current.mutate({ q1: 'hi' });
    return result;
  }

  it('skips the auth replay and the error report for an anonymous survey', async () => {
    const result = submitFailing(true);
    await waitFor(() => {
      expect(result.current.isError).toBe(true);
    });
    expect(mockedPost).toHaveBeenCalledWith(
      url,
      { answers: { q1: 'hi' } },
      { params: undefined, skipAuthReplay: true },
    );
    expect(reportError).not.toHaveBeenCalled();
  });

  it('keeps the replay and the error report for a named survey', async () => {
    const result = submitFailing(false);
    await waitFor(() => {
      expect(result.current.isError).toBe(true);
    });
    expect(mockedPost).toHaveBeenCalledWith(url, { answers: { q1: 'hi' } }, { params: undefined });
    expect(reportError).toHaveBeenCalled();
  });
});
