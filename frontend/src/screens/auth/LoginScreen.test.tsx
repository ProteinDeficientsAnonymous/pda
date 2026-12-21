import { fireEvent, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { Code } from '@/api/validationCodes.gen';
import { useAuthStore } from '@/auth/store';
import { apiError } from '@/test/apiError';
import { setUnauthed } from '@/test/auth';
import { renderWithProviders } from '@/test/render';

import LoginScreen from './LoginScreen';

vi.mock('@/api/join', () => ({
  checkPhone: vi.fn(),
}));

vi.mock('@/api/client');

function renderAt(entry: { pathname: string; state?: unknown }) {
  return renderWithProviders(<LoginScreen />, { route: entry });
}

beforeEach(() => {
  vi.clearAllMocks();
  setUnauthed();
});

describe('LoginScreen phone prefill', () => {
  it('starts on the password step when a valid phone arrives in router state', () => {
    renderAt({ pathname: '/login', state: { phone: '+14155550123' } });

    expect(screen.getByLabelText('password')).toBeInTheDocument();
    expect(screen.queryByRole('textbox', { name: /phone number/i })).not.toBeInTheDocument();
  });

  it('starts on the phone step with no state', () => {
    renderAt({ pathname: '/login' });

    expect(screen.getByRole('textbox', { name: /phone number/i })).toBeInTheDocument();
    expect(screen.queryByLabelText('password')).not.toBeInTheDocument();
  });

  it('ignores an invalid phone in state and stays on the phone step', () => {
    renderAt({ pathname: '/login', state: { phone: 'not-a-phone' } });

    expect(screen.getByRole('textbox', { name: /phone number/i })).toBeInTheDocument();
    expect(screen.queryByLabelText('password')).not.toBeInTheDocument();
  });
});

describe('LoginScreen blocked accounts', () => {
  async function signInAndFail(code: string) {
    useAuthStore.setState({ login: vi.fn().mockRejectedValue(apiError(403, code)) });
    renderAt({ pathname: '/login', state: { phone: '+14155550123' } });
    fireEvent.change(screen.getByLabelText('password'), { target: { value: 'hunter22' } });
    fireEvent.click(screen.getByRole('button', { name: 'sign in' }));
  }

  it('offers an archived member the join form', async () => {
    await signInAndFail(Code.Auth.AccountArchived);

    expect(await screen.findByText('this account is no longer active')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'request to join again' })).toHaveAttribute(
      'href',
      '/join',
    );
  });

  it('does not offer it to a guidelines-paused member', async () => {
    await signInAndFail(Code.Auth.AccountGuidelinesPaused);

    expect(await screen.findByText(/your membership is paused/)).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'request to join again' })).not.toBeInTheDocument();
  });
});
