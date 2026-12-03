import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AdminIdeaWall } from '@/api/ideaWallsAdmin';
import { apiError } from '@/test/apiError';

import { WallDialog } from './WallDialog';

const create = vi.fn();
const update = vi.fn();
const setInvites = vi.fn();

vi.mock('@/api/ideaWallsAdmin', () => ({
  useCreateIdeaWall: () => ({ mutateAsync: create, isPending: false }),
  useUpdateIdeaWall: () => ({ mutateAsync: update, isPending: false }),
  useSetWallInvites: () => ({ mutateAsync: setInvites, isPending: false }),
}));

vi.mock('@/api/roles', () => ({
  useRoles: () => ({ data: [{ id: 'r1', name: 'event planners' }] }),
}));

vi.mock('@/api/userSearch', () => ({
  useUserSearch: () => ({ data: [{ id: 'u2', fullName: 'Jamie Okafor', phoneNumber: '' }] }),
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
  recap: null,
};

describe('WallDialog', () => {
  beforeEach(() => {
    create.mockReset().mockResolvedValue({ id: 'new' });
    update.mockReset().mockResolvedValue(undefined);
    setInvites.mockReset().mockResolvedValue(undefined);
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
    expect(setInvites).not.toHaveBeenCalled();
  });

  it('invites roles and people on a new wall', async () => {
    const user = userEvent.setup();
    render(<WallDialog open onClose={vi.fn()} />);
    await user.type(screen.getByLabelText('prompt'), 'potluck?');
    await user.click(screen.getByRole('button', { name: 'no roles' }));
    await user.click(screen.getByRole('checkbox', { name: 'event planners' }));
    await user.type(screen.getByLabelText('people'), 'ja');
    await user.click(screen.getByRole('button', { name: /Jamie Okafor/ }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(setInvites).toHaveBeenCalledWith({ wallId: 'new', userIds: ['u2'], roleIds: ['r1'] });
  });

  it('retries a failed invite save without creating a second wall', async () => {
    setInvites.mockRejectedValueOnce(new Error('nope'));
    const user = userEvent.setup();
    render(<WallDialog open onClose={vi.fn()} />);
    await user.type(screen.getByLabelText('prompt'), 'potluck?');
    await user.click(screen.getByRole('button', { name: 'no roles' }));
    await user.click(screen.getByRole('checkbox', { name: 'event planners' }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(await screen.findByRole('alert')).toHaveTextContent("couldn't save — try again");
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(create).toHaveBeenCalledTimes(1);
    expect(setInvites).toHaveBeenCalledTimes(2);
  });

  it('saves prompt edits made before retrying a failed invite save', async () => {
    setInvites.mockRejectedValueOnce(new Error('nope'));
    const user = userEvent.setup();
    render(<WallDialog open onClose={vi.fn()} />);
    await user.type(screen.getByLabelText('prompt'), 'potluck?');
    await user.click(screen.getByRole('button', { name: 'no roles' }));
    await user.click(screen.getByRole('checkbox', { name: 'event planners' }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    await screen.findByRole('alert');
    await user.type(screen.getByLabelText('prompt'), ' in may');
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(create).toHaveBeenCalledTimes(1);
    expect(update).toHaveBeenCalledWith({ prompt: 'potluck? in may' });
  });

  it('compares a retried edit against what the first save patched', async () => {
    setInvites.mockRejectedValueOnce(new Error('nope'));
    const user = userEvent.setup();
    render(<WallDialog open onClose={vi.fn()} existing={existing} />);
    const prompt = screen.getByLabelText('prompt');
    await user.type(prompt, '!');
    await user.click(screen.getByRole('button', { name: 'no roles' }));
    await user.click(screen.getByRole('checkbox', { name: 'event planners' }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    await screen.findByRole('alert');
    await user.type(prompt, '{backspace}');
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(update).toHaveBeenLastCalledWith({ prompt: 'potluck ideas?' });
  });

  it('resends invites on retry even when they look unchanged', async () => {
    setInvites.mockRejectedValueOnce(new Error('timeout'));
    const user = userEvent.setup();
    render(<WallDialog open onClose={vi.fn()} />);
    await user.type(screen.getByLabelText('prompt'), 'potluck?');
    await user.click(screen.getByRole('button', { name: 'no roles' }));
    await user.click(screen.getByRole('checkbox', { name: 'event planners' }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    await screen.findByRole('alert');
    await user.click(screen.getByRole('button', { name: 'event planners' }));
    await user.click(screen.getByRole('checkbox', { name: 'event planners' }));
    await user.click(screen.getByRole('button', { name: 'save' }));
    expect(setInvites).toHaveBeenLastCalledWith({ wallId: 'new', userIds: [], roleIds: [] });
  });

  it('prefills invited people and roles on edit', () => {
    render(
      <WallDialog
        open
        onClose={vi.fn()}
        existing={{
          ...existing,
          invitedUsers: [{ id: 'u1', fullName: 'Sam Lee', phoneNumber: '' }],
          invitedRoleIds: ['r1'],
        }}
      />,
    );
    expect(screen.getByRole('button', { name: 'event planners' })).toBeInTheDocument();
    expect(screen.getByLabelText('selected people')).toHaveTextContent('Sam Lee');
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
