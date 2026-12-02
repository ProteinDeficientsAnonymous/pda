import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AxiosError } from 'axios';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AdminQuestion } from '@/api/suggestionsAdmin';

import { SuggestionQuestionDialog } from './SuggestionQuestionDialog';

const create = vi.fn();
const update = vi.fn();

vi.mock('@/api/suggestionsAdmin', () => ({
  useCreateSuggestionQuestion: () => ({ mutateAsync: create, isPending: false }),
  useUpdateSuggestionQuestion: () => ({ mutateAsync: update, isPending: false }),
}));

vi.mock('@/components/ui/DateTimePicker', () => ({
  DateTimePicker: ({ onChange }: { onChange: (iso: string | null) => void }) => (
    <button
      type="button"
      onClick={() => {
        onChange('2030-01-05T17:00:00.000Z');
      }}
    >
      pick date
    </button>
  ),
}));

const existing: AdminQuestion = {
  id: 'q1',
  text: 'what to cook?',
  closesAt: new Date('2030-01-01T17:00:00Z'),
  isOpen: true,
  createdAt: new Date('2029-12-01T17:00:00Z'),
  suggestionCount: 0,
  recap: null,
};

describe('SuggestionQuestionDialog', () => {
  beforeEach(() => {
    create.mockReset().mockResolvedValue(undefined);
    update.mockReset().mockResolvedValue(undefined);
  });

  it('creates with text and an offset-aware closes_at', async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<SuggestionQuestionDialog open onClose={onClose} />);
    await user.type(screen.getByLabelText('question'), 'what now?');
    await user.click(screen.getByRole('button', { name: 'pick date' }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(create).toHaveBeenCalledWith({
      text: 'what now?',
      closes_at: '2030-01-05T17:00:00.000Z',
    });
    expect(onClose).toHaveBeenCalled();
  });

  it('blocks a blank question without a request', async () => {
    const user = userEvent.setup();
    render(<SuggestionQuestionDialog open onClose={vi.fn()} />);
    await user.type(screen.getByLabelText('question'), '   ');
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(screen.getByRole('alert')).toHaveTextContent('question required');
    expect(create).not.toHaveBeenCalled();
  });

  it('prefills on edit and closes without a request when nothing changed', async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<SuggestionQuestionDialog open onClose={onClose} existing={existing} />);
    expect(screen.getByLabelText('question')).toHaveValue('what to cook?');
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(update).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });

  it('sends closes_at null only when the date is cleared', async () => {
    const user = userEvent.setup();
    render(<SuggestionQuestionDialog open onClose={vi.fn()} existing={existing} />);
    await user.click(screen.getByRole('button', { name: 'clear date' }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(update).toHaveBeenCalledWith({ closes_at: null });
  });

  it('shows the past-date error and stays open', async () => {
    const err = new AxiosError('bad');
    err.response = {
      data: { detail: [{ code: 'suggestion.closes_at_past', field: 'closes_at' }] },
    } as AxiosError['response'];
    create.mockRejectedValueOnce(err);
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<SuggestionQuestionDialog open onClose={onClose} />);
    await user.type(screen.getByLabelText('question'), 'x');
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('pick a close date in the future');
    expect(onClose).not.toHaveBeenCalled();
  });
});
