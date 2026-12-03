import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AdminQuestion } from '@/api/suggestionsAdmin';

import { SuggestionQuestionList } from './SuggestionQuestionList';

const mutateAsync = vi.fn();
const toastError = vi.hoisted(() => vi.fn());
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: toastError } }));
const q = (o: Partial<AdminQuestion>): AdminQuestion => ({
  id: 'q1',
  text: 'what to cook?',
  closesAt: new Date('2026-03-10T17:00:00Z'),
  isOpen: true,
  createdAt: new Date('2026-03-01T17:00:00Z'),
  suggestionCount: 3,
  recap: null,
  ...o,
});
let data: AdminQuestion[];

vi.mock('@/api/suggestionsAdmin', () => ({
  useSuggestionQuestions: () => ({ data, isPending: false, isError: false }),
  useCloseSuggestionQuestion: () => ({ mutateAsync }),
  useCreateSuggestionQuestion: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useUpdateSuggestionQuestion: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useSaveRecap: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

describe('SuggestionQuestionList', () => {
  beforeEach(() => {
    mutateAsync.mockReset();
    mutateAsync.mockResolvedValue(undefined);
    data = [
      q({}),
      q({ id: 'q2', text: 'old one', isOpen: false, closesAt: null, suggestionCount: 1 }),
    ];
  });

  it('splits open and closed with dates and counts', () => {
    render(<SuggestionQuestionList />);
    expect(screen.getByText('open')).toBeInTheDocument();
    expect(screen.getByText('closed')).toBeInTheDocument();
    expect(screen.getByText(/3 notes/)).toBeInTheDocument();
    expect(screen.getByText(/1 note\b/)).toBeInTheDocument();
    expect(screen.getByText(/no close date/)).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'close now' })).toHaveLength(1);
  });

  it('opens the dialog to add and to edit', async () => {
    render(<SuggestionQuestionList />);
    await userEvent.click(screen.getByRole('button', { name: 'add question' }));
    expect(screen.getByRole('dialog', { name: 'add question' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'cancel' }));
    expect(screen.getAllByRole('button', { name: 'edit' })).toHaveLength(2);
    await userEvent.click(screen.getAllByRole('button', { name: 'edit' })[0]!);
    expect(screen.getByLabelText('question')).toHaveValue('what to cook?');
  });

  it('closes only after confirming', async () => {
    render(<SuggestionQuestionList />);
    await userEvent.click(screen.getByRole('button', { name: 'close now' }));
    expect(mutateAsync).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'yes, close' }));
    expect(mutateAsync).toHaveBeenCalledWith('q1');
  });

  it('offers recap actions on closed rows only', async () => {
    data = [
      q({}),
      q({ id: 'q2', isOpen: false }),
      q({
        id: 'q3',
        isOpen: false,
        recap: {
          questionId: 'q3',
          questionText: 't',
          wallId: null,
          intro: '',
          items: [],
          postedAt: new Date(),
        },
      }),
    ];
    render(<SuggestionQuestionList />);
    expect(screen.getAllByRole('button', { name: /recap/ })).toHaveLength(2);
    await userEvent.click(screen.getByRole('button', { name: 'post recap' }));
    expect(screen.getByRole('dialog', { name: 'post recap' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'cancel' }));
    expect(screen.getByRole('button', { name: 'edit recap' })).toBeInTheDocument();
  });

  it('does nothing when the confirm is cancelled', async () => {
    render(<SuggestionQuestionList />);
    await userEvent.click(screen.getByRole('button', { name: 'close now' }));
    await userEvent.click(screen.getByRole('button', { name: 'cancel' }));
    expect(mutateAsync).not.toHaveBeenCalled();
  });

  it('toasts when closing fails', async () => {
    mutateAsync.mockRejectedValue(new Error('boom'));
    render(<SuggestionQuestionList />);
    await userEvent.click(screen.getByRole('button', { name: 'close now' }));
    await userEvent.click(screen.getByRole('button', { name: 'yes, close' }));
    expect(toastError).toHaveBeenCalledWith("couldn't close — try again");
  });
});
