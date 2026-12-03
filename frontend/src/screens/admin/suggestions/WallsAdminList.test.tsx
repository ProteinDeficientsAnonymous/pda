import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AdminIdeaWall } from '@/api/ideaWallsAdmin';

import { WallsAdminList } from './WallsAdminList';

const mutateAsync = vi.fn();
const toastError = vi.hoisted(() => vi.fn());
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: toastError } }));

const wall = (o: Partial<AdminIdeaWall>): AdminIdeaWall => ({
  id: 'w1',
  prompt: 'potluck ideas?',
  closesAt: null,
  isOpen: true,
  noteCount: 3,
  hiddenCount: 0,
  invitedUsers: [],
  invitedRoleIds: [],
  recap: null,
  ...o,
});
let data: AdminIdeaWall[];

vi.mock('@/api/ideaWallsAdmin', () => ({
  useAdminIdeaWalls: () => ({ data, isPending: false, isError: false }),
  useCloseIdeaWall: () => ({ mutateAsync }),
  useCreateIdeaWall: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useUpdateIdeaWall: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useSetWallInvites: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

const saveRecap = vi.fn();
vi.mock('@/api/suggestionsAdmin', () => ({
  useSaveRecap: () => ({ mutateAsync: saveRecap, isPending: false }),
}));

vi.mock('@/api/roles', () => ({ useRoles: () => ({ data: [] }) }));
vi.mock('@/api/userSearch', () => ({ useUserSearch: () => ({ data: [] }) }));

function renderList() {
  render(
    <MemoryRouter>
      <WallsAdminList />
    </MemoryRouter>,
  );
}

describe('WallsAdminList', () => {
  beforeEach(() => {
    mutateAsync.mockReset();
    mutateAsync.mockResolvedValue(undefined);
    data = [
      wall({}),
      wall({
        id: 'w2',
        prompt: 'old wall',
        isOpen: false,
        closesAt: new Date('2026-03-10T17:00:00Z'),
        noteCount: 1,
        hiddenCount: 2,
      }),
    ];
  });

  it('shows each wall with counts and a link to it', () => {
    renderList();
    expect(screen.getByText('no close date · 3 notes')).toBeInTheDocument();
    expect(screen.getByText(/closed mar 10, .* · 1 note · 2 hidden/)).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: 'open wall' })[1]).toHaveAttribute(
      'href',
      '/walls/w2',
    );
    expect(screen.getAllByRole('button', { name: 'close now' })).toHaveLength(1);
  });

  it('opens the dialog to add and to edit', async () => {
    renderList();
    await userEvent.click(screen.getByRole('button', { name: 'new wall' }));
    expect(screen.getByRole('dialog', { name: 'new wall' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'cancel' }));
    await userEvent.click(screen.getAllByRole('button', { name: 'edit' })[0]!);
    expect(screen.getByLabelText('prompt')).toHaveValue('potluck ideas?');
  });

  it('closes only after confirming', async () => {
    renderList();
    await userEvent.click(screen.getByRole('button', { name: 'close now' }));
    expect(mutateAsync).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'yes, close' }));
    expect(mutateAsync).toHaveBeenCalledWith('w1');
  });

  it('says so when closing fails', async () => {
    mutateAsync.mockRejectedValueOnce(new Error('nope'));
    renderList();
    await userEvent.click(screen.getByRole('button', { name: 'close now' }));
    await userEvent.click(screen.getByRole('button', { name: 'yes, close' }));
    expect(toastError).toHaveBeenCalledWith("couldn't close — try again");
  });

  it('posts a recap for a closed wall', async () => {
    saveRecap.mockResolvedValue(undefined);
    renderList();
    expect(screen.getAllByRole('button', { name: /recap/ })).toHaveLength(1);
    await userEvent.click(screen.getByRole('button', { name: 'post recap' }));
    await userEvent.click(screen.getByRole('button', { name: 'add item' }));
    await userEvent.type(screen.getByLabelText('item 1'), 'saturday potluck');
    await userEvent.click(screen.getByRole('button', { name: 'post' }));
    expect(saveRecap).toHaveBeenCalledWith({
      wall_id: 'w2',
      intro: '',
      items: [{ text: 'saturday potluck', status: 'thinking' }],
    });
  });

  it('says when there are no walls', () => {
    data = [];
    renderList();
    expect(screen.getByText('no walls yet')).toBeInTheDocument();
  });
});
