import { fireEvent, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { AuthReplaySkippedError } from '@/api/authReplaySkipped';
import { apiClient } from '@/api/client';
import { apiError } from '@/test/apiError';
import { renderWithProviders } from '@/test/render';

import { WallNoteForm } from './WallNoteForm';

vi.mock('@/api/client');

const mockedPost = vi.mocked(apiClient.post);
const URL = '/api/community/suggestions/walls/w1/notes/';

beforeEach(() => {
  vi.clearAllMocks();
});

function type(text: string) {
  fireEvent.change(screen.getByLabelText('your idea'), { target: { value: text } });
}

function post() {
  fireEvent.click(screen.getByRole('button', { name: 'post to the wall' }));
}

describe('WallNoteForm', () => {
  it('posts with your name by default and clears the field', async () => {
    mockedPost.mockResolvedValueOnce({ data: {} });
    renderWithProviders(<WallNoteForm wallId="w1" />);
    expect(screen.getByRole('switch', { name: 'include my name' })).toHaveAttribute(
      'aria-checked',
      'false',
    );
    type('  saturday potluck  ');
    post();
    await waitFor(() => {
      expect(mockedPost).toHaveBeenCalledWith(
        URL,
        { body: 'saturday potluck', anonymous: false },
        { skipAuthReplay: true },
      );
    });
    await waitFor(() => {
      expect(screen.getByLabelText('your idea')).toHaveValue('');
    });
  });

  it('posts anonymously once toggled', async () => {
    mockedPost.mockResolvedValueOnce({ data: {} });
    renderWithProviders(<WallNoteForm wallId="w1" />);
    fireEvent.click(screen.getByRole('switch'));
    expect(screen.getByRole('switch', { name: 'keep it anonymous' })).toBeInTheDocument();
    type('hi');
    post();
    await waitFor(() => {
      expect(mockedPost).toHaveBeenCalledWith(
        URL,
        { body: 'hi', anonymous: true },
        { skipAuthReplay: true },
      );
    });
  });

  it('keeps text typed while the post was sending', async () => {
    let resolve: (value: { data: object }) => void = () => {};
    mockedPost.mockReturnValueOnce(
      new Promise((r) => {
        resolve = r;
      }),
    );
    renderWithProviders(<WallNoteForm wallId="w1" />);
    type('idea one');
    post();
    type('idea two');
    resolve({ data: {} });
    await waitFor(() => {
      expect(mockedPost).toHaveBeenCalledTimes(1);
    });
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'post to the wall' })).toBeEnabled();
    });
    expect(screen.getByLabelText('your idea')).toHaveValue('idea two');
  });

  it('asks for something before posting a blank note', () => {
    renderWithProviders(<WallNoteForm wallId="w1" />);
    type('   ');
    post();
    expect(screen.getByRole('alert')).toHaveTextContent('write a little something first');
    expect(mockedPost).not.toHaveBeenCalled();
  });

  it('keeps the text and shows the error when posting fails', async () => {
    mockedPost.mockRejectedValueOnce(apiError(400, 'idea_wall.closed'));
    renderWithProviders(<WallNoteForm wallId="w1" />);
    type('late idea');
    post();
    expect(await screen.findByRole('alert')).toHaveTextContent('this wall is closed');
    expect(screen.getByLabelText('your idea')).toHaveValue('late idea');
  });

  it('asks to post again after a silent sign-in', async () => {
    mockedPost.mockRejectedValueOnce(new AuthReplaySkippedError());
    renderWithProviders(<WallNoteForm wallId="w1" />);
    type('idea');
    post();
    expect(await screen.findByRole('alert')).toHaveTextContent('tap post to the wall again');
  });
});
