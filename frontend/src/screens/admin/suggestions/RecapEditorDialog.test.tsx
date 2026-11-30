import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AdminQuestion } from '@/api/suggestionsAdmin';

import { RecapEditorDialog } from './RecapEditorDialog';

const save = vi.fn();

vi.mock('@/api/suggestionsAdmin', () => ({
  useSaveRecap: () => ({ mutateAsync: save, isPending: false }),
}));

const base: AdminQuestion = {
  id: 'q1',
  text: 'what to cook?',
  closesAt: new Date('2030-01-01T17:00:00Z'),
  isOpen: false,
  createdAt: new Date('2029-12-01T17:00:00Z'),
  suggestionCount: 3,
  recap: null,
};

describe('RecapEditorDialog', () => {
  beforeEach(() => {
    save.mockReset().mockResolvedValue(undefined);
  });

  it('posts items in display order', async () => {
    const user = userEvent.setup();
    render(<RecapEditorDialog open onClose={vi.fn()} question={base} />);
    await user.type(screen.getByLabelText('intro (optional)'), 'thanks all');
    await user.click(screen.getByRole('button', { name: 'add item' }));
    await user.type(screen.getByLabelText('item 1'), 'potluck');
    await user.click(screen.getByRole('button', { name: 'add item' }));
    await user.type(screen.getByLabelText('item 2'), 'zine');
    await user.selectOptions(screen.getByLabelText('status 2'), 'done');
    await user.click(screen.getByRole('button', { name: 'post' }));
    expect(save).toHaveBeenCalledWith({
      question_id: 'q1',
      intro: 'thanks all',
      items: [
        { text: 'potluck', status: 'thinking' },
        { text: 'zine', status: 'done' },
      ],
    });
  });

  it('prefills an existing recap', () => {
    const recap = {
      questionId: 'q1',
      questionText: 'what to cook?',
      intro: 'hello',
      items: [{ text: 'potluck', status: 'trying' as const }],
      postedAt: new Date(),
    };
    render(<RecapEditorDialog open onClose={vi.fn()} question={{ ...base, recap }} />);
    expect(screen.getByLabelText('intro (optional)')).toHaveValue('hello');
    expect(screen.getByLabelText('item 1')).toHaveValue('potluck');
    expect(screen.getByLabelText('status 1')).toHaveValue('trying');
  });

  it('blocks save when an item is blank', async () => {
    const user = userEvent.setup();
    render(<RecapEditorDialog open onClose={vi.fn()} question={base} />);
    await user.click(screen.getByRole('button', { name: 'add item' }));
    await user.click(screen.getByRole('button', { name: 'post' }));
    expect(await screen.findByText('add some text to each item')).toBeInTheDocument();
    expect(save).not.toHaveBeenCalled();
  });

  it('disables post with no items', () => {
    render(<RecapEditorDialog open onClose={vi.fn()} question={base} />);
    expect(screen.getByRole('button', { name: 'post' })).toBeDisabled();
  });
});
