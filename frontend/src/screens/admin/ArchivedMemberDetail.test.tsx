import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { useUpdateUser, useUsers } from '@/api/users';
import { MembershipStatus, type MembershipStatusValue } from '@/models/user';
import { makeMember } from '@/test/fixtures';
import { renderWithProviders } from '@/test/render';

import { ArchivedMemberDetail } from './ArchivedMemberDetail';

vi.mock('@/api/users', () => ({ useUsers: vi.fn(), useUpdateUser: vi.fn() }));

const mutateAsync = vi.fn();

function renderArchived(statusBeforeArchive: MembershipStatusValue, id = 'member-1') {
  vi.mocked(useUsers).mockReturnValue({
    data: [
      makeMember({
        fullName: 'Sam Example',
        membershipStatus: MembershipStatus.Archived,
        statusBeforeArchive,
      }),
    ],
    isPending: false,
    isError: false,
  } as unknown as ReturnType<typeof useUsers>);
  renderWithProviders(<ArchivedMemberDetail id={id} />);
}

function pauseToggle() {
  return screen.getByLabelText('guidelines violation pause');
}

beforeEach(() => {
  vi.clearAllMocks();
  mutateAsync.mockResolvedValue(undefined);
  vi.mocked(useUpdateUser).mockReturnValue({
    mutateAsync,
    isPending: false,
  } as unknown as ReturnType<typeof useUpdateUser>);
});

describe('ArchivedMemberDetail', () => {
  it('pauses an archived member after confirming', async () => {
    const user = userEvent.setup();
    renderArchived(MembershipStatus.ActiveMember);

    expect(screen.getByText('archived')).toBeInTheDocument();
    await user.click(pauseToggle());
    expect(mutateAsync).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'pause' }));

    expect(mutateAsync).toHaveBeenCalledWith({ guidelinesPaused: true });
  });

  it('lifts the pause after confirming', async () => {
    const user = userEvent.setup();
    renderArchived(MembershipStatus.GuidelinesPaused);

    await user.click(pauseToggle());
    await user.click(screen.getByRole('button', { name: 'lift pause' }));

    expect(mutateAsync).toHaveBeenCalledWith({ guidelinesPaused: false });
  });

  it('changes nothing when the confirm is cancelled', async () => {
    const user = userEvent.setup();
    renderArchived(MembershipStatus.ActiveMember);

    await user.click(pauseToggle());
    await user.click(screen.getByRole('button', { name: 'cancel' }));

    expect(mutateAsync).not.toHaveBeenCalled();
  });

  it('lets someone archived while tentative be paused', () => {
    renderArchived(MembershipStatus.Tentative);

    expect(pauseToggle()).toBeEnabled();
  });

  it('disables the pause for someone who was never a member or tentative', () => {
    renderArchived(MembershipStatus.None);

    expect(pauseToggle()).toBeDisabled();
    expect(screen.getByText(/weren't a member when they were archived/)).toBeInTheDocument();
  });

  it('shows not found when nobody archived has that id', () => {
    renderArchived(MembershipStatus.ActiveMember, 'someone-else');

    expect(screen.getByText('member not found')).toBeInTheDocument();
  });
});
