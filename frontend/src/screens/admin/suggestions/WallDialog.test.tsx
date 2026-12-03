import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AdminIdeaWall } from '@/api/ideaWallsAdmin';
import { apiError } from '@/test/apiError';

import { WallDialog } from './WallDialog';

const create = vi.fn();
const update = vi.fn();

vi.mock('@/api/ideaWallsAdmin', () => ({
  useCreateIdeaWall: () => ({ mutateAsync: create, isPending: false }),
  useUpdateIdeaWall: () => ({ mutateAsync: update, isPending: false }),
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

const existing: AdminIdeaWall = {
  id: 'w1',
  prompt: 'potluck ideas?',
  closesAt: new Date('2030-01-01T17:00:00Z'),
  isOpen: true,
  noteCount: 0,
  hiddenCount: 0,
  invitedUsers: [],
  invitedRoleIds: [],
};

describe('WallDialog', () => {
  beforeEach(() => {
    create.mockReset().mockResolvedValue(undefined);
    update.mockReset().mockResolvedValue(undefined);
  });

  it('creates with the prompt and close date', async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<WallDialog open onClose={onClose} />);
    expect(screen.getByRole('dialog', { name: 'new wall' })).toBeInTheDocument();
    await user.type(screen.getByLabelText('prompt'), ' spring picnic? ');
    await user.click(screen.getByRole('button', { name: 'pick date' }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(create).toHaveBeenCalledWith({
      prompt: 'spring picnic?',
      closes_at: '2030-01-05T17:00:00.000Z',
    });
    expect(onClose).toHaveBeenCalled();
  });

  it('prefills on edit and sends only what changed', async () => {
    const user = userEvent.setup();
    render(<WallDialog open onClose={vi.fn()} existing={existing} />);
    expect(screen.getByLabelText('prompt')).toHaveValue('potluck ideas?');
    await user.click(screen.getByRole('button', { name: 'clear date' }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(update).toHaveBeenCalledWith({ closes_at: null });
  });

  it('shows the past-date error and stays open', async () => {
    create.mockRejectedValueOnce(apiError(400, 'suggestion.closes_at_past'));
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<WallDialog open onClose={onClose} />);
    await user.type(screen.getByLabelText('prompt'), 'x');
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('pick a close date in the future');
    expect(onClose).not.toHaveBeenCalled();
  });
});
