import { screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { useInPersonPolicy } from '@/api/content';
import { setAuthed, setUnauthed } from '@/test/auth';
import { makeUser } from '@/test/fixtures';
import { renderWithProviders } from '@/test/render';

import InPersonPolicyScreen from './InPersonPolicyScreen';

vi.mock('@/api/content', () => ({
  useInPersonPolicy: vi.fn(),
  useUpdateInPersonPolicy: vi.fn(() => ({ mutateAsync: vi.fn() })),
}));

vi.mock('@/components/RichEditor/RichEditor', () => ({
  RichEditor: () => <div data-testid="rich-editor" />,
}));

const mockUsePolicy = vi.mocked(useInPersonPolicy);

const basePolicyData = {
  content: '',
  contentPm: '',
  contentHtml: '<p>Frequently asked questions</p>',
  updatedAt: '2024-01-01T00:00:00Z',
};

const baseUser = makeUser({
  id: '1',
  phoneNumber: '+15551234567',
  email: 'test@example.com',
  weekStart: 'monday',
});

beforeEach(() => {
  vi.clearAllMocks();
  setUnauthed();
});

describe('InPersonPolicyScreen', () => {
  it('shows loading indicator while fetching', () => {
    mockUsePolicy.mockReturnValue({
      isPending: true,
      isError: false,
      data: undefined,
    } as ReturnType<typeof useInPersonPolicy>);

    renderWithProviders(<InPersonPolicyScreen />);

    expect(screen.getByText('loading…')).toBeInTheDocument();
  });

  it('hides edit button for member without edit_in_person_policy permission', () => {
    const memberUser = {
      ...baseUser,
      roles: [{ id: 'role-1', name: 'member', isDefault: true, permissions: [] }],
    };
    setAuthed(memberUser, 'token');
    mockUsePolicy.mockReturnValue({
      isPending: false,
      isError: false,
      data: basePolicyData,
    } as ReturnType<typeof useInPersonPolicy>);

    renderWithProviders(<InPersonPolicyScreen />);

    expect(screen.queryByRole('button', { name: /edit/i })).not.toBeInTheDocument();
  });

  it('shows edit button for user with edit_in_person_policy permission', () => {
    const editorUser = {
      ...baseUser,
      roles: [
        {
          id: 'role-1',
          name: 'policy-editor',
          isDefault: true,
          permissions: ['edit_in_person_policy'],
        },
      ],
    };
    setAuthed(editorUser, 'token');
    mockUsePolicy.mockReturnValue({
      isPending: false,
      isError: false,
      data: basePolicyData,
    } as ReturnType<typeof useInPersonPolicy>);

    renderWithProviders(<InPersonPolicyScreen />);

    expect(screen.getByRole('button', { name: /edit/i })).toBeInTheDocument();
  });
});
