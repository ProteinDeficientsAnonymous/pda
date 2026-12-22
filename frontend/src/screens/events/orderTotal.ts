import { QuestionType } from '@/api/questionTypes';
import { checkboxValues } from '@/components/questions/checkboxAnswer';
import type { EventRsvpQuestion, QuestionnaireAnswer, QuestionnaireSnapshot } from '@/models/event';
import { formatCents } from '@/utils/orderPrice';

import { isAnswerFilled } from './rsvpQuestions';

type Answers = Readonly<Record<string, QuestionnaireAnswer | undefined>>;

export function isPricedQuestion(question: EventRsvpQuestion): boolean {
  return Boolean(question.optionPrices?.length);
}

export function answerPriceCents(
  question: EventRsvpQuestion,
  answer: QuestionnaireAnswer | undefined,
): number {
  const prices = question.optionPrices ?? [];
  if (prices.length === 0 || answer === undefined) return 0;
  const chosen =
    question.fieldType === QuestionType.Checkbox ? checkboxValues(answer) : [String(answer).trim()];
  return chosen.reduce((sum, option) => sum + (prices[question.options.indexOf(option)] ?? 0), 0);
}

function withPrice(text: string, cents: number): string {
  return `${text} · ${cents === 0 ? 'free' : formatCents(cents)}`;
}

export function optionWithPrice(question: EventRsvpQuestion, option: string): string {
  if (!isPricedQuestion(question)) return option;
  return withPrice(option, question.optionPrices?.[question.options.indexOf(option)] ?? 0);
}

/** return(null): guests can pick more than one priced thing, so picks add up to a total. */
export function singlePickQuestion(
  questions: readonly EventRsvpQuestion[],
): EventRsvpQuestion | null {
  const [first, ...rest] = questions.filter(isPricedQuestion);
  return first?.fieldType === QuestionType.Select && rest.length === 0 ? first : null;
}

/** return(null): nothing priced has been picked. */
export function orderLabel(
  questions: readonly EventRsvpQuestion[],
  answers: Answers,
): string | null {
  if (!questions.some((q) => isPricedQuestion(q) && isAnswerFilled(answers[q.id]))) return null;
  const total = orderTotalCents(questions, answers) ?? 0;
  const single = singlePickQuestion(questions);
  return single ? withPrice(String(answers[single.id]).trim(), total) : totalLabel(total);
}

export function totalLabel(cents: number): string {
  return `total: ${formatCents(cents)}`;
}

/** return(null): no priced question, so the event's own price applies. */
export function orderTotalCents(
  questions: readonly EventRsvpQuestion[],
  answers: Answers,
): number | null {
  const priced = questions.filter(isPricedQuestion);
  if (priced.length === 0) return null;
  return priced.reduce((sum, q) => sum + answerPriceCents(q, answers[q.id]), 0);
}

/** Saved answers keep the price they were ordered at; ones saved before pricing use today's. */
export function savedOrderTotalCents(
  questions: readonly EventRsvpQuestion[],
  responses: Readonly<Record<string, QuestionnaireSnapshot>>,
): number | null {
  const byId = new Map(questions.map((q) => [q.id, q]));
  let total = questions.some(isPricedQuestion) ? 0 : null;
  for (const [id, snap] of Object.entries(responses)) {
    const question = byId.get(id);
    const cents =
      snap.priceCents ??
      (question && isPricedQuestion(question) ? answerPriceCents(question, snap.answer) : null);
    if (cents !== null) total = (total ?? 0) + cents;
  }
  return total;
}

export function savedOrderLabel(
  questions: readonly EventRsvpQuestion[],
  responses: Readonly<Record<string, QuestionnaireSnapshot>>,
): string | null {
  const total = savedOrderTotalCents(questions, responses);
  if (total === null) return null;
  const pricedIds = new Set(questions.filter(isPricedQuestion).map((q) => q.id));
  const picks = Object.entries(responses).filter(
    ([id, snap]) => isAnswerFilled(snap.answer) && (snap.priceCents != null || pricedIds.has(id)),
  );
  const [pick] = picks;
  if (!pick) return null;
  const isSinglePick = picks.length === 1 && pick[0] === singlePickQuestion(questions)?.id;
  return isSinglePick ? withPrice(String(pick[1].answer).trim(), total) : totalLabel(total);
}
