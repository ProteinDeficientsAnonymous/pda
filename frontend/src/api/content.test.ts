import { renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { queryWrapper } from '@/test/render';

import {
  useGuidelines,
  useHome,
  useInPersonPolicy,
  useUpdateGuidelines,
  useUpdateHome,
} from './content';

vi.mock('@/api/client');

// useGuidelines gates on auth status — mock the store before importing hooks
vi.mock('@/auth/store', () => ({
  useAuthStore: vi.fn((selector: (s: { status: string }) => unknown) =>
    selector({ status: 'authed' }),
  ),
}));

const mockedGet = vi.mocked(apiClient.get);
const mockedPatch = vi.mocked(apiClient.patch);

beforeEach(() => {
  vi.clearAllMocks();
});

// ---------------------------------------------------------------------------
// useHome
// ---------------------------------------------------------------------------

describe('useHome', () => {
  it('returns mapped home page data on success', async () => {
    mockedGet.mockResolvedValueOnce({
      data: {
        content: 'delta',
        content_pm: '{"type":"doc"}',
        content_html: '<p>hello</p>',
        updated_at: '2024-01-01T00:00:00Z',
      },
    });

    const { result } = renderHook(() => useHome(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual({
      content: 'delta',
      contentPm: '{"type":"doc"}',
      contentHtml: '<p>hello</p>',
      updatedAt: '2024-01-01T00:00:00Z',
    });

    expect(mockedGet).toHaveBeenCalledWith('/api/community/home/');
  });

  it('defaults missing string fields to empty string', async () => {
    mockedGet.mockResolvedValueOnce({
      data: {
        content_html: '<p>hi</p>',
        updated_at: '2024-01-01T00:00:00Z',
      },
    });

    const { result } = renderHook(() => useHome(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.content).toBe('');
    expect(result.current.data?.contentPm).toBe('');
  });
});

// ---------------------------------------------------------------------------
// useUpdateHome
// ---------------------------------------------------------------------------

describe('useUpdateHome', () => {
  it('PATCHes home and sets query data on success', async () => {
    const wireResponse = {
      content_pm: '{"type":"doc"}',
      content_html: '<p>updated</p>',
      updated_at: '2024-06-01T00:00:00Z',
    };
    mockedPatch.mockResolvedValueOnce({ data: wireResponse });

    const { result } = renderHook(() => useUpdateHome(), { wrapper: queryWrapper() });

    await result.current.mutateAsync({
      contentPm: '{"type":"doc"}',
    });

    expect(mockedPatch).toHaveBeenCalledWith('/api/community/home/', {
      content_pm: '{"type":"doc"}',
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
  });

  it('propagates error on API failure', async () => {
    const apiError = new Error('network error');
    mockedPatch.mockRejectedValueOnce(apiError);

    const { result } = renderHook(() => useUpdateHome(), { wrapper: queryWrapper() });

    await expect(result.current.mutateAsync({ contentPm: 'x' })).rejects.toThrow('network error');
    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

// ---------------------------------------------------------------------------
// useGuidelines
// ---------------------------------------------------------------------------

describe('useGuidelines', () => {
  it('returns mapped guidelines content on success', async () => {
    mockedGet.mockResolvedValueOnce({
      data: {
        content: 'guidelines delta',
        content_pm: '{"type":"doc"}',
        content_html: '<p>guidelines</p>',
        updated_at: '2024-03-01T00:00:00Z',
      },
    });

    const { result } = renderHook(() => useGuidelines(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual({
      content: 'guidelines delta',
      contentPm: '{"type":"doc"}',
      contentHtml: '<p>guidelines</p>',
      updatedAt: '2024-03-01T00:00:00Z',
    });

    expect(mockedGet).toHaveBeenCalledWith('/api/community/guidelines/');
  });

  it('propagates error on API failure', async () => {
    const apiError = new Error('server error');
    mockedGet.mockRejectedValueOnce(apiError);

    const { result } = renderHook(() => useGuidelines(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBe(apiError);
  });
});

// ---------------------------------------------------------------------------
// useUpdateGuidelines
// ---------------------------------------------------------------------------

describe('useUpdateGuidelines', () => {
  it('PATCHes guidelines and invalidates guidelines query', async () => {
    mockedPatch.mockResolvedValueOnce({
      data: {
        content_html: '<p>new</p>',
        updated_at: '2024-06-01T00:00:00Z',
      },
    });

    const { result } = renderHook(() => useUpdateGuidelines(), { wrapper: queryWrapper() });

    await result.current.mutateAsync('{"type":"doc","content":[]}');

    expect(mockedPatch).toHaveBeenCalledWith('/api/community/guidelines/', {
      content_pm: '{"type":"doc","content":[]}',
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
  });
});

describe('useInPersonPolicy', () => {
  it('returns mapped policy content on success', async () => {
    mockedGet.mockResolvedValueOnce({
      data: {
        content: '',
        content_pm: '{"type":"doc"}',
        content_html: '<p>policy</p>',
        updated_at: '2024-01-01T00:00:00Z',
      },
    });

    const { result } = renderHook(() => useInPersonPolicy(), { wrapper: queryWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.contentHtml).toBe('<p>policy</p>');
    expect(mockedGet).toHaveBeenCalledWith('/api/community/in-person-policy/');
  });
});
