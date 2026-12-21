import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AxiosError, type AxiosResponse } from 'axios';
import { Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { useEvent } from '@/api/events';
import { EventType, InvitePermission } from '@/models/event';
import { Permission } from '@/models/permissions';
import { MembershipStatus, type User } from '@/models/user';
import { setAuthed, setUnauthed } from '@/test/auth';
import { makeEvent, makeUser, makeUserWithPermissions } from '@/test/fixtures';
import { renderWithProviders } from '@/test/render';

import EventDetailScreen from './EventDetailScreen';

vi.mock('@/api/events', () => ({
  useEvent: vi.fn(),
  eventKeys: {
    all: ['events'],
    list: vi.fn(),
    detail: vi.fn(),
  },
}));

// Stub sub-components that make their own mutations/queries
vi.mock('./MyRsvpSection', () => ({
  MyRsvpSection: () => <div data-testid="rsvp-section" />,
}));

vi.mock('./InviteDialog', () => ({
  InviteDialog: () => null,
}));

vi.mock('@/utils/datetime', () => ({
  formatEventDateTime: vi.fn().mockReturnValue('Saturday, Jan 1 · 6:00 PM'),
}));

const mockUseEvent = vi.mocked(useEvent);

const BASE_EVENT = makeEvent({
  description: 'A test event description',
  startDatetime: new Date('2024-06-01T18:00:00Z'),
  endDatetime: new Date('2024-06-01T20:00:00Z'),
  location: '123 Main St, Brooklyn, NY',
  whatsappLink: 'https://chat.whatsapp.com/abc',
  attendingCount: 0,
  createdById: 'user1',
  createdByName: 'Alice',
  coHostIds: ['user1'],
  guests: [],
  invitePermission: InvitePermission.CoHostsOnly,
});

const AUTHED_USER = makeUser({
  id: 'user-me',
  phoneNumber: '+12125550001',
  firstName: 'Test',
  lastName: 'Member',
  fullName: 'Test Member',
  email: 'test@example.com',
});

function renderScreen(eventId = 'ev1', search = '') {
  window.history.replaceState(null, '', `/events/${eventId}${search}`);
  return renderWithProviders(
    <Routes>
      <Route path="/events/:id" element={<EventDetailScreen />} />
      <Route path="/login" element={<div>login page</div>} />
      <Route path="/join" element={<div>join page</div>} />
    </Routes>,
    { route: `/events/${eventId}${search}` },
  );
}

beforeEach(() => {
  setUnauthed();
  vi.clearAllMocks();

  // Default: success with base event
  mockUseEvent.mockReturnValue({
    data: BASE_EVENT,
    isPending: false,
    isError: false,
  } as ReturnType<typeof useEvent>);
});

describe('EventDetailScreen', () => {
  it('renders the event title', () => {
    renderScreen();
    expect(screen.getByRole('heading', { name: /test event/i })).toBeInTheDocument();
  });

  it('shows the club name on a club event', () => {
    mockUseEvent.mockReturnValue({
      data: {
        ...BASE_EVENT,
        eventType: EventType.Club,
        club: { id: 'c1', name: 'book club', requirements: '' },
      },
      isPending: false,
      isError: false,
    } as ReturnType<typeof useEvent>);
    renderScreen();
    expect(screen.getByText('book club')).toBeInTheDocument();
  });

  it('shows location for authenticated member', () => {
    setAuthed(AUTHED_USER);
    renderScreen();

    // LocationSection renders the first segment of the address as a link
    expect(screen.getByRole('link', { name: /123 Main St/i })).toBeInTheDocument();
  });

  it('hides location for unauthenticated guest', () => {
    setUnauthed();
    renderScreen();

    // Location link should not appear — unauthed users see LoginOrJoinSection instead
    expect(screen.queryByRole('link', { name: /123 Main St/i })).not.toBeInTheDocument();
  });

  it('renders the event description', () => {
    renderScreen();
    expect(screen.getByText(/a test event description/i)).toBeInTheDocument();
  });

  it('wraps long unbroken description text so it cannot overflow the viewport (issue 611)', () => {
    const longUrl = `https://example.com/${'x'.repeat(200)}`;
    mockUseEvent.mockReturnValue({
      data: { ...BASE_EVENT, description: `join here ${longUrl}` },
      isPending: false,
      isError: false,
    } as ReturnType<typeof useEvent>);
    renderScreen();

    const namePattern = new RegExp(longUrl.slice(8, 40).replace(/\./g, '\\.'));
    const link = screen.getByRole('link', { name: namePattern });
    const paragraph = link.closest('p');
    expect(paragraph).not.toBeNull();
    // break-words alone doesn't reliably break a spaceless token in WebKit;
    // overflow-wrap:anywhere is what actually forces the break (see RichEditor).
    expect(paragraph).toHaveClass('break-words', '[overflow-wrap:anywhere]');
  });

  it('shows WhatsApp link for authenticated member', () => {
    setAuthed(AUTHED_USER);
    renderScreen();

    expect(screen.getByRole('link', { name: /whatsapp group/i })).toBeInTheDocument();
  });

  it('hides WhatsApp link for unauthenticated guest', () => {
    setUnauthed();
    renderScreen();

    expect(screen.queryByRole('link', { name: /whatsapp group/i })).not.toBeInTheDocument();
  });

  it('shows sign-in and join CTAs for unauthenticated guest', () => {
    setUnauthed();
    renderScreen();

    expect(screen.getByRole('link', { name: /sign in/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /request to join/i })).toBeInTheDocument();
  });

  it('shows event-settings kebab for the creator', () => {
    const creator: User = { ...AUTHED_USER, id: 'user1' };
    setAuthed(creator);
    renderScreen();

    expect(screen.getByRole('button', { name: /event settings/i })).toBeInTheDocument();
  });

  it('hides event-settings kebab from non-host members', () => {
    setAuthed(AUTHED_USER);
    renderScreen();

    expect(screen.queryByRole('button', { name: /event settings/i })).not.toBeInTheDocument();
  });

  it('hides event-settings kebab from unauthenticated guests', () => {
    setUnauthed();
    renderScreen();

    expect(screen.queryByRole('button', { name: /event settings/i })).not.toBeInTheDocument();
  });

  describe('tentative member rsvp gate', () => {
    const TENTATIVE_USER = makeUser({
      ...AUTHED_USER,
      isMember: false,
      membershipStatus: MembershipStatus.Tentative,
    });

    function renderAs(user: User, eventType: string) {
      setAuthed(user);
      mockUseEvent.mockReturnValue({
        data: { ...BASE_EVENT, eventType, rsvpEnabled: true, isPast: false },
        isPending: false,
        isError: false,
      } as ReturnType<typeof useEvent>);
      renderScreen();
    }

    it('swaps the rsvp button for an unlock note on community events', () => {
      renderAs(TENTATIVE_USER, EventType.Community);
      expect(screen.queryByTestId('rsvp-section')).not.toBeInTheDocument();
      expect(
        screen.getByText(/attend an official or club event to unlock rsvps/i),
      ).toBeInTheDocument();
    });

    it.each([EventType.Official, EventType.Club])('lets them rsvp to %s events', (type) => {
      renderAs(TENTATIVE_USER, type);
      expect(screen.getByTestId('rsvp-section')).toBeInTheDocument();
      expect(
        screen.queryByText(/attend an official or club event to unlock rsvps/i),
      ).not.toBeInTheDocument();
    });

    it('full members still get the rsvp button on community events', () => {
      renderAs(AUTHED_USER, EventType.Community);
      expect(screen.getByTestId('rsvp-section')).toBeInTheDocument();
    });
  });

  describe('token-scoped rsvp viewer', () => {
    it('renders the public-rsvp section when rsvp_token is present and the event comes back unlocked', () => {
      setUnauthed();
      mockUseEvent.mockReturnValue({
        data: { ...BASE_EVENT, viewerUserId: 'nm-1' },
        isPending: false,
        isError: false,
      } as ReturnType<typeof useEvent>);

      renderScreen('ev1', '?rsvp_token=tok-123');

      expect(screen.getByRole('link', { name: /123 Main St/i })).toBeInTheDocument();
      expect(screen.queryByText('want to see more?')).not.toBeInTheDocument();
    });

    it('falls back to the public rsvp form when the token did not unlock the event', () => {
      setUnauthed();
      mockUseEvent.mockReturnValue({
        data: {
          ...BASE_EVENT,
          eventType: EventType.Official,
          viewerUserId: null,
          whatsappLink: '',
          location: '',
        },
        isPending: false,
        isError: false,
      } as ReturnType<typeof useEvent>);

      renderScreen('ev1', '?rsvp_token=expired-or-wrong-scope');

      // public-rsvp-eligible event with a rejected token → the rsvp form, not the login wall
      expect(screen.getByRole('heading', { name: 'rsvp' })).toBeInTheDocument();
    });

    it('passes the rsvp_token through to useEvent', () => {
      setUnauthed();
      renderScreen('ev1', '?rsvp_token=tok-abc');

      expect(mockUseEvent).toHaveBeenCalledWith('ev1', undefined, 'tok-abc');
    });

    it('reuses a persisted token when the url has none (issue 873)', () => {
      setUnauthed();
      localStorage.setItem('pda-rsvp-token', 'stored-tok');
      mockUseEvent.mockReturnValue({
        data: { ...BASE_EVENT, viewerUserId: 'nm-1' },
        isPending: false,
        isError: false,
      } as ReturnType<typeof useEvent>);

      renderScreen('ev1');

      expect(mockUseEvent).toHaveBeenCalledWith('ev1', undefined, 'stored-tok');
      expect(screen.getByRole('link', { name: /123 Main St/i })).toBeInTheDocument();
    });

    it('keeps a stored token when viewing an ineligible event (issue 880)', () => {
      setUnauthed();
      localStorage.setItem('pda-rsvp-token', 'valid-tok');
      mockUseEvent.mockReturnValue({
        data: { ...BASE_EVENT, viewerUserId: null },
        isPending: false,
        isError: false,
      } as ReturnType<typeof useEvent>);

      renderScreen('ev1');

      expect(localStorage.getItem('pda-rsvp-token')).toBe('valid-tok');
    });

    it('keeps a stored token even on an eligible event that came back locked (issue 880)', () => {
      // A null viewerUserId can't distinguish a dead token from a live one here,
      // so EventDetailScreen never clears — the /my-rsvps 404 path owns that.
      setUnauthed();
      localStorage.setItem('pda-rsvp-token', 'valid-tok');
      mockUseEvent.mockReturnValue({
        data: {
          ...BASE_EVENT,
          eventType: EventType.Official,
          viewerUserId: null,
        },
        isPending: false,
        isError: false,
      } as ReturnType<typeof useEvent>);

      renderScreen('ev1');

      expect(localStorage.getItem('pda-rsvp-token')).toBe('valid-tok');
    });

    it('ignores a stored token for an authed member', () => {
      setAuthed(AUTHED_USER);
      localStorage.setItem('pda-rsvp-token', 'stored-tok');
      renderScreen('ev1');

      expect(mockUseEvent).toHaveBeenCalledWith('ev1', undefined, undefined);
    });
  });

  describe('error states', () => {
    function mockError(status: number, data?: unknown) {
      const err = new AxiosError('boom');
      err.response = { status, data } as AxiosResponse;
      mockUseEvent.mockReturnValue({
        data: undefined,
        isPending: false,
        isError: true,
        error: err,
      } as unknown as ReturnType<typeof useEvent>);
    }

    it('shows a friendly draft notice for the draft-visibility 403, while a normal load still renders the event', () => {
      mockError(403, {
        detail: [
          { code: 'event.perm_denied', field: null, params: { action: 'view_draft_event' } },
        ],
      });
      const first = renderScreen('ev1');

      expect(screen.getByText('this event is currently in draft mode')).toBeInTheDocument();
      expect(screen.queryByText(/you don't have permission/i)).not.toBeInTheDocument();
      first.unmount();

      mockUseEvent.mockReturnValue({
        data: BASE_EVENT,
        isPending: false,
        isError: false,
      } as ReturnType<typeof useEvent>);
      renderScreen('ev1');

      expect(screen.getByRole('heading', { name: /test event/i })).toBeInTheDocument();
    });

    it('keeps the generic permission message for other 403s', () => {
      mockError(403, {
        detail: [
          {
            code: 'event.perm_denied',
            field: null,
            params: { action: 'view_invite_only_event' },
          },
        ],
      });
      renderScreen('ev1');

      expect(screen.queryByText('this event is currently in draft mode')).not.toBeInTheDocument();
      expect(screen.getByText(/you don't have permission/i)).toBeInTheDocument();
    });

    it('prompts an unauthenticated visitor to log in on 404 instead of a dead end', () => {
      mockError(404);
      renderScreen('ev1');

      expect(screen.getByText(/log in to see this event/i)).toBeInTheDocument();
      expect(screen.queryByText(/try refreshing/i)).not.toBeInTheDocument();

      const loginLink = screen.getByRole('link', { name: /log in/i });
      expect(loginLink).toHaveAttribute('href', '/login?redirect=%2Fevents%2Fev1');
    });

    it('shows a "nothing here" notice on 404 for an authed member instead of a login prompt', () => {
      setAuthed(AUTHED_USER);
      mockError(404);
      renderScreen('ev1');

      expect(screen.getByText(/nothing here/i)).toBeInTheDocument();
      expect(screen.queryByRole('link', { name: /^log in$/i })).not.toBeInTheDocument();
    });

    it('shows a refresh prompt on a generic error', () => {
      mockError(500);
      renderScreen('ev1');

      expect(screen.getByText(/try refreshing/i)).toBeInTheDocument();
    });
  });

  describe('slug redirect', () => {
    it('replaces a uuid url with the slug once the event loads', async () => {
      renderScreen(BASE_EVENT.id);

      await waitFor(() => {
        expect(window.location.pathname).toBe(`/events/${BASE_EVENT.slug}`);
      });
    });

    it('preserves the query string across the redirect', async () => {
      renderScreen(BASE_EVENT.id, '?rsvp_token=abc123');

      await waitFor(() => {
        expect(window.location.pathname + window.location.search).toBe(
          `/events/${BASE_EVENT.slug}?rsvp_token=abc123`,
        );
      });
    });

    it('does not redirect when the url already uses the slug', () => {
      renderScreen(BASE_EVENT.slug);

      expect(window.location.pathname).toBe(`/events/${BASE_EVENT.slug}`);
    });
  });

  describe('event speech menu item', () => {
    const OFFICIAL = makeEvent({
      eventType: EventType.Official,
      coHostIds: ['user-me'],
      createdById: 'user-me',
    });

    function setEvent(event: typeof OFFICIAL) {
      mockUseEvent.mockReturnValue({
        data: event,
        isPending: false,
        isError: false,
      } as ReturnType<typeof useEvent>);
    }

    async function openKebab() {
      await userEvent.click(screen.getByRole('button', { name: /event settings/i }));
    }

    it('shows for a co-host of an official event', async () => {
      setAuthed(AUTHED_USER);
      setEvent(OFFICIAL);
      renderScreen();
      await openKebab();

      expect(screen.getByRole('menuitem', { name: 'event speech' })).toHaveAttribute(
        'href',
        `/events/${OFFICIAL.id}/speech`,
      );
    });

    it('shows for a manage events holder who is not a host', async () => {
      setAuthed(makeUserWithPermissions([Permission.ManageEvents], { id: 'user-me' }));
      setEvent({ ...OFFICIAL, coHostIds: ['someone-else'] });
      renderScreen();
      await openKebab();

      expect(screen.getByRole('menuitem', { name: 'event speech' })).toBeInTheDocument();
    });

    it('opens a speech-only menu when rsvps are off', async () => {
      setAuthed(AUTHED_USER);
      setEvent({ ...OFFICIAL, rsvpEnabled: false });
      renderScreen();
      await openKebab();

      expect(screen.getByRole('menuitem', { name: 'event speech' })).toBeInTheDocument();
      expect(screen.queryByRole('menuitem', { name: 'check-in' })).not.toBeInTheDocument();
    });

    it('is hidden from a non-host', () => {
      setAuthed(AUTHED_USER);
      setEvent({ ...OFFICIAL, coHostIds: ['someone-else'] });
      renderScreen();

      expect(screen.queryByRole('button', { name: /event settings/i })).not.toBeInTheDocument();
    });

    it('shows for a host of a club meetup', async () => {
      setAuthed(AUTHED_USER);
      setEvent({ ...OFFICIAL, eventType: EventType.Club });
      renderScreen();
      await openKebab();

      expect(screen.getByRole('menuitem', { name: 'event speech' })).toBeInTheDocument();
    });

    it('is hidden on a community event', async () => {
      setAuthed(AUTHED_USER);
      setEvent({ ...OFFICIAL, eventType: EventType.Community });
      renderScreen();
      await openKebab();

      expect(screen.queryByRole('menuitem', { name: 'event speech' })).not.toBeInTheDocument();
    });
  });
});
