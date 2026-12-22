import { fireEvent, screen, waitFor } from '@testing-library/react';
import { AxiosError, type AxiosResponse } from 'axios';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { AuthReplaySkippedError } from '@/api/authReplaySkipped';
import { apiClient } from '@/api/client';
import { renderWithProviders } from '@/test/render';

import { NoteComposer } from './NoteComposer';

vi.mock('@/api/client');

const mockedPost = vi.mocked(apiClient.post);

beforeEach(() => {
  vi.clearAllMocks();
});

function renderComposer(onSent?: () => void) {
  renderWithProviders(
    <NoteComposer questionId="q1" placeholder="write here" {...(onSent ? { onSent } : {})} />,
  );
}

function type(text: string) {
  fireEvent.change(screen.getByPlaceholderText('write here'), { target: { value: text } });
}

describe('NoteComposer', () => {
  it('shows a message and sends nothing for an empty note', () => {
    renderComposer();
    type('   ');
    fireEvent.click(screen.getByRole('button', { name: 'send note' }));
    expect(screen.getByText('write a little something first')).toBeInTheDocument();
    expect(mockedPost).not.toHaveBeenCalled();
  });

  it('posts anonymous true by default and shows the thank-you', async () => {
    mockedPost.mockResolvedValueOnce({ data: null });
    const onSent = vi.fn();
    renderComposer(onSent);
    expect(
      screen.getByRole('switch', {
        description: "when toggled off, we'll submit with your name and profile",
      }),
    ).toBeChecked();
    type('more tea please');
    fireEvent.click(screen.getByRole('button', { name: 'send note' }));
    expect(await screen.findByText('got it, thank you for sharing')).toBeInTheDocument();
    expect(mockedPost).toHaveBeenCalledWith(
      '/api/community/suggestions/box/',
      { body: 'more tea please', question_id: 'q1', anonymous: true },
      { skipAuthReplay: true },
    );
    expect(onSent).toHaveBeenCalled();
    const sendButton = screen.getByRole('button', { name: 'send note', hidden: true });
    expect(sendButton).toBeDisabled();
    expect(sendButton.closest('[inert]')).not.toBeNull();
    fireEvent.click(sendButton);
    expect(mockedPost).toHaveBeenCalledTimes(1);
  });

  it('posts anonymous false when toggled off', async () => {
    mockedPost.mockResolvedValueOnce({ data: null });
    renderComposer();
    fireEvent.click(screen.getByRole('switch'));
    expect(screen.getByText('keep it anonymous')).toBeInTheDocument();
    expect(screen.getByRole('switch')).not.toBeChecked();
    type('hello');
    fireEvent.click(screen.getByRole('button', { name: 'send note' }));
    await waitFor(() => {
      expect(mockedPost).toHaveBeenCalledWith(
        '/api/community/suggestions/box/',
        expect.objectContaining({ anonymous: false }),
        { skipAuthReplay: true },
      );
    });
  });

  it('keeps the text and shows the error on failure', async () => {
    mockedPost.mockRejectedValueOnce(new Error('boom'));
    renderComposer();
    type('keep me');
    fireEvent.click(screen.getByRole('button', { name: 'send note' }));
    expect(await screen.findByText("couldn't send — try again")).toBeInTheDocument();
    expect(screen.getByPlaceholderText('write here')).toHaveValue('keep me');
  });

  it('asks to send again after a session refresh, keeping the text', async () => {
    mockedPost.mockRejectedValueOnce(new AuthReplaySkippedError());
    renderComposer();
    type('try me');
    fireEvent.click(screen.getByRole('button', { name: 'send note' }));
    expect(
      await screen.findByText("you've been signed back in — tap send note again"),
    ).toBeInTheDocument();
    expect(screen.getByPlaceholderText('write here')).toHaveValue('try me');
  });

  it('shows the coded message when the question has closed', async () => {
    mockedPost.mockRejectedValueOnce(
      new AxiosError('Request failed', 'ERR', undefined, undefined, {
        status: 400,
        data: { detail: [{ code: 'suggestion.question_closed' }] },
      } as AxiosResponse),
    );
    renderComposer();
    type('too late');
    fireEvent.click(screen.getByRole('button', { name: 'send note' }));
    expect(await screen.findByText('this question has closed')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('write here')).toHaveValue('too late');
  });

  it('gives each composer its own textarea id', () => {
    renderWithProviders(
      <>
        <NoteComposer questionId="q1" placeholder="a" />
        <NoteComposer questionId="q2" placeholder="b" />
      </>,
    );
    expect(screen.getByPlaceholderText('a').id).not.toBe(screen.getByPlaceholderText('b').id);
  });
});
