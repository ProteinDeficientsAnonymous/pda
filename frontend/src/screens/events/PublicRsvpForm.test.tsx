import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import type * as ReactRouterDom from 'react-router-dom';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { makeEvent, makePaidEvent } from '@/test/fixtures';

import { PublicRsvpForm } from './PublicRsvpForm';

const submitMutate = vi.hoisted(() => vi.fn());
const checkPhoneMutate = vi.hoisted(() => vi.fn());
vi.mock('@/api/publicRsvp', () => ({
  useSubmitPublicRsvp: () => ({ mutateAsync: submitMutate, isPending: false }),
  useCheckPublicRsvpPhone: () => ({ mutateAsync: checkPhoneMutate, isPending: false }),
}));

const navigateMock = vi.hoisted(() => vi.fn());
vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof ReactRouterDom>();
  return { ...actual, useNavigate: () => navigateMock };
});

function renderForm(event = makeEvent(), onSuccess = vi.fn()) {
  return render(
    <MemoryRouter>
      <PublicRsvpForm event={event} onSuccess={onSuccess} />
    </MemoryRouter>,
  );
}

function fillPhoneStep(phone = '4155550123') {
  fireEvent.click(screen.getByRole('button', { name: "i'm going" }));
  fireEvent.change(screen.getByLabelText(/phone number/i), { target: { value: phone } });
  fireEvent.click(screen.getByRole('button', { name: 'continue' }));
}

async function fillRequired() {
  checkPhoneMutate.mockResolvedValue({ status: 'new' });
  fillPhoneStep();
  await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
  fireEvent.change(screen.getByLabelText('first name'), { target: { value: 'Ada' } });
  fireEvent.change(screen.getByLabelText('email'), { target: { value: 'ada@example.com' } });
}

describe('PublicRsvpForm', () => {
  beforeEach(() => {
    submitMutate.mockReset();
    submitMutate.mockResolvedValue({
      event: { id: 'ev1' },
      rsvp: { status: 'attending', has_plus_one: false },
    });
    checkPhoneMutate.mockReset();
    navigateMock.mockReset();
  });

  it('submits the correct payload shape', async () => {
    const onSuccess = vi.fn();
    renderForm(makeEvent(), onSuccess);
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await waitFor(() => expect(submitMutate).toHaveBeenCalled());
    expect(submitMutate).toHaveBeenCalledWith({
      eventId: 'ev1',
      payload: expect.objectContaining({
        first_name: 'Ada',
        email: 'ada@example.com',
        phone_number: '+14155550123',
        status: 'attending',
        has_plus_one: false,
        website: '',
      }),
    });
    await waitFor(() => expect(onSuccess).toHaveBeenCalled());
  });

  it('never renders the plus-one toggle even when allowPlusOnes is true', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new', rsvp_token: '' });
    renderForm(makeEvent({ allowPlusOnes: true }));
    fillPhoneStep();
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    expect(screen.queryByRole('switch')).not.toBeInTheDocument();
    expect(screen.queryByText(/your \+1 must be vegan too/i)).not.toBeInTheDocument();
  });

  it('shows only going/maybe status options in step one', () => {
    renderForm();
    expect(screen.getByRole('button', { name: "i'm going" })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'maybe' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: "can't go" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/phone number/i)).not.toBeInTheDocument();
  });

  it('advances to the phone step after picking a status', () => {
    renderForm();
    fireEvent.click(screen.getByRole('button', { name: 'maybe' }));
    expect(screen.getByLabelText(/phone number/i)).toBeInTheDocument();
  });

  it('advances to the contact-details step after the phone check resolves new', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new' });
    renderForm();
    fireEvent.click(screen.getByRole('button', { name: 'maybe' }));
    fireEvent.change(screen.getByLabelText(/phone number/i), {
      target: { value: '+14155550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'continue' }));
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    expect(screen.getByText('maybe')).toBeInTheDocument();
  });

  it('redirects members to /login with their phone in state', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'member' });
    renderForm();
    fillPhoneStep('4155550123');
    await waitFor(() => expect(navigateMock).toHaveBeenCalled());
    expect(navigateMock).toHaveBeenCalledWith('/login', {
      state: { phone: '+14155550123', redirect: '/events/test-event' },
    });
    expect(screen.queryByLabelText('first name')).not.toBeInTheDocument();
  });

  it('shows a check-your-email message for existing non-members', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'non_member' });
    renderForm();
    fillPhoneStep();
    await screen.findByText(
      'we recognized your number — check your email for a link to manage your rsvp',
    );
    expect(screen.queryByLabelText('first name')).not.toBeInTheDocument();
  });

  it('lets a recognized non-member go back and retry with a different number', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'non_member' });
    renderForm();
    fillPhoneStep();
    await screen.findByText(
      'we recognized your number — check your email for a link to manage your rsvp',
    );
    fireEvent.click(screen.getByRole('button', { name: 'use a different number' }));
    expect(screen.getByLabelText(/phone number/i)).toBeInTheDocument();
    expect(
      screen.queryByText(
        'we recognized your number — check your email for a link to manage your rsvp',
      ),
    ).not.toBeInTheDocument();
  });

  it('lets you change the status and go back to step one from the details step', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new' });
    renderForm();
    fireEvent.click(screen.getByRole('button', { name: 'maybe' }));
    fireEvent.change(screen.getByLabelText(/phone number/i), {
      target: { value: '+14155550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'continue' }));
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'change' }));
    expect(screen.getByRole('button', { name: "i'm going" })).toBeInTheDocument();
    expect(screen.queryByLabelText('first name')).not.toBeInTheDocument();
  });

  it('preserves the confirmed phone after "change" so the phone step is skipped', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new' });
    renderForm();
    fireEvent.click(screen.getByRole('button', { name: 'maybe' }));
    fireEvent.change(screen.getByLabelText(/phone number/i), {
      target: { value: '+14155550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'continue' }));
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'change' }));
    fireEvent.click(screen.getByRole('button', { name: "i'm going" }));
    expect(checkPhoneMutate).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText('first name')).toBeInTheDocument();
  });

  it('submits maybe status chosen in step one', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new' });
    const onSuccess = vi.fn();
    renderForm(makeEvent(), onSuccess);
    fireEvent.click(screen.getByRole('button', { name: 'maybe' }));
    fireEvent.change(screen.getByLabelText(/phone number/i), {
      target: { value: '+14155550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'continue' }));
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('first name'), { target: { value: 'Ada' } });
    fireEvent.change(screen.getByLabelText('email'), { target: { value: 'ada@example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await waitFor(() => expect(submitMutate).toHaveBeenCalled());
    expect(submitMutate).toHaveBeenCalledWith({
      eventId: 'ev1',
      payload: expect.objectContaining({ status: 'maybe' }),
    });
  });

  it('shows join the waitlist instead of going when the event is at capacity', () => {
    renderForm(makeEvent({ maxAttendees: 2, attendingCount: 2 }));
    expect(screen.getByRole('button', { name: 'join the waitlist' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: "i'm going" })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'maybe' })).toBeInTheDocument();
  });

  it('submits attending status and shows join the waitlist copy when at capacity', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new' });
    submitMutate.mockResolvedValue({
      event: { id: 'ev1' },
      rsvp: { status: 'waitlisted', has_plus_one: false },
    });
    const onSuccess = vi.fn();
    renderForm(makeEvent({ maxAttendees: 2, attendingCount: 2 }), onSuccess);
    fireEvent.click(screen.getByRole('button', { name: 'join the waitlist' }));
    fireEvent.change(screen.getByLabelText(/phone number/i), {
      target: { value: '+14155550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'continue' }));
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    expect(screen.getByText('join the waitlist')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('first name'), { target: { value: 'Ada' } });
    fireEvent.change(screen.getByLabelText('email'), { target: { value: 'ada@example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await waitFor(() => expect(submitMutate).toHaveBeenCalled());
    expect(submitMutate).toHaveBeenCalledWith({
      eventId: 'ev1',
      payload: expect.objectContaining({ status: 'attending' }),
    });
    await waitFor(() => expect(onSuccess).toHaveBeenCalled());
  });

  it('shows a 409 inline error with a sign-in link', async () => {
    submitMutate.mockRejectedValue({ isAxiosError: true, response: { status: 409 } });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText('looks like you already have an account — sign in to rsvp');
    expect(screen.getByRole('link', { name: 'sign in' })).toHaveAttribute(
      'href',
      '/login?redirect=%2Fevents%2Ftest-event',
    );
  });

  it('focuses the submit error alert so it is not missed below the fold', async () => {
    submitMutate.mockRejectedValue({ isAxiosError: true, response: { status: 429 } });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    const alert = await screen.findByRole('alert');
    await waitFor(() => expect(alert).toHaveFocus());
  });

  it('shows a neutral no-oracle error without a sign-in link on a 409 email collision', async () => {
    submitMutate.mockRejectedValue({
      isAxiosError: true,
      response: {
        status: 409,
        data: { detail: [{ code: 'event.rsvp_could_not_be_created' }] },
      },
    });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText(
      "we couldn't set up your rsvp with those details — double-check your email and phone, or reach out and we'll help",
    );
    expect(screen.queryByRole('link', { name: 'sign in' })).not.toBeInTheDocument();
  });

  it('tells someone whose email has an account that a sign-in link is on its way', async () => {
    submitMutate.mockRejectedValue({
      isAxiosError: true,
      response: { status: 409, data: { detail: [{ code: 'event.sign_in_link_emailed' }] } },
    });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText(
      "looks like you already have an account with this email — we've emailed you a sign-in link",
    );
    expect(screen.getByRole('link', { name: 'sign in' })).toHaveAttribute(
      'href',
      '/login?redirect=%2Fevents%2Ftest-event',
    );
  });

  it('points a returning rsvper with a new phone at the emailed link', async () => {
    submitMutate.mockRejectedValue({
      isAxiosError: true,
      response: { status: 409, data: { detail: [{ code: 'event.rsvp_link_emailed' }] } },
    });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText(
      "this email is already on an rsvp with a different phone number — we've emailed you a link to rsvp from there",
    );
    expect(screen.queryByRole('link', { name: 'sign in' })).not.toBeInTheDocument();
  });

  it('shows a reach-out message without a sign-in link when the phone matches an archived account', async () => {
    submitMutate.mockRejectedValue({
      isAxiosError: true,
      response: {
        status: 403,
        data: { detail: [{ code: 'auth.account_archived' }] },
      },
    });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText("we couldn't set up your rsvp — reach out and we'll help");
    expect(screen.queryByRole('link', { name: 'sign in' })).not.toBeInTheDocument();
  });

  it('shows a 429 rate-limit error', async () => {
    submitMutate.mockRejectedValue({ isAxiosError: true, response: { status: 429 } });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText("you're rsvping too fast — try again in a few minutes");
  });

  it('surfaces the backend message from a 400 response', async () => {
    submitMutate.mockRejectedValue({
      isAxiosError: true,
      response: { status: 400, data: { detail: "this event is full — you can't bring a +1" } },
    });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText("this event is full — you can't bring a +1");
  });

  it('surfaces the backend message from a 422 response', async () => {
    submitMutate.mockRejectedValue({
      isAxiosError: true,
      response: { status: 422, data: { detail: 'name contains invalid characters' } },
    });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText('name contains invalid characters');
  });

  it('falls back to the generic message when a 400 has no actionable body', async () => {
    submitMutate.mockRejectedValue({ isAxiosError: true, response: { status: 400 } });
    renderForm();
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText('something went wrong — try again');
  });

  it('renders the hidden honeypot field', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new' });
    renderForm();
    fillPhoneStep();
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    const hp = screen.getByLabelText('website (leave blank)');
    expect(hp).toHaveAttribute('name', 'website');
    expect(hp).toHaveAttribute('tabindex', '-1');
  });

  it('renders the comment field in step two', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new' });

    renderForm();

    fillPhoneStep();

    expect(await screen.findByLabelText('comment (optional)')).toBeInTheDocument();
  });

  it('includes a non-empty comment in the submitted payload', async () => {
    const onSuccess = vi.fn();

    renderForm(makeEvent(), onSuccess);

    await fillRequired();

    fireEvent.change(screen.getByLabelText('comment (optional)'), {
      target: { value: 'bringing snacks' },
    });

    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));

    await waitFor(() => expect(submitMutate).toHaveBeenCalled());

    expect(submitMutate).toHaveBeenCalledWith(
      expect.objectContaining({
        payload: expect.objectContaining({
          comment: 'bringing snacks',
        }),
      }),
    );
  });

  it('omits comment from payload when the field is blank', async () => {
    const onSuccess = vi.fn();

    renderForm(makeEvent(), onSuccess);

    await fillRequired();

    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));

    await waitFor(() => expect(submitMutate).toHaveBeenCalled());

    expect(submitMutate).toHaveBeenCalledWith(
      expect.objectContaining({
        payload: expect.objectContaining({
          comment: null,
        }),
      }),
    );
  });

  it('shows an inline error and does not submit when the first name has invalid characters', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new', rsvp_token: '' });
    renderForm();
    fillPhoneStep();
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('first name'), { target: { value: 'John3' } });
    fireEvent.change(screen.getByLabelText('email'), { target: { value: 'ada@example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText('letters, spaces, hyphens, and apostrophes only');
    expect(submitMutate).not.toHaveBeenCalled();
  });

  it('submits the form on cmd+enter from the comment field', async () => {
    const onSuccess = vi.fn();
    renderForm(makeEvent(), onSuccess);
    await fillRequired();
    fireEvent.keyDown(screen.getByLabelText('comment (optional)'), {
      key: 'Enter',
      metaKey: true,
    });
    await waitFor(() => expect(submitMutate).toHaveBeenCalled());
    await waitFor(() => expect(onSuccess).toHaveBeenCalled());
  });

  it('shows an inline error and does not submit when the phone is edited to an invalid number', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new', rsvp_token: '' });
    renderForm();
    fillPhoneStep();
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('first name'), { target: { value: 'Ada' } });
    fireEvent.change(screen.getByLabelText('email'), { target: { value: 'ada@example.com' } });
    fireEvent.change(screen.getByLabelText(/phone/i), { target: { value: '+1 202' } });
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await screen.findByText('invalid phone number');
    expect(submitMutate).not.toHaveBeenCalled();
  });
});

describe('PublicRsvpForm payment confirmation gate', () => {
  const paidEvent = makePaidEvent();

  beforeEach(() => {
    submitMutate.mockReset();
    submitMutate.mockResolvedValue({
      event: { id: 'ev1' },
      rsvp: { status: 'attending', has_plus_one: false },
    });
    checkPhoneMutate.mockReset();
    navigateMock.mockReset();
  });

  it('shows the payment step instead of submitting on a paid event', async () => {
    const onSuccess = vi.fn();
    renderForm(paidEvent, onSuccess);
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    expect(await screen.findByRole('button', { name: /yes, i paid/i })).toBeInTheDocument();
    expect(submitMutate).not.toHaveBeenCalled();
  });

  it('skips the payment step when joining the waitlist', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new' });
    renderForm(makePaidEvent({ maxAttendees: 2, attendingCount: 2 }), vi.fn());
    fireEvent.click(screen.getByRole('button', { name: 'join the waitlist' }));
    fireEvent.change(screen.getByLabelText(/phone number/i), {
      target: { value: '+14155550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'continue' }));
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('first name'), { target: { value: 'Ada' } });
    fireEvent.change(screen.getByLabelText('email'), { target: { value: 'ada@example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await waitFor(() => expect(submitMutate).toHaveBeenCalled());
    expect(screen.queryByRole('button', { name: /yes, i paid/i })).not.toBeInTheDocument();
    expect(submitMutate).toHaveBeenCalledWith({
      eventId: 'ev1',
      payload: expect.objectContaining({ status: 'attending', paid_confirmed: false }),
    });
  });

  it('opens the payment step when the server asks for payment', async () => {
    submitMutate.mockRejectedValueOnce({
      isAxiosError: true,
      response: {
        status: 400,
        data: { detail: [{ code: 'event.payment_confirmation_required' }] },
      },
    });
    checkPhoneMutate.mockResolvedValue({ status: 'new' });
    renderForm(makePaidEvent({ maxAttendees: 2, attendingCount: 2 }), vi.fn());
    fireEvent.click(screen.getByRole('button', { name: 'join the waitlist' }));
    fireEvent.change(screen.getByLabelText(/phone number/i), {
      target: { value: '+14155550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'continue' }));
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('first name'), { target: { value: 'Ada' } });
    fireEvent.change(screen.getByLabelText('email'), { target: { value: 'ada@example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));

    fireEvent.click(await screen.findByRole('button', { name: /yes, i paid/i }));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    await waitFor(() => {
      expect(submitMutate).toHaveBeenLastCalledWith({
        eventId: 'ev1',
        payload: expect.objectContaining({ status: 'attending', paid_confirmed: true }),
      });
    });
  });

  it('submits with paid_confirmed after the payment step', async () => {
    const onSuccess = vi.fn();
    renderForm(paidEvent, onSuccess);
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    fireEvent.click(await screen.findByRole('button', { name: /yes, i paid/i }));
    await waitFor(() => expect(submitMutate).toHaveBeenCalled());
    expect(submitMutate).toHaveBeenCalledWith({
      eventId: 'ev1',
      payload: expect.objectContaining({ status: 'attending', paid_confirmed: true }),
    });
    await waitFor(() => expect(onSuccess).toHaveBeenCalled());
  });

  it('returns to the form from the payment step', async () => {
    renderForm(paidEvent);
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    fireEvent.click(await screen.findByRole('button', { name: /back/i }));
    expect(screen.getByRole('button', { name: 'rsvp' })).toBeInTheDocument();
    expect(submitMutate).not.toHaveBeenCalled();
  });

  it('skips the payment step for maybe', async () => {
    checkPhoneMutate.mockResolvedValue({ status: 'new' });
    renderForm(paidEvent);
    fireEvent.click(screen.getByRole('button', { name: 'maybe' }));
    fireEvent.change(screen.getByLabelText(/phone number/i), {
      target: { value: '4155550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'continue' }));
    await waitFor(() => expect(screen.getByLabelText('first name')).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('first name'), { target: { value: 'Ada' } });
    fireEvent.change(screen.getByLabelText('email'), { target: { value: 'ada@example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await waitFor(() => expect(submitMutate).toHaveBeenCalled());
  });

  it('skips the payment step on a free event', async () => {
    renderForm(makeEvent());
    await fillRequired();
    fireEvent.click(screen.getByRole('button', { name: 'rsvp' }));
    await waitFor(() => expect(submitMutate).toHaveBeenCalled());
  });
});
