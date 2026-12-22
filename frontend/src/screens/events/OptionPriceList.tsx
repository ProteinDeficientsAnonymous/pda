import type { EventRsvpQuestion } from '@/models/event';

import { isPricedQuestion, optionWithPrice } from './orderTotal';

export function OptionPriceList({ questions }: { questions: readonly EventRsvpQuestion[] }) {
  return questions.filter(isPricedQuestion).map((question) => (
    <div key={question.id} className="mb-3 text-sm">
      <p className="text-foreground-secondary mb-1 [overflow-wrap:anywhere]">{question.label}</p>
      <ul className="flex flex-col gap-1">
        {question.options.map((option) => (
          <li key={option} className="text-foreground [overflow-wrap:anywhere]">
            {optionWithPrice(question, option)}
          </li>
        ))}
      </ul>
    </div>
  ));
}
