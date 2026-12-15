import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { RsvpServerStatus, RsvpStatus } from '@/models/event';
import { makeEvent, makePaidEvent } from '@/test/fixtures';

import { RsvpBox } from './RsvpBox';
import type { RsvpQuestionDraft } from './rsvpQuestions';

const base = {
  open: true,
  initialStatus: RsvpStatus.Attending,
  initialHasPlusOne: false,
  allowPlusOnes: true,
  onClose: () => {},
  event: makeEvent(),
};

const fullEvent = makeEvent({ maxAttendees: 2, attendingCount: 2 });

const requiredSelect: RsvpQuestionDraft = {
  id: 'q-transport',
  label: 'how are you getting there?',
  fieldType: 'select',
  options: ['driving', 'transit'],
  required: true,
};

const optionalText: RsvpQuestionDraft = {
  id: 'q-notes',
  label: 'anything else?',
  fieldType: 'textarea',
  options: [],
  required: false,
};

describe('RsvpBox', () => {
  it('shows the comment field in create mode', () => {
    render(<RsvpBox {...base} mode="create" onConfirm={() => {}} />);
    expect(screen.getByRole('textbox')).toBeInTheDocument();
  });

  it('hides the comment field in edit mode', () => {
    render(<RsvpBox {...base} mode="edit" onConfirm={() => {}} />);
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  });

  it('confirms with status, comment, and +1 in create mode', () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} mode="create" onConfirm={onConfirm} />);
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'snacks' } });
    fireEvent.click(screen.getByRole('button', { name: /confirm/i }));
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({
        status: RsvpStatus.Attending,
        comment: 'snacks',
        hasPlusOne: false,
        questionnaireResponses: {},
      }),
      expect.any(Function),
    );
  });

  it('omits comment in edit mode confirm', () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} mode="edit" onConfirm={onConfirm} />);
    fireEvent.click(screen.getByRole('button', { name: /confirm|save/i }));
    expect(onConfirm).toHaveBeenCalledWith(
      expect.not.objectContaining({ comment: expect.anything() }),
      expect.any(Function),
    );
  });

  it('shows a remove rsvp button in edit mode when onRemove is provided', () => {
    render(<RsvpBox {...base} mode="edit" onConfirm={() => {}} onRemove={() => {}} />);
    expect(screen.getByRole('button', { name: /remove rsvp/i })).toBeInTheDocument();
  });

  it('hides the remove rsvp button in create mode', () => {
    render(<RsvpBox {...base} mode="create" onConfirm={() => {}} onRemove={() => {}} />);
    expect(screen.queryByRole('button', { name: /remove rsvp/i })).not.toBeInTheDocument();
  });

  it('calls onRemove when the remove rsvp button is tapped', () => {
    const onRemove = vi.fn();
    render(<RsvpBox {...base} mode="edit" onConfirm={() => {}} onRemove={onRemove} />);
    fireEvent.click(screen.getByRole('button', { name: /remove rsvp/i }));
    expect(onRemove).toHaveBeenCalled();
  });

  it('disables confirm, cancel, and remove buttons when busy', () => {
    render(<RsvpBox {...base} mode="edit" busy onConfirm={() => {}} onRemove={() => {}} />);
    expect(screen.getByRole('button', { name: /save/i })).toBeDisabled();
    expect(screen.getByRole('button', { name: /cancel/i })).toBeDisabled();
    expect(screen.getByRole('button', { name: /remove rsvp/i })).toBeDisabled();
  });

  it('toggling only the +1 button in edit mode preserves the initial status', () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} mode="edit" initialHasPlusOne={false} onConfirm={onConfirm} />);
    fireEvent.click(screen.getByRole('button', { name: /^add \+1$/i }));
    fireEvent.click(screen.getByRole('button', { name: /save/i }));
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({ status: RsvpStatus.Attending, hasPlusOne: true }),
      expect.any(Function),
    );
  });

  it('keeps the +1 button showing "remove +1" after switching to maybe', () => {
    const onConfirm = vi.fn();
    render(
      <RsvpBox
        {...base}
        mode="edit"
        initialStatus={RsvpStatus.Attending}
        initialHasPlusOne
        onConfirm={onConfirm}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: /^maybe$/i }));
    expect(screen.getByRole('button', { name: /^remove \+1$/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /save/i }));
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({ status: RsvpStatus.Maybe, hasPlusOne: true }),
      expect.any(Function),
    );
  });

  it('allows removing the +1 after switching to can’t go', () => {
    const onConfirm = vi.fn();
    render(
      <RsvpBox
        {...base}
        mode="edit"
        initialStatus={RsvpStatus.Attending}
        initialHasPlusOne
        onConfirm={onConfirm}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: /can't go/i }));
    fireEvent.click(screen.getByRole('button', { name: /^remove \+1$/i }));
    fireEvent.click(screen.getByRole('button', { name: /save/i }));
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({ status: RsvpStatus.CantGo, hasPlusOne: false }),
      expect.any(Function),
    );
  });

  it('hides the +1 button when the event does not allow plus ones', () => {
    render(<RsvpBox {...base} mode="edit" allowPlusOnes={false} onConfirm={() => {}} />);
    expect(screen.queryByRole('button', { name: /\+1/i })).not.toBeInTheDocument();
  });

  it('shows the +1 note in place of the button', () => {
    render(
      <RsvpBox
        {...base}
        mode="edit"
        allowPlusOnes={false}
        plusOneNote="this event doesn't allow +1s"
        onConfirm={() => {}}
      />,
    );
    expect(screen.getByText("this event doesn't allow +1s")).toBeInTheDocument();
  });

  it('ignores the +1 note when +1s are allowed', () => {
    render(<RsvpBox {...base} mode="edit" plusOneNote="unused" onConfirm={() => {}} />);
    expect(screen.queryByText('unused')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^add \+1$/i })).toBeInTheDocument();
  });

  it('shows the comment field in edit mode when allowComment is true', () => {
    render(<RsvpBox {...base} mode="edit" allowComment onConfirm={() => {}} />);
    expect(screen.getByRole('textbox')).toBeInTheDocument();
  });

  it('hides the comment field in create mode when allowComment is false', () => {
    render(<RsvpBox {...base} mode="create" allowComment={false} onConfirm={() => {}} />);
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  });

  it('shows "join the waitlist" instead of "i\'m going" when at capacity', () => {
    render(<RsvpBox {...base} event={fullEvent} mode="create" onConfirm={() => {}} />);
    expect(screen.getAllByRole('button', { name: /^join the waitlist$/i })).toHaveLength(2);
    expect(screen.queryByRole('button', { name: /^i'm going$/i })).not.toBeInTheDocument();
  });

  it('confirms with the attending status when joining the waitlist', () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} event={fullEvent} mode="create" onConfirm={onConfirm} />);
    const buttons = screen.getAllByRole('button', { name: /^join the waitlist$/i });
    const confirmButton = buttons.at(-1);
    if (!confirmButton) throw new Error('expected a join the waitlist confirm button');
    fireEvent.click(confirmButton);
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({ status: RsvpStatus.Attending }),
      expect.any(Function),
    );
  });

  it('should show questions when attending', () => {
    render(
      <RsvpBox
        {...base}
        mode="create"
        questions={[requiredSelect, optionalText]}
        onConfirm={() => {}}
      />,
    );
    expect(screen.getByText('how are you getting there?')).toBeInTheDocument();
    expect(screen.getByLabelText('anything else?')).toBeInTheDocument();
  });

  it('should keep status controls outside the questions/comment scroll region', () => {
    render(<RsvpBox {...base} mode="create" questions={[requiredSelect]} onConfirm={() => {}} />);
    const scroll = screen.getByTestId('rsvp-details-scroll');
    expect(scroll).toContainElement(screen.getByText('how are you getting there?'));
    expect(scroll).toContainElement(screen.getByLabelText('comment (optional)'));
    const controls = screen.getByTestId('rsvp-status-controls');
    expect(scroll).not.toContainElement(screen.getByRole('button', { name: /i'm going/i }));
    expect(scroll).not.toContainElement(screen.getByRole('button', { name: /add \+1/i }));
    expect(scroll).not.toContainElement(screen.getByRole('button', { name: /^confirm$/i }));
    // Status/+1 sit in a shrink-0 shell so the height-capped column cannot clip
    // the pills into RsvpStatusPicker's overflow-x scrollport.
    expect(controls).toHaveClass('shrink-0');
    expect(controls).toContainElement(screen.getByRole('button', { name: /i'm going/i }));
    expect(controls).toContainElement(screen.getByRole('button', { name: /add \+1/i }));
  });

  it('should hide questions when status is can’t go', () => {
    render(<RsvpBox {...base} mode="create" questions={[requiredSelect]} onConfirm={() => {}} />);
    fireEvent.click(screen.getByRole('button', { name: /can't go/i }));
    expect(screen.queryByText('how are you getting there?')).not.toBeInTheDocument();
  });

  it('should hide questions when status is maybe', () => {
    render(<RsvpBox {...base} mode="create" questions={[requiredSelect]} onConfirm={() => {}} />);
    fireEvent.click(screen.getByRole('button', { name: /^maybe$/i }));
    expect(screen.queryByText('how are you getting there?')).not.toBeInTheDocument();
  });

  it('should allow confirm for maybe without answering required questions', () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} mode="create" questions={[requiredSelect]} onConfirm={onConfirm} />);
    fireEvent.click(screen.getByRole('button', { name: /^maybe$/i }));
    fireEvent.click(screen.getByRole('button', { name: /confirm/i }));
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({ status: RsvpStatus.Maybe, questionnaireResponses: {} }),
      expect.any(Function),
    );
  });

  it('should block confirm when a required question is unanswered', () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} mode="create" questions={[requiredSelect]} onConfirm={onConfirm} />);
    fireEvent.click(screen.getByRole('button', { name: /confirm/i }));
    expect(onConfirm).not.toHaveBeenCalled();
    expect(screen.getByText('required', { selector: 'p' })).toBeInTheDocument();
    expect(
      screen.getByRole('combobox', { name: 'how are you getting there? · required' }),
    ).toHaveAttribute('aria-invalid', 'true');
  });

  it('should show a message by the buttons and scroll to the missing question on confirm', () => {
    const scrollIntoView = vi.spyOn(Element.prototype, 'scrollIntoView');
    render(<RsvpBox {...base} mode="create" questions={[requiredSelect]} onConfirm={() => {}} />);
    fireEvent.click(screen.getByRole('button', { name: /confirm/i }));
    expect(
      screen.getByText('please answer the required questions above to continue'),
    ).toBeInTheDocument();
    expect(scrollIntoView).toHaveBeenCalled();
  });

  it('should confirm after answering required questions', () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} mode="create" questions={[requiredSelect]} onConfirm={onConfirm} />);
    fireEvent.change(
      screen.getByRole('combobox', { name: 'how are you getting there? · required' }),
      {
        target: { value: 'driving' },
      },
    );
    fireEvent.click(screen.getByRole('button', { name: /confirm/i }));
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({
        status: RsvpStatus.Attending,
        questionnaireResponses: { 'q-transport': 'driving' },
      }),
      expect.any(Function),
    );
  });

  it('should allow confirm for can’t go without answering required questions', () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} mode="create" questions={[requiredSelect]} onConfirm={onConfirm} />);
    fireEvent.click(screen.getByRole('button', { name: /can't go/i }));
    fireEvent.click(screen.getByRole('button', { name: /confirm/i }));
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({ status: RsvpStatus.CantGo }),
      expect.any(Function),
    );
  });
});

describe('RsvpBox payment confirmation gate', () => {
  const paidEvent = makePaidEvent();

  it('shows the payment step before confirming attending on a paid event', async () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} event={paidEvent} mode="create" onConfirm={onConfirm} />);
    await userEvent.click(screen.getByRole('button', { name: /^confirm$/i }));
    expect(onConfirm).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: /yes, i paid/i })).toBeInTheDocument();
  });

  it('submits with paidConfirmed after the payment step', async () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} event={paidEvent} mode="create" onConfirm={onConfirm} />);
    await userEvent.click(screen.getByRole('button', { name: /^confirm$/i }));
    await userEvent.click(screen.getByRole('button', { name: /yes, i paid/i }));
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({ status: RsvpStatus.Attending, paidConfirmed: true }),
      expect.any(Function),
    );
  });

  it('skips the payment step when joining the waitlist', async () => {
    const onConfirm = vi.fn();
    const event = makePaidEvent({ maxAttendees: 2, attendingCount: 2 });
    render(<RsvpBox {...base} event={event} mode="create" onConfirm={onConfirm} />);
    const confirmButton = screen.getAllByRole('button', { name: /^join the waitlist$/i }).at(-1);
    if (!confirmButton) throw new Error('expected a join the waitlist confirm button');
    await userEvent.click(confirmButton);
    expect(onConfirm).toHaveBeenCalledWith(
      expect.not.objectContaining({ paidConfirmed: true }),
      expect.any(Function),
    );
  });

  it('waitlists a +1 party without the payment step when only one spot is left', async () => {
    const onConfirm = vi.fn();
    const event = makePaidEvent({ maxAttendees: 2, attendingCount: 1, allowPlusOnes: true });
    render(<RsvpBox {...base} event={event} mode="create" onConfirm={onConfirm} />);
    await userEvent.click(screen.getByRole('button', { name: /^add \+1$/i }));
    const confirmButton = screen.getAllByRole('button', { name: /^join the waitlist$/i }).at(-1);
    if (!confirmButton) throw new Error('expected a join the waitlist confirm button');
    await userEvent.click(confirmButton);
    expect(screen.queryByRole('button', { name: /yes, i paid/i })).not.toBeInTheDocument();
    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({ hasPlusOne: true, status: RsvpStatus.Attending }),
      expect.any(Function),
    );
    expect(onConfirm).toHaveBeenCalledWith(
      expect.not.objectContaining({ paidConfirmed: true }),
      expect.any(Function),
    );
  });

  it('still gates an unpaid attendee who holds a seat at capacity', async () => {
    const onConfirm = vi.fn();
    const event = makePaidEvent({
      maxAttendees: 2,
      attendingCount: 2,
      myRsvp: RsvpServerStatus.Attending,
    });
    render(<RsvpBox {...base} event={event} mode="edit" onConfirm={onConfirm} />);
    await userEvent.click(screen.getByRole('button', { name: /^save$/i }));
    expect(onConfirm).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: /yes, i paid/i })).toBeInTheDocument();
  });

  it('skips the payment step for maybe', async () => {
    const onConfirm = vi.fn();
    render(
      <RsvpBox
        {...base}
        event={paidEvent}
        mode="create"
        initialStatus={RsvpStatus.Maybe}
        onConfirm={onConfirm}
      />,
    );
    await userEvent.click(screen.getByRole('button', { name: /^confirm$/i }));
    expect(onConfirm).toHaveBeenCalledOnce();
  });

  it('skips the payment step on a free event', async () => {
    const onConfirm = vi.fn();
    render(<RsvpBox {...base} mode="create" onConfirm={onConfirm} />);
    await userEvent.click(screen.getByRole('button', { name: /^confirm$/i }));
    expect(onConfirm).toHaveBeenCalledOnce();
  });

  it('skips the payment step when the viewer already confirmed', async () => {
    const onConfirm = vi.fn();
    render(
      <RsvpBox
        {...base}
        event={makePaidEvent({ myPaidConfirmed: true })}
        mode="edit"
        onConfirm={onConfirm}
      />,
    );
    await userEvent.click(screen.getByRole('button', { name: /^save$/i }));
    expect(onConfirm).toHaveBeenCalledOnce();
  });

  it('returns to the picker from the payment step', async () => {
    render(<RsvpBox {...base} event={paidEvent} mode="create" onConfirm={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: /^confirm$/i }));
    await userEvent.click(screen.getByRole('button', { name: /back/i }));
    expect(screen.getByRole('button', { name: /^confirm$/i })).toBeInTheDocument();
  });
});
