import { screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { JoinRequestStatus, type JoinRequestSummary } from '@/api/join';
import { RejectionReason } from '@/api/rejectionEmail';
import { MembershipStatus } from '@/models/user';
import { makeRequest } from '@/test/fixtures';
import { renderWithProviders } from '@/test/render';

import { JoinRequestCard } from './JoinRequestCard';

vi.mock('@/api/users', () => ({
  useUpdateUser: vi.fn(() => ({ mutateAsync: vi.fn(), isPending: false })),
}));

function renderCard(request: JoinRequestSummary) {
  return renderWithProviders(
    <JoinRequestCard
      request={request}
      busy={false}
      onDecide={vi.fn()}
      onUnreject={vi.fn()}
      onResend={vi.fn()}
    />,
  );
}

describe('JoinRequestCard tentative', () => {
  it('offers no reject and points to archiving from the members screen', () => {
    renderCard(makeRequest({ status: JoinRequestStatus.TENTATIVE, userId: 'u1' }));

    expect(screen.queryByRole('button', { name: 'reject' })).not.toBeInTheDocument();
    expect(screen.getByText(/tentative members can.t be rejected/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'members screen' })).toHaveAttribute(
      'href',
      '/admin/members/u1',
    );
    expect(screen.queryByText(/pause/)).not.toBeInTheDocument();
  });

  it('offers re-send welcome until they sign in', () => {
    renderCard(makeRequest({ status: JoinRequestStatus.TENTATIVE, onboardedAt: null }));

    expect(screen.getByRole('button', { name: 're-send welcome' })).toBeInTheDocument();
  });

  it('hides re-send welcome once they have signed in', () => {
    renderCard(
      makeRequest({ status: JoinRequestStatus.TENTATIVE, onboardedAt: '2026-01-02T18:00:00Z' }),
    );

    expect(screen.queryByRole('button', { name: 're-send welcome' })).not.toBeInTheDocument();
  });
});

describe('JoinRequestCard decision', () => {
  it('attributes a rejection to whoever last changed the status', () => {
    renderCard(
      makeRequest({
        status: JoinRequestStatus.REJECTED,
        statusChangedAt: '2026-01-02T18:00:00Z',
        statusChangedByName: 'Sam Vettor',
      }),
    );

    expect(screen.getByText(/rejected by sam vettor on jan 2/)).toBeInTheDocument();
  });

  it('shows a closed request as terminal, with who archived them', () => {
    renderCard(
      makeRequest({
        status: JoinRequestStatus.CLOSED,
        statusChangedAt: '2026-01-02T18:00:00Z',
        statusChangedByName: 'Robin Admin',
      }),
    );

    expect(screen.getByText('closed')).toBeInTheDocument();
    expect(screen.getByText(/closed when robin admin archived them on jan 2/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /approve|reject/ })).not.toBeInTheDocument();
  });
});

describe('JoinRequestCard previous archive', () => {
  it('shows when and by whom they were archived', () => {
    renderCard(
      makeRequest({
        previouslyArchived: true,
        previousArchive: {
          archivedAt: '2025-08-14T18:00:00Z',
          archivedByName: 'Robin Admin',
          pausedStatus: null,
        },
      }),
    );

    expect(
      screen.getByText('previously archived on aug 14, 2025 by robin admin'),
    ).toBeInTheDocument();
  });

  it.each([
    [MembershipStatus.GuidelinesPaused, 'while guidelines-paused'],
    [MembershipStatus.AttendancePaused, 'while event rqmt paused'],
  ])('notes the %s pause they were archived under', (pausedStatus, note) => {
    renderCard(
      makeRequest({
        previouslyArchived: true,
        previousArchive: { archivedAt: null, archivedByName: null, pausedStatus },
      }),
    );

    expect(screen.getByText(`previously archived ${note}`)).toBeInTheDocument();
  });

  it('omits the note on a first-time applicant', () => {
    renderCard(makeRequest());

    expect(screen.queryByText(/previously archived on/)).not.toBeInTheDocument();
  });

  it.each([true, false])('blocks a guidelines-paused applicant (whatsapp: %s)', (inWhatsapp) => {
    renderCard(
      makeRequest({
        alreadyInWhatsapp: inWhatsapp,
        previouslyArchived: true,
        previousArchive: {
          archivedAt: null,
          archivedByName: null,
          pausedStatus: MembershipStatus.GuidelinesPaused,
        },
      }),
    );

    expect(
      screen.getByText(/they can’t be approved or sign in until an admin lifts it/),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'approve' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'tentatively approve' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'reject' })).toBeEnabled();
  });

  it.each([
    { pausedStatus: MembershipStatus.AttendancePaused, inWhatsapp: true, button: 'approve' },
    { pausedStatus: null, inWhatsapp: false, button: 'tentatively approve' },
  ])(
    'lets the vetter $button when archived as $pausedStatus',
    ({ pausedStatus, inWhatsapp, button }) => {
      renderCard(
        makeRequest({
          alreadyInWhatsapp: inWhatsapp,
          previouslyArchived: true,
          previousArchive: { archivedAt: null, archivedByName: null, pausedStatus },
        }),
      );

      expect(screen.queryByText(/guidelines pause/)).not.toBeInTheDocument();
      expect(screen.getByRole('button', { name: button })).toBeEnabled();
    },
  );
});

describe('JoinRequestCard archived email', () => {
  const emailArchive = {
    archivedAt: '2025-08-14T18:00:00Z',
    archivedByName: 'Robin Admin',
    pausedStatus: MembershipStatus.GuidelinesPaused,
  };

  it.each([true, false])('blocks approval and names the pause (whatsapp: %s)', (inWhatsapp) => {
    renderCard(makeRequest({ alreadyInWhatsapp: inWhatsapp, userId: null, emailArchive }));

    expect(
      screen.getByText(
        'this email belongs to an account with a different phone number, archived on aug 14, 2025 by robin admin while guidelines-paused',
      ),
    ).toBeInTheDocument();
    expect(screen.getByText(/can’t be approved while that account/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'approve' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'tentatively approve' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'reject' })).toBeEnabled();
  });

  it('only informs when the request already has an account', () => {
    renderCard(makeRequest({ userId: 'user-1', emailArchive }));

    expect(screen.getByText(/this email belongs to an account/)).toBeInTheDocument();
    expect(screen.queryByText(/can’t be approved/)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'tentatively approve' })).toBeEnabled();
  });
});

describe('JoinRequestCard previous rejection', () => {
  it('shows who rejected the earlier request, when, and why', () => {
    renderCard(
      makeRequest({
        previouslyRejected: true,
        previousRejection: {
          statusChangedAt: '2025-11-02T18:00:00Z',
          statusChangedByName: 'Sam Vettor',
          rejectionReason: RejectionReason.OTHER,
          rejectionNote: 'asked about leather boots',
        },
      }),
    );

    expect(
      screen.getByText(/previously rejected by sam vettor on nov 2, 2025/),
    ).toBeInTheDocument();
    expect(screen.getByText('reason: asked about leather boots')).toBeInTheDocument();
  });

  it('omits the note on a first-time applicant', () => {
    renderCard(makeRequest());

    expect(screen.queryByText(/previously rejected by/)).not.toBeInTheDocument();
  });
});

describe('JoinRequestCard answers', () => {
  it('lists each ticked checkbox option on its own line', () => {
    renderCard(
      makeRequest({
        answers: [{ questionId: 'q1', label: 'how did you hear', answer: ['friend', 'instagram'] }],
      }),
    );

    expect(screen.getByText('how did you hear').nextSibling?.textContent).toBe('friend\ninstagram');
  });
});

describe('JoinRequestCard already in whatsapp', () => {
  it('flags the applicant and disables tentative approval', () => {
    renderCard(makeRequest({ alreadyInWhatsapp: true }));

    expect(screen.getByText('already in the whatsapp group')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'tentatively approve' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'approve' })).toBeEnabled();
  });

  it('disables approve and leaves tentative enabled otherwise', () => {
    renderCard(makeRequest());

    expect(screen.queryByText('already in the whatsapp group')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'tentatively approve' })).toBeEnabled();
    expect(screen.getByRole('button', { name: 'approve' })).toBeDisabled();
  });
});
