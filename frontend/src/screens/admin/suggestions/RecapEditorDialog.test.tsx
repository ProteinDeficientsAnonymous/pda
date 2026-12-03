import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AxiosError } from 'axios';
import type { ReactNode } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AdminQuestion } from '@/api/suggestionsAdmin';

import { RecapEditorDialog } from './RecapEditorDialog';

const save = vi.fn();
let pending = false;

vi.mock('@/api/suggestionsAdmin', () => ({
  useSaveRecap: () => ({ mutateAsync: save, isPending: pending }),
}));

vi.mock('@/components/SortableList', () => ({
  SortableList: (p: {
    items: { id: string }[];
    onReorder: (ids: string[]) => void;
    renderItem: (i: { id: string }) => ReactNode;
  }) => (
    <div>
      {p.items.map((i) => (
        <div key={i.id}>{p.renderItem(i)}</div>
      ))}
      <button type="button" onClick={() => p.onReorder(p.items.map((i) => i.id).reverse())}>
        simulate reorder
      </button>
    </div>
  ),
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
const items = [
  { text: 'potluck', status: 'trying' as const },
  { text: 'zine', status: 'done' as const },
];
const recap = {
  questionId: 'q1',
  questionText: '',
  wallId: null,
  intro: 'hello',
  items,
  postedAt: new Date(),
};
const withRecap = { ...base, recap };

describe('RecapEditorDialog', () => {
  beforeEach(() => {
    save.mockReset().mockResolvedValue(undefined);
    pending = false;
  });

  it('posts items in display order', async () => {
    const user = userEvent.setup();
    render(<RecapEditorDialog open onClose={vi.fn()} target={{ kind: 'question', ...base }} />);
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
    render(
      <RecapEditorDialog open onClose={vi.fn()} target={{ kind: 'question', ...withRecap }} />,
    );
    expect(screen.getByLabelText('intro (optional)')).toHaveValue('hello');
    expect(screen.getByLabelText('item 1')).toHaveValue('potluck');
    expect(screen.getByLabelText('status 1')).toHaveValue('trying');
  });

  it('blocks save when an item is blank', async () => {
    const user = userEvent.setup();
    render(<RecapEditorDialog open onClose={vi.fn()} target={{ kind: 'question', ...base }} />);
    await user.click(screen.getByRole('button', { name: 'add item' }));
    await user.click(screen.getByRole('button', { name: 'post' }));
    expect(await screen.findByText('add some text to each item')).toBeInTheDocument();
    expect(save).not.toHaveBeenCalled();
  });

  it('disables post with no items', () => {
    render(<RecapEditorDialog open onClose={vi.fn()} target={{ kind: 'question', ...base }} />);
    expect(screen.getByRole('button', { name: 'post' })).toBeDisabled();
  });

  it('reorders and removes items before posting', async () => {
    const user = userEvent.setup();
    render(
      <RecapEditorDialog open onClose={vi.fn()} target={{ kind: 'question', ...withRecap }} />,
    );
    await user.click(screen.getByRole('button', { name: 'simulate reorder' }));
    await user.click(screen.getByRole('button', { name: 'remove item 2' }));
    await user.click(screen.getByRole('button', { name: 'post' }));
    expect(save).toHaveBeenCalledWith({ question_id: 'q1', intro: 'hello', items: [items[1]] });
  });

  it('shows the server error and stays open', async () => {
    const err = new AxiosError('bad');
    err.response = {
      data: { detail: [{ code: 'suggestion.recap_target_open' }] },
    } as AxiosError['response'];
    save.mockRejectedValueOnce(err);
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(
      <RecapEditorDialog open onClose={onClose} target={{ kind: 'question', ...withRecap }} />,
    );
    await user.click(screen.getByRole('button', { name: 'post' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('close the question before');
    expect(onClose).not.toHaveBeenCalled();
  });

  it('stops adding items at the server limit', () => {
    const many = {
      ...recap,
      items: Array.from({ length: 50 }, () => ({ text: 'potluck', status: 'trying' as const })),
    };
    render(
      <RecapEditorDialog
        open
        onClose={vi.fn()}
        target={{ kind: 'question', ...base, recap: many }}
      />,
    );
    expect(screen.getByRole('button', { name: 'add item' })).toBeDisabled();
  });

  it('stays open while a save is in flight', async () => {
    pending = true;
    const onClose = vi.fn();
    render(
      <RecapEditorDialog open onClose={onClose} target={{ kind: 'question', ...withRecap }} />,
    );
    await userEvent.setup().keyboard('{Escape}');
    expect(onClose).not.toHaveBeenCalled();
  });
});
