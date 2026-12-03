import { fireEvent, screen, waitFor } from '@testing-library/react';
import { Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { apiError } from '@/test/apiError';
import { renderWithProviders } from '@/test/render';

import { wireNote, wireWall } from './wallFixtures';
import WallScreen from './WallScreen';

vi.mock('@/api/client');

const mockedGet = vi.mocked(apiClient.get);
const mockedPost = vi.mocked(apiClient.post);
const mockedDelete = vi.mocked(apiClient.delete);
const VOTE_URL = '/api/community/suggestions/walls/notes/n1/vote/';

function renderWall(overrides: Parameters<typeof wireWall>[0] = {}) {
  mockedGet.mockResolvedValue({ data: wireWall(overrides) });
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

describe('WallNoteActions', () => {
  it('adds your +1 right away', async () => {
    let resolve: (v: unknown) => void = () => undefined;
    mockedPost.mockReturnValueOnce(new Promise((r) => (resolve = r)));
    renderWall({ notes: [wireNote({ vote_count: 2 })] });
    fireEvent.click(await screen.findByRole('button', { name: '+2 same' }));
    const pressed = await screen.findByRole('button', { name: '+3 same' });
    expect(pressed).toHaveAttribute('aria-pressed', 'true');
    expect(pressed).toBeDisabled();
    expect(mockedPost).toHaveBeenCalledWith(VOTE_URL, undefined, { skipAuthReplay: true });
    resolve({ data: { vote_count: 3, voted_by_me: true } });
  });

  it('removes your +1', async () => {
    mockedDelete.mockResolvedValueOnce({ data: { vote_count: 0, voted_by_me: false } });
    renderWall({ notes: [wireNote({ vote_count: 1, voted_by_me: true })] });
    fireEvent.click(await screen.findByRole('button', { name: '+1 same' }));
    await waitFor(() => {
      expect(mockedDelete).toHaveBeenCalledWith(VOTE_URL, { skipAuthReplay: true });
    });
  });

  it('rolls back when the +1 fails', async () => {
    mockedPost.mockRejectedValueOnce(apiError(400, 'idea_wall.closed'));
    renderWall({ notes: [wireNote({ vote_count: 2 })] });
    await screen.findByRole('button', { name: '+2 same' });
    mockedGet.mockReturnValue(new Promise(() => undefined));
    fireEvent.click(screen.getByRole('button', { name: '+2 same' }));
    expect(await screen.findByRole('button', { name: '+2 same' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
  });

  it('keeps another pending +1 when one fails', async () => {
    let reject: (err: unknown) => void = () => undefined;
    mockedPost
      .mockReturnValueOnce(new Promise((_r, rej) => (reject = rej)))
      .mockReturnValueOnce(new Promise(() => undefined));
    renderWall({ notes: [wireNote(), wireNote({ id: 'n2', body: 'other' })] });
    const buttons = await screen.findAllByRole('button', { name: '+0 same' });
    mockedGet.mockReturnValue(new Promise(() => undefined));
    fireEvent.click(buttons[0]!);
    await screen.findByRole('button', { name: '+1 same' });
    fireEvent.click(screen.getByRole('button', { name: '+0 same' }));
    await waitFor(() => {
      expect(screen.getAllByRole('button', { name: '+1 same' })).toHaveLength(2);
    });
    reject(apiError(400, 'idea_wall.closed'));
    await waitFor(() => {
      expect(screen.getByRole('button', { name: '+0 same' })).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: '+1 same' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('makes +1s read-only on a closed wall', async () => {
    renderWall({ is_open: false });
    expect(await screen.findByRole('button', { name: '+0 same' })).toBeDisabled();
  });

  it('lets organizers hide and unhide notes', async () => {
    mockedPost.mockResolvedValue({ data: undefined });
    renderWall({
      can_manage: true,
      notes: [wireNote(), wireNote({ id: 'n2', body: 'gone', hidden: true })],
    });
    fireEvent.click(await screen.findByRole('button', { name: 'hide' }));
    fireEvent.click(screen.getByRole('button', { name: 'unhide' }));
    await waitFor(() => {
      expect(mockedPost).toHaveBeenCalledWith(
        '/api/community/suggestions/admin/walls/notes/n1/hide/',
      );
    });
    expect(mockedPost).toHaveBeenCalledWith(
      '/api/community/suggestions/admin/walls/notes/n2/unhide/',
    );
    expect(screen.getByText('hidden')).toBeInTheDocument();
  });

  it('shows members no hide button', async () => {
    renderWall();
    await screen.findByRole('button', { name: '+0 same' });
    expect(screen.queryByRole('button', { name: 'hide' })).not.toBeInTheDocument();
  });
});
