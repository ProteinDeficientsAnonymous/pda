import { screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { renderWithProviders } from '@/test/render';

import WallsScreen from './WallsScreen';

vi.mock('@/api/client');

const mockedGet = vi.mocked(apiClient.get);

beforeEach(() => {
  vi.clearAllMocks();
});

describe('WallsScreen', () => {
  it('lists walls with their meta line and links', async () => {
    mockedGet.mockResolvedValueOnce({
      data: [
        {
          id: 'w1',
          prompt: 'potluck ideas?',
          closes_at: '2027-01-04T17:00:00Z',
          is_open: true,
          note_count: 5,
        },
        { id: 'w2', prompt: 'spring picnic?', closes_at: null, is_open: false, note_count: 1 },
      ],
    });
    renderWithProviders(<WallsScreen />);
    const first = await screen.findByRole('link', { name: /potluck ideas\?/ });
    expect(first).toHaveAttribute('href', '/walls/w1');
    expect(screen.getByText('closes jan 4 · 5 notes')).toBeInTheDocument();
    expect(screen.getByText('closed · 1 note')).toBeInTheDocument();
  });

  it('says so when you are on no walls', async () => {
    mockedGet.mockResolvedValueOnce({ data: [] });
    renderWithProviders(<WallsScreen />);
    expect(await screen.findByText("you're not on any idea walls yet")).toBeInTheDocument();
  });
});
