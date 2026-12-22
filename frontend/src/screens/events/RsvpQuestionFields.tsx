import { QuestionField } from '@/components/questions/QuestionField';

import { optionWithPrice, orderLabel, singlePickQuestion } from './orderTotal';
import type { RsvpAnswerValue, RsvpQuestionDraft } from './rsvpQuestions';

interface Props {
  questions: readonly RsvpQuestionDraft[];
  answers: Readonly<Record<string, RsvpAnswerValue | undefined>>;
  onChange: (questionId: string, value: RsvpAnswerValue) => void;
  errors: Readonly<Record<string, string | undefined>>;
  disabled?: boolean;
}

/** RSVP answers reuse the shared QuestionField so survey/RSVP UX stays aligned. */
export function RsvpQuestionFields({
  questions,
  answers,
  onChange,
  errors,
  disabled = false,
}: Props) {
  if (questions.length === 0) return null;
  const total = singlePickQuestion(questions) ? null : orderLabel(questions, answers);

  return (
    <div className="flex flex-col gap-4">
      {questions.map((question) => (
        <QuestionField
          key={question.id}
          question={question}
          value={answers[question.id] ?? ''}
          onChange={(v) => {
            onChange(question.id, typeof v === 'string' || Array.isArray(v) ? v : '');
          }}
          error={errors[question.id]}
          readOnly={disabled}
          optionLabel={(option) => optionWithPrice(question, option)}
        />
      ))}
      {total === null ? null : <p className="text-foreground text-sm font-medium">{total}</p>}
    </div>
  );
}
