import { screen } from '@testing-library/react';
import { Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { apiError } from '@/test/apiError';
import { renderWithProviders } from '@/test/render';

import { wireNote, wireWall } from './wallFixtures';
import WallScreen from './WallScreen';

vi.mock('@/api/client');

const mockedGet = vi.mocked(apiClient.get);

function renderWall() {
  renderWithProviders(
    <Routes>
      <Route path="/walls/:id" element={<WallScreen />} />
    </Routes>,
    { route: '/walls/w1' },
  );
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe('WallScreen', () => {
  it('shows the prompt, meta line and who is on the wall', async () => {
    mockedGet.mockResolvedValueOnce({ data: wireWall() });
    renderWall();
    expect(
      await screen.findByRole('heading', { level: 1, name: 'how should we plan the potluck?' }),
    ).toBeInTheDocument();
    expect(screen.getByText('closes jan 4 · 1 note')).toBeInTheDocument();
    expect(
      screen.getByText("who's on this wall: event planners, Jamie Okafor"),
    ).toBeInTheDocument();
    expect(mockedGet).toHaveBeenCalledWith('/api/community/suggestions/walls/w1/');
  });

  it('keeps the api order and labels anonymous notes', async () => {
    mockedGet.mockResolvedValueOnce({
      data: wireWall({
        notes: [
          wireNote({ id: 'a', body: 'first', author_name: null, vote_count: 3 }),
          wireNote({ id: 'b', body: 'second' }),
        ],
      }),
    });
    renderWall();
    const notes = await screen.findAllByRole('article');
    expect(notes.map((n) => n.querySelector('p')?.textContent)).toEqual(['first', 'second']);
    expect(screen.getByText('anonymous')).toBeInTheDocument();
    expect(screen.getByText('+3 same')).toBeInTheDocument();
  });

  it('shows the same notice for a missing wall and one you are not on', async () => {
    mockedGet.mockRejectedValueOnce(apiError(404, 'idea_wall.not_found'));
    renderWall();
    expect(await screen.findByText("there's nothing here")).toBeInTheDocument();
  });

  it('shows the add form only while the wall is open', async () => {
    mockedGet.mockResolvedValueOnce({ data: wireWall({ is_open: false }) });
    renderWall();
    expect(await screen.findByText('closed · 1 note')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'post to the wall' })).not.toBeInTheDocument();
  });

  it('shows the recap above the notes on a closed wall', async () => {
    mockedGet.mockResolvedValueOnce({
      data: wireWall({
        is_open: false,
        recap: {
          question_id: null,
          question_text: null,
          wall_id: 'w1',
          intro: 'thanks, everyone',
          items: [{ text: 'saturday potluck', status: 'done' }],
          posted_at: '2027-01-05T12:00:00Z',
        },
      }),
    });
    renderWall();
    expect(await screen.findByRole('heading', { name: 'what we heard' })).toBeInTheDocument();
    expect(screen.getByText('thanks, everyone')).toBeInTheDocument();
    expect(screen.queryAllByRole('heading', { level: 3 })).toHaveLength(0);
  });
});
