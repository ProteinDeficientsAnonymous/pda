import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { Code } from '@/api/validationCodes.gen';
import type { User } from '@/models/user';
import { apiError } from '@/test/apiError';
import { makeUser as makeSharedUser } from '@/test/fixtures';

import MagicLoginScreen from './MagicLoginScreen';

// MagicLoginScreen calls the store's magicLogin action, then reads
// useAuthStore.getState().user to decide where to navigate. We mock the store so
// the action populates a controllable user and getState() returns it.
let currentUser: User | null = null;
const magicLoginMock = vi.fn(async () => {
  // user is seeded per-test before the screen mounts
});

function makeUser(overrides: Partial<User> = {}): User {
  return makeSharedUser({
    id: 'u1',
    firstName: 'Alice',
    lastName: '',
    fullName: 'Alice',
    email: 'alice@example.com',
    ...overrides,
  });
}

vi.mock('@/auth/store', () => ({
  useAuthStore: Object.assign(
    (selector: (s: { magicLogin: typeof magicLoginMock }) => unknown) =>
      selector({ magicLogin: magicLoginMock }),
    { getState: () => ({ user: currentUser }) },
  ),
}));

function LoginProbe() {
  const { state } = useLocation() as { state: { phone?: string } | null };
  return <div>login page {state?.phone}</div>;
}

function renderAt(token: string, redirect?: string) {
  const query = redirect === undefined ? '' : `?redirect=${encodeURIComponent(redirect)}`;
  return render(
    <MemoryRouter initialEntries={[`/magic-login/${token}${query}`]}>
      <Routes>
        <Route path="/magic-login/:token" element={<MagicLoginScreen />} />
        <Route path="/new-password" element={<div>new password page</div>} />
        <Route path="/onboarding" element={<div>onboarding page</div>} />
        <Route path="/consent" element={<div>consent page</div>} />
        <Route path="/calendar" element={<div>calendar page</div>} />
        <Route path="/login" element={<LoginProbe />} />
        <Route path="/events/:slug" element={<div>event page</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('MagicLoginScreen', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    currentUser = null;
  });

  it('offers a rejected applicant the join form instead of a new link', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(403, Code.Auth.AccountRejected));
    renderAt('tok-rejected');
    expect(await screen.findByText(/request to join again/i)).toHaveAttribute('href', '/join');
    expect(screen.queryByText(/send me a new link/i)).toBeNull();
  });

  it('offers an archived member the join form', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(403, Code.Auth.AccountArchived));
    renderAt('tok-archived');
    expect(await screen.findByText('this account is no longer active')).toBeInTheDocument();
    expect(screen.getByText('request to join again')).toHaveAttribute('href', '/join');
  });

  it('should send an expired link to the password step with the entered phone', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(400, Code.Auth.MagicLinkExpiredHasPassword));
    renderAt('tok-expired');
    fireEvent.change(await screen.findByLabelText(/phone number/i), {
      target: { value: '+12025550101' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'continue' }));
    expect(await screen.findByText('login page +12025550101')).toBeInTheDocument();
  });

  it('should offer a new link instead of the phone prompt when there is no password', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(400, Code.Auth.MagicLinkAlreadyUsed));
    renderAt('tok-no-pw');
    expect(
      await screen.findByText("you haven't set a password yet — grab a fresh link below"),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'send me a new link' })).toBeInTheDocument();
    expect(screen.queryByLabelText(/phone number/i)).toBeNull();
  });

  it('should reject an invalid phone on the expired-link screen', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(400, Code.Auth.MagicLinkInvalidOrExpired));
    renderAt('tok-bad');
    fireEvent.click(await screen.findByRole('button', { name: 'continue' }));
    expect(await screen.findByText('enter a valid phone number')).toBeInTheDocument();
  });

  it('sends a signed-in member who reopens their used link to the redirect target', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(400, Code.Auth.MagicLinkAlreadySignedIn));
    renderAt('tok-reused', '/events/picnic');
    expect(await screen.findByText('event page')).toBeInTheDocument();
  });

  it('sends a signed-in member who reopens their used link to the calendar', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(400, Code.Auth.MagicLinkAlreadySignedIn));
    renderAt('tok-reused');
    expect(await screen.findByText('calendar page')).toBeInTheDocument();
  });

  it('tells a non-member they cannot sign in', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(403, Code.Auth.NotAMember));
    renderAt('tok-non-member');
    expect(await screen.findByText("can't sign in")).toBeInTheDocument();
    expect(screen.queryByText(/send me a new link/i)).toBeNull();
  });

  it('routes a needsPasswordReset user (has a name) to /new-password', async () => {
    currentUser = makeUser({ needsPasswordReset: true, firstName: 'Alice', fullName: 'Alice' });
    renderAt('tok-1');
    expect(await screen.findByText('new password page')).toBeInTheDocument();
  });

  it('routes a needsPasswordReset user with NO email to /onboarding (matches the gate)', async () => {
    // Regression: MagicLoginScreen used to send any named user to /new-password,
    // which the gate then bounced to /onboarding. Both must now agree.
    currentUser = makeUser({
      needsPasswordReset: true,
      firstName: 'Alice',
      fullName: 'Alice',
      email: '',
    });
    renderAt('tok-noemail');
    expect(await screen.findByText('onboarding page')).toBeInTheDocument();
  });

  it('routes a needsGuidelinesConsent user to /consent', async () => {
    currentUser = makeUser({ needsGuidelinesConsent: true });
    renderAt('tok-consent');
    expect(await screen.findByText('consent page')).toBeInTheDocument();
  });

  it('routes password setup before consent when both are pending', async () => {
    currentUser = makeUser({
      needsOnboarding: true,
      firstName: '',
      fullName: '',
      needsGuidelinesConsent: true,
    });
    renderAt('tok-both');
    expect(await screen.findByText('onboarding page')).toBeInTheDocument();
  });

  it('routes a plain login (no flags) to /calendar', async () => {
    currentUser = makeUser({ needsPasswordReset: false, needsOnboarding: false });
    renderAt('tok-2');
    expect(await screen.findByText('calendar page')).toBeInTheDocument();
  });

  it('routes a first-time user (needsOnboarding, empty name) to /onboarding', async () => {
    currentUser = makeUser({ needsOnboarding: true, firstName: '', fullName: '' });
    renderAt('tok-3');
    expect(await screen.findByText('onboarding page')).toBeInTheDocument();
  });

  it('consumes the token via the store magicLogin action', async () => {
    currentUser = makeUser();
    renderAt('tok-4');
    await waitFor(() => {
      expect(magicLoginMock).toHaveBeenCalledWith('tok-4');
    });
  });

  it('should land on /calendar when redirect is scheme-relative', async () => {
    currentUser = makeUser();
    renderAt('tok-evil', '//evil.example/phish');
    expect(await screen.findByText('calendar page')).toBeInTheDocument();
  });

  it('should tell a paused user they cannot sign in', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(403, Code.Auth.AccountGuidelinesPaused));
    renderAt('tok-paused');
    expect(await screen.findByText("can't sign in")).toBeInTheDocument();
    expect(
      screen.getByText("your membership is paused — you can't log in right now"),
    ).toBeInTheDocument();
    expect(screen.queryByText('request to join again')).toBeNull();
  });

  it('should keep the cross-user message for other 403s', async () => {
    magicLoginMock.mockRejectedValueOnce(apiError(403));
    renderAt('tok-other');
    expect(await screen.findByText('already signed in')).toBeInTheDocument();
  });

  it('should follow a same-app redirect when login is complete', async () => {
    currentUser = makeUser();
    renderAt('tok-event', '/events/some-slug');
    expect(await screen.findByText('event page')).toBeInTheDocument();
  });

  it.each([
    ['onboarding', { needsOnboarding: true, firstName: '', fullName: '' }, 'onboarding page'],
    [
      'new-password',
      { needsPasswordReset: true, firstName: 'Alice', fullName: 'Alice' },
      'new password page',
    ],
    ['consent', { needsGuidelinesConsent: true }, 'consent page'],
  ] as const)(
    'should ignore redirect when post-auth sends the user to %s',
    async (name, overrides, page) => {
      currentUser = makeUser(overrides);
      renderAt(`tok-${name}`, '/events/some-slug');
      expect(await screen.findByText(page)).toBeInTheDocument();
    },
  );
});
