import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';

import { Permission } from '@/models/permissions';
import { setAuthed } from '@/test/auth';
import { makeUser, makeUserWithPermissions } from '@/test/fixtures';

import AdminHubScreen from './AdminHubScreen';

function renderHub() {
  return render(
    <MemoryRouter>
      <AdminHubScreen />
    </MemoryRouter>,
  );
}

describe('AdminHubScreen', () => {
  it('shows the docs tile for a permitted user', () => {
    const user = makeUser({
      roles: [
        {
          id: 'r1',
          name: 'docs-admin',
          isDefault: true,
          permissions: [Permission.ManageDocuments],
        },
      ],
    });
    setAuthed(user, 'tok-abc');

    renderHub();

    expect(screen.getByText('docs')).toBeInTheDocument();
  });

  it('hides the docs tile for a user without the permission', () => {
    const user = makeUser({ roles: [] });
    setAuthed(user, 'tok-abc');

    renderHub();

    expect(screen.queryByText('docs')).not.toBeInTheDocument();
  });

  it('shows the event speech tile only with the edit_speech_template permission', () => {
    setAuthed(makeUserWithPermissions([Permission.EditSpeechTemplate]));
    const { unmount } = renderHub();
    expect(screen.getByText('event speech')).toBeInTheDocument();
    unmount();

    setAuthed(makeUser({ roles: [] }));
    renderHub();
    expect(screen.queryByText('event speech')).not.toBeInTheDocument();
  });

  it('shows the suggestions tile only with the manage_suggestions permission', () => {
    setAuthed(makeUserWithPermissions([Permission.ManageSuggestions]));
    const { unmount } = renderHub();
    expect(screen.getByText('suggestions')).toBeInTheDocument();
    unmount();

    setAuthed(makeUser({ roles: [] }));
    renderHub();
    expect(screen.queryByText('suggestions')).not.toBeInTheDocument();
  });

  it('shows the email blast tile only with the send_email_blast permission', () => {
    setAuthed(makeUserWithPermissions([Permission.SendEmailBlast]));
    const { unmount } = renderHub();
    expect(screen.getByText('email blast')).toBeInTheDocument();
    unmount();

    setAuthed(makeUser({ roles: [] }));
    renderHub();
    expect(screen.queryByText('email blast')).not.toBeInTheDocument();
  });

  it.each([Permission.ViewEventPlanning, Permission.ManageEventPlanning])(
    'shows the event planning tile for a holder of only %s',
    (perm) => {
      setAuthed(makeUserWithPermissions([perm]));
      renderHub();
      expect(screen.getByText('event planning')).toBeInTheDocument();
    },
  );

  it('hides the event planning tile without a planning permission', () => {
    setAuthed(makeUser({ roles: [] }));
    renderHub();
    expect(screen.queryByText('event planning')).not.toBeInTheDocument();
  });

  it('shows the clubs tile for manage_events', () => {
    setAuthed(makeUserWithPermissions([Permission.ManageEvents]), 'tok-abc');

    renderHub();

    expect(screen.getByText('clubs')).toBeInTheDocument();
  });
});
