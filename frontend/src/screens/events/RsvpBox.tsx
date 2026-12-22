import { useEffect, useRef, useState } from 'react';

import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { RsvpStatusPicker } from '@/components/ui/RsvpStatusPicker';
import { type Event, goingWouldWaitlist, type RsvpInputStatus, RsvpStatus } from '@/models/event';

import { orderLabel, orderTotalCents } from './orderTotal';
import { PaymentConfirmStep } from './PaymentConfirmStep';
import { RsvpCommentField } from './RsvpCommentField';
import { RsvpQuestionFields } from './RsvpQuestionFields';
import {
  isAnswerFilled,
  missingRequiredQuestionIds,
  type RsvpAnswerValue,
  type RsvpQuestionDraft,
  rsvpQuestionsApplyToStatus,
} from './rsvpQuestions';
import { usePaymentGate } from './usePaymentGate';

interface ConfirmArgs {
  status: RsvpInputStatus;
  comment?: string;
  hasPlusOne: boolean;
  paidConfirmed?: boolean;
  questionnaireResponses: Record<string, RsvpAnswerValue>;
}

interface Props {
  open: boolean;
  mode: 'create' | 'edit';
  event: Event;
  initialStatus: RsvpInputStatus;
  initialHasPlusOne: boolean;
  allowPlusOnes: boolean;
  // Shown in place of the +1 button when allowPlusOnes is false, so the missing option isn't silent.
  plusOneNote?: string | null;
  allowComment?: boolean;
  // Already in line: "going" keeps their place rather than joining the waitlist.
  onWaitlist?: boolean;
  busy?: boolean;
  error?: string | null;
  questions?: readonly RsvpQuestionDraft[];
  initialAnswers?: Readonly<Record<string, RsvpAnswerValue | undefined>>;
  // openPaymentStep: for when the server asks for payment the client didn't predict.
  onConfirm: (args: ConfirmArgs, openPaymentStep: () => void) => void;
  onRemove?: (() => void) | undefined;
  onClose: () => void;
}

export function RsvpBox({
  open,
  mode,
  event,
  initialStatus,
  initialHasPlusOne,
  allowPlusOnes,
  plusOneNote = null,
  allowComment,
  onWaitlist = false,
  busy = false,
  error = null,
  questions = [],
  initialAnswers = {},
  onConfirm,
  onRemove,
  onClose,
}: Props) {
  const [status, setStatus] = useState<RsvpInputStatus>(initialStatus);
  const [comment, setComment] = useState('');
  const [hasPlusOne, setHasPlusOne] = useState(initialHasPlusOne);
  const [showPayment, setShowPayment] = useState(false);
  const [answers, setAnswers] = useState<Record<string, RsvpAnswerValue | undefined>>(() => ({
    ...initialAnswers,
  }));
  const [questionErrors, setQuestionErrors] = useState<Record<string, string | undefined>>({});
  const detailsRef = useRef<HTMLDivElement>(null);
  const scrollToErrorRef = useRef(false);

  useEffect(() => {
    if (!scrollToErrorRef.current) return;
    scrollToErrorRef.current = false;
    detailsRef.current
      ?.querySelector<HTMLElement>('[aria-invalid="true"], [role="alert"]')
      ?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }, [questionErrors]);
  const needsPaymentFor = usePaymentGate(event);

  const showComment = allowComment ?? mode === 'create';
  const showPlusOne = allowPlusOnes;
  const wouldWaitlist = goingWouldWaitlist(event, hasPlusOne);
  const joiningWaitlist = status === RsvpStatus.Attending && wouldWaitlist && !onWaitlist;
  const showQuestions = questions.length > 0 && rsvpQuestionsApplyToStatus(status);

  function filledQuestionnaireResponses(): Record<string, RsvpAnswerValue> {
    const next: Record<string, RsvpAnswerValue> = {};
    if (!showQuestions) return next;
    for (const q of questions) {
      const value = answers[q.id];
      if (value !== undefined && isAnswerFilled(value)) {
        next[q.id] = value;
      }
    }
    return next;
  }

  function submit(paidConfirmed: boolean) {
    const trimmed = comment.trim();
    const args: ConfirmArgs = {
      status,
      hasPlusOne,
      questionnaireResponses: filledQuestionnaireResponses(),
    };
    if (showComment && trimmed) args.comment = trimmed;
    if (paidConfirmed) args.paidConfirmed = true;
    onConfirm(args, () => {
      setShowPayment(true);
    });
  }

  function confirm() {
    if (showQuestions) {
      const missing = missingRequiredQuestionIds(questions, answers);
      if (missing.length > 0) {
        const next: Record<string, string | undefined> = {};
        for (const id of missing) next[id] = 'required';
        setQuestionErrors(next);
        scrollToErrorRef.current = true;
        return;
      }
    }
    setQuestionErrors({});
    if (needsPaymentFor(status, hasPlusOne)) {
      setShowPayment(true);
      return;
    }
    submit(false);
  }

  return (
    <Dialog open={open} onClose={onClose} title="rsvp">
      {showPayment ? (
        <PaymentConfirmStep
          event={event}
          busy={busy}
          orderTotalCents={orderTotalCents(questions, answers)}
          orderLabel={orderLabel(questions, answers)}
          onConfirm={() => {
            submit(true);
          }}
          onBack={() => {
            setShowPayment(false);
          }}
        />
      ) : (
        <div className="flex max-h-[min(70vh,32rem)] flex-col gap-4">
          <div data-testid="rsvp-status-controls" className="flex shrink-0 flex-col gap-4">
            <RsvpStatusPicker
              value={status}
              onSelect={setStatus}
              disabled={busy}
              labelFor={(s, defaultLabel) =>
                s === RsvpStatus.Attending
                  ? attendingLabel(onWaitlist, wouldWaitlist, defaultLabel)
                  : defaultLabel
              }
            />

            {showPlusOne ? (
              <div className="flex justify-center">
                <Button
                  type="button"
                  variant={hasPlusOne ? 'primary' : 'secondary'}
                  onClick={() => {
                    setHasPlusOne(!hasPlusOne);
                  }}
                  disabled={busy}
                >
                  {hasPlusOne ? 'remove +1' : 'add +1'}
                </Button>
              </div>
            ) : null}
            {!showPlusOne && plusOneNote ? (
              <p className="text-muted text-center text-sm">{plusOneNote}</p>
            ) : null}
          </div>

          {showQuestions || showComment ? (
            <div
              ref={detailsRef}
              data-testid="rsvp-details-scroll"
              className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto pe-1"
            >
              {showQuestions ? (
                <RsvpQuestionFields
                  questions={questions}
                  answers={answers}
                  errors={questionErrors}
                  disabled={busy}
                  onChange={(questionId, value) => {
                    setAnswers((prev) => ({ ...prev, [questionId]: value }));
                    setQuestionErrors((prev) => {
                      if (!prev[questionId]) return prev;
                      const { [questionId]: _removed, ...rest } = prev;
                      return rest;
                    });
                  }}
                />
              ) : null}

              {showComment ? <RsvpCommentField value={comment} onChange={setComment} /> : null}
            </div>
          ) : null}

          {Object.keys(questionErrors).length > 0 ? (
            <p role="alert" className="text-destructive shrink-0 text-sm">
              please answer the required questions above to continue
            </p>
          ) : null}

          {error ? (
            <p role="alert" className="text-destructive shrink-0 text-sm">
              {error}
            </p>
          ) : null}

          <div className="border-border flex shrink-0 items-center justify-between gap-2 border-t pt-3">
            {mode === 'edit' && onRemove ? (
              <Button type="button" variant="secondary" onClick={onRemove} disabled={busy}>
                remove rsvp
              </Button>
            ) : (
              <span />
            )}
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={onClose} disabled={busy}>
                cancel
              </Button>
              <Button type="button" onClick={confirm} disabled={busy}>
                {confirmLabel(mode, joiningWaitlist)}
              </Button>
            </div>
          </div>
        </div>
      )}
    </Dialog>
  );
}

function attendingLabel(onWaitlist: boolean, wouldWaitlist: boolean, defaultLabel: string): string {
  if (onWaitlist) return 'stay on the waitlist';
  if (wouldWaitlist) return 'join the waitlist';
  return defaultLabel;
}

function confirmLabel(mode: 'create' | 'edit', joiningWaitlist: boolean): string {
  if (joiningWaitlist) return 'join the waitlist';
  if (mode === 'edit') return 'save';
  return 'confirm';
}
