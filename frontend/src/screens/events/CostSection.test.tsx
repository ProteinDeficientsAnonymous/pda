import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { QuestionType } from '@/api/questionTypes';
import { RsvpServerStatus } from '@/models/event';
import { makePaidEvent } from '@/test/fixtures';

import { CostSection } from './EventMemberSection';

const meal = {
  id: 'meal',
  label: 'which meal?',
  fieldType: QuestionType.Select,
  options: ['burger', 'just hanging out'],
  optionPrices: [1200, 0],
  required: true,
};

describe('CostSection with option prices', () => {
  it('lists each option instead of the event price, and keeps the note', () => {
    render(
      <CostSection
        event={makePaidEvent({ price: '20', priceNote: 'cash is fine', rsvpQuestions: [meal] })}
      />,
    );
    expect(screen.getByText('which meal?')).toBeInTheDocument();
    expect(screen.getByText('burger · $12')).toBeInTheDocument();
    expect(screen.getByText('just hanging out · free')).toBeInTheDocument();
    expect(screen.getByText('cash is fine')).toBeInTheDocument();
    expect(screen.queryByText(/\$20/)).not.toBeInTheDocument();
  });

  it('shows with no event price or payment link', () => {
    render(
      <CostSection event={makePaidEvent({ price: '', venmoLink: '', rsvpQuestions: [meal] })} />,
    );
    expect(screen.getByText('burger · $12')).toBeInTheDocument();
  });

  it('prefills cashapp with my order, never the event price', () => {
    const event = makePaidEvent({ price: '20', cashappLink: '$host', rsvpQuestions: [meal] });
    const { rerender } = render(<CostSection event={event} />);
    expect(screen.getByRole('link', { name: 'cashapp' })).toHaveAttribute(
      'href',
      'https://cash.app/$host',
    );
    rerender(
      <CostSection
        event={{
          ...event,
          myRsvp: RsvpServerStatus.Attending,
          myQuestionnaireResponses: {
            meal: { label: 'which meal?', answer: 'burger', priceCents: 1200 },
          },
        }}
      />,
    );
    expect(screen.getByRole('link', { name: 'cashapp' })).toHaveAttribute(
      'href',
      'https://cash.app/$host/12',
    );
  });
});
