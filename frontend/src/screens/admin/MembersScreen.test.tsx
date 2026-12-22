import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { useRoles } from '@/api/roles';
import { useUsers } from '@/api/users';
import { useAuthStore } from '@/auth/store';
import { Permission } from '@/models/permissions';
import { MembershipStatus, type User } from '@/models/user';
import { setAuthed } from '@/test/auth';
import { makeMember, makeUser, makeUserWithPermissions } from '@/test/fixtures';
import { renderWithProviders } from '@/test/render';

import MembersScreen from './MembersScreen';

vi.mock('@/api/users', () => ({
  useUsers: vi.fn(),
}));

vi.mock('@/api/roles', () => ({
  useRoles: vi.fn(),
}));

const mockUseUsers = vi.mocked(useUsers);

const baseUser = makeUser({
  id: 'me',
  phoneNumber: '+15551230000',
  firstName: 'Admin',
  lastName: 'User',
  fullName: 'Admin User',
  email: 'admin@example.com',
  weekStart: 'monday',
});

const attendancePaused = makeMember({
  id: 'm3',
  fullName: 'Paused Member',
  isMember: false,
  membershipStatus: MembershipStatus.AttendancePaused,
});

function adminUser(permissions: string[] = [Permission.ManageUsers]): User {
  return makeUserWithPermissions(permissions, baseUser);
}

function renderScreen() {
  return renderWithProviders(<MembersScreen />);
}

function mockUsersResult(overrides: Partial<ReturnType<typeof useUsers>>) {
  mockUseUsers.mockReturnValue({
    isPending: false,
    isError: false,
    data: [],
    ...overrides,
  } as ReturnType<typeof useUsers>);
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(useRoles).mockReturnValue({
    data: [],
    isPending: false,
    isError: false,
  } as unknown as ReturnType<typeof useRoles>);
  setAuthed(adminUser());
});

describe('MembersScreen', () => {
  it('displays member display names from the users query', () => {
    mockUsersResult({
      data: [
        makeMember({ id: 'm1', firstName: 'Ada', lastName: 'Lovelace', fullName: 'Ada Lovelace' }),
        makeMember({
          id: 'm2',
          firstName: 'Grace',
          lastName: 'Hopper',
          fullName: 'Grace Hopper',
        }),
      ],
    });

    renderScreen();

    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument();
    expect(screen.getByText('Grace Hopper')).toBeInTheDocument();
  });

  it('filters members by user id prefix when searching', async () => {
    mockUsersResult({
      data: [
        makeMember({
          id: 'abc12345-aaaa-bbbb-cccc-dddddddddddd',
          firstName: 'Ada',
          lastName: 'Lovelace',
          fullName: 'Ada Lovelace',
        }),
        makeMember({
          id: 'def67890-eeee-ffff-1111-222222222222',
          firstName: 'Grace',
          lastName: 'Hopper',
          fullName: 'Grace Hopper',
        }),
      ],
    });

    renderScreen();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/^search$/i), 'abc12');

    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument();
    expect(screen.queryByText('Grace Hopper')).not.toBeInTheDocument();
  });

  it('shows the empty state when there are no members', () => {
    mockUsersResult({ data: [] });

    renderScreen();

    expect(screen.getByText(/no members yet/i)).toBeInTheDocument();
  });

  it('shows an error message when the query fails', () => {
    mockUsersResult({
      isPending: false,
      isError: true,
      data: undefined,
    });

    renderScreen();

    expect(screen.getByRole('alert')).toHaveTextContent(/couldn't load members/i);
  });

  it('shows a loading state while the users query is pending', () => {
    mockUsersResult({
      isPending: true,
      isError: false,
      data: undefined,
    });

    renderScreen();

    expect(screen.getByText('loading…')).toBeInTheDocument();
  });

  it('does not render add-member or bulk-add controls', () => {
    mockUsersResult({ data: [] });

    renderScreen();

    expect(screen.queryByRole('button', { name: /add member/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /bulk add/i })).not.toBeInTheDocument();
  });

  it('renders the members/non-members/roles tab switcher for users with manage_roles', () => {
    setAuthed(adminUser([Permission.ManageUsers, Permission.ManageRoles]));
    mockUsersResult({ data: [] });

    renderScreen();

    const group = screen.getByRole('radiogroup', {
      name: /members, non-members, archived, or roles/i,
    });
    expect(group).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'members' })).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'non-members' })).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'roles' })).toBeInTheDocument();
  });

  it('hides only the roles tab when the user lacks manage_roles', () => {
    useAuthStore.setState({
      status: 'authed',
      user: {
        ...baseUser,
        roles: [
          {
            id: 'role-custom',
            name: 'vettor',
            isDefault: false,
            permissions: [Permission.ManageUsers],
          },
        ],
      },
      accessToken: 'tok',
    });
    mockUsersResult({ data: [] });

    renderScreen();

    expect(screen.getByRole('radio', { name: 'members' })).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'non-members' })).toBeInTheDocument();
    expect(screen.queryByRole('radio', { name: 'roles' })).not.toBeInTheDocument();
  });

  it('switches to the non-members tab and shows only non-members', async () => {
    mockUsersResult({
      data: [
        makeMember({ id: 'm1', fullName: 'Ada Member', isMember: true }),
        makeMember({
          id: 'm2',
          fullName: 'Guest Rsvp',
          isMember: false,
          membershipStatus: MembershipStatus.None,
        }),
        attendancePaused,
      ],
    });

    renderScreen();
    const user = userEvent.setup();
    await user.click(screen.getByRole('radio', { name: 'non-members' }));

    expect(screen.getByText('Guest Rsvp')).toBeInTheDocument();
    expect(screen.queryByText('Ada Member')).not.toBeInTheDocument();
    expect(screen.queryByText('Paused Member')).not.toBeInTheDocument();
  });

  it('shows the non-members empty state when there are no non-members', async () => {
    mockUsersResult({
      data: [makeMember({ id: 'm1', fullName: 'Ada Member', isMember: true })],
    });

    renderScreen();
    const user = userEvent.setup();
    await user.click(screen.getByRole('radio', { name: 'non-members' }));

    expect(screen.getByText(/no non-members yet/i)).toBeInTheDocument();
  });

  it('lists archived people with their pause, linked and without selection or filters', async () => {
    mockUsersResult({
      data: [
        makeMember({
          id: 'm9',
          fullName: 'Sam Example',
          isMember: false,
          membershipStatus: MembershipStatus.Archived,
          statusBeforeArchive: MembershipStatus.GuidelinesPaused,
        }),
      ],
    });

    renderScreen();
    const user = userEvent.setup();
    await user.click(screen.getByRole('radio', { name: 'archived' }));

    expect(mockUseUsers).toHaveBeenLastCalledWith('archived');
    const row = screen.getByRole('link', { name: /sam example/i });
    expect(row).toHaveAttribute('href', '/admin/members/m9');
    expect(row).toHaveTextContent('archived');
    expect(row).toHaveTextContent('paused · guidelines');
    expect(screen.queryByText('non-member')).not.toBeInTheDocument();
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument();
    expect(screen.queryByText('filter by')).not.toBeInTheDocument();
  });

  it('shows last-attended date for a member who has attended', () => {
    mockUsersResult({
      data: [
        makeMember({
          id: 'm1',
          fullName: 'Ada Lovelace',
          lastAttendedAt: new Date('2026-03-15T18:00:00Z'),
          attendedCount: 3,
        }),
      ],
    });

    renderScreen();

    expect(screen.getByText(/3 events attended · last attended mar 15, 2026/i)).toBeInTheDocument();
  });

  it('shows "never attended" for a member with no attendance', () => {
    mockUsersResult({
      data: [makeMember({ id: 'm1', fullName: 'Ada Lovelace', lastAttendedAt: null })],
    });

    renderScreen();

    expect(screen.getByText(/never attended/i)).toBeInTheDocument();
  });

  it('sorts members by last attended (most recent first, never-attended last)', async () => {
    mockUsersResult({
      data: [
        makeMember({
          id: 'm1',
          fullName: 'Older Attendee',
          lastAttendedAt: new Date('2026-01-01T00:00:00Z'),
        }),
        makeMember({ id: 'm2', fullName: 'Never Attendee', lastAttendedAt: null }),
        makeMember({
          id: 'm3',
          fullName: 'Recent Attendee',
          lastAttendedAt: new Date('2026-06-01T00:00:00Z'),
        }),
      ],
    });

    renderScreen();
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText(/^sort by$/i), 'lastAttended');

    // Member rows are links; their order in the DOM reflects the sort.
    const rowNames = screen
      .getAllByRole('link')
      .map((link) => link.querySelector('p')?.textContent ?? '');
    expect(rowNames).toEqual(['Recent Attendee', 'Older Attendee', 'Never Attendee']);
  });

  it('marks non-members with a badge and renders them as non-clickable rows', () => {
    mockUsersResult({
      data: [
        makeMember({ id: 'm1', fullName: 'Ada Member', isMember: true }),
        makeMember({
          id: 'm2',
          fullName: 'Guest Rsvp',
          isMember: false,
          membershipStatus: MembershipStatus.None,
        }),
      ],
    });

    renderScreen();

    expect(screen.getByText('non-member')).toBeInTheDocument();
    // Only the member row is a link; the non-member row is a plain div.
    const links = screen.getAllByRole('link');
    expect(links).toHaveLength(1);
    expect(links[0]?.textContent).toContain('Ada Member');
  });

  it('labels pause kinds and links attendance-paused members as members', () => {
    mockUsersResult({
      data: [
        makeMember({
          id: 'm1',
          fullName: 'Ada Member',
          membershipStatus: MembershipStatus.GuidelinesPaused,
        }),
        attendancePaused,
      ],
    });

    renderScreen();

    expect(screen.getByText('paused · guidelines')).toBeInTheDocument();
    expect(screen.getByText('paused · event rqmt')).toBeInTheDocument();
    expect(screen.queryByText('non-member')).not.toBeInTheDocument();
    expect(screen.getAllByRole('link')).toHaveLength(2);
  });

  it('shows total count when no filters are active', () => {
    mockUsersResult({
      data: [
        makeMember({ id: 'm1', fullName: 'Ada Lovelace' }),
        makeMember({ id: 'm2', fullName: 'Grace Hopper' }),
        makeMember({ id: 'm3', fullName: 'Alan Turing' }),
      ],
    });

    renderScreen();

    expect(screen.getByText('3 users')).toBeInTheDocument();
  });

  it('shows filtered count as "N of M" when search filter is active', async () => {
    mockUsersResult({
      data: [
        makeMember({ id: 'm1', fullName: 'Ada Lovelace' }),
        makeMember({ id: 'm2', fullName: 'Grace Hopper' }),
        makeMember({ id: 'm3', fullName: 'Alan Turing' }),
      ],
    });

    renderScreen();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/^search$/i), 'Ada');

    expect(screen.getByText('1 of 3 users')).toBeInTheDocument();
  });

  it('shows filtered count as "N of M" when role filter is active', async () => {
    setAuthed(adminUser([Permission.ManageUsers, Permission.ManageRoles]));
    vi.mocked(useRoles).mockReturnValue({
      data: [
        { id: 'r1', name: 'organizer', isDefault: false, permissions: [] },
        { id: 'r2', name: 'core', isDefault: false, permissions: [] },
      ],
      isPending: false,
      isError: false,
    } as unknown as ReturnType<typeof useRoles>);
    mockUsersResult({
      data: [
        makeMember({
          id: 'm1',
          fullName: 'Ada Lovelace',
          roles: [{ id: 'r1', name: 'organizer', isDefault: false, permissions: [] }],
        }),
        makeMember({
          id: 'm2',
          fullName: 'Grace Hopper',
          roles: [{ id: 'r2', name: 'core', isDefault: false, permissions: [] }],
        }),
        makeMember({ id: 'm3', fullName: 'Alan Turing', roles: [] }),
      ],
    });

    renderScreen();
    const user = userEvent.setup();
    // Open the role filter dropdown and select 'organizer'
    await user.click(screen.getByRole('button', { name: /all roles/i }));
    await user.click(screen.getByRole('checkbox', { name: 'organizer' }));

    expect(screen.getByText('1 of 3 users')).toBeInTheDocument();
  });

  it('filters to users who never attended and are not in whatsapp', async () => {
    mockUsersResult({
      data: [
        makeMember({
          id: 'm1',
          fullName: 'Ada Lovelace',
          lastAttendedAt: new Date('2026-01-05T00:00:00Z'),
          hasJoinedWhatsapp: true,
        }),
        makeMember({ id: 'm2', fullName: 'Grace Hopper', hasJoinedWhatsapp: true }),
        makeMember({ id: 'm3', fullName: 'Alan Turing' }),
      ],
    });

    renderScreen();
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: /everyone/i }));
    await user.click(screen.getByRole('checkbox', { name: 'never attended an event' }));

    expect(screen.getByText('2 of 3 users')).toBeInTheDocument();

    await user.click(screen.getByRole('checkbox', { name: 'not in whatsapp' }));

    expect(screen.getByText('1 of 3 users')).toBeInTheDocument();
    expect(screen.getByText('Alan Turing')).toBeInTheDocument();
  });

  it('shows single user count without "of" format', () => {
    mockUsersResult({
      data: [makeMember({ id: 'm1', fullName: 'Ada Lovelace' })],
    });

    renderScreen();

    expect(screen.getByText('1 user')).toBeInTheDocument();
  });
});
