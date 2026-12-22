import { describe, expect, it } from 'vitest';

import { QuestionType } from '@/api/questionTypes';
import type { EventRsvpQuestion } from '@/models/event';

import { orderLabel, orderTotalCents, savedOrderLabel, savedOrderTotalCents } from './orderTotal';

const meal: EventRsvpQuestion = {
  id: 'meal',
  label: 'meal',
  fieldType: QuestionType.Select,
  options: ['bowl', 'plate'],
  optionPrices: [1200, 1850],
  required: true,
};
const extras: EventRsvpQuestion = {
  id: 'extras',
  label: 'extras',
  fieldType: QuestionType.Checkbox,
  options: ['drink', 'dessert'],
  optionPrices: [300, 450],
  required: false,
};
const notes: EventRsvpQuestion = {
  id: 'notes',
  label: 'notes',
  fieldType: QuestionType.Textarea,
  options: [],
  required: false,
};

describe('orderTotalCents', () => {
  it('is null without a priced question', () => {
    expect(orderTotalCents([notes], { notes: 'hi' })).toBeNull();
  });

  it('adds the picked option and every ticked option', () => {
    expect(
      orderTotalCents([meal, extras, notes], { meal: 'plate', extras: ['drink', 'dessert'] }),
    ).toBe(2600);
  });

  it('is zero before anything is picked', () => {
    expect(orderTotalCents([meal], {})).toBe(0);
  });
});

describe('savedOrderTotalCents', () => {
  it('prefers the price saved with the answer', () => {
    expect(
      savedOrderTotalCents([meal], { meal: { label: 'meal', answer: 'plate', priceCents: 1500 } }),
    ).toBe(1500);
  });

  it("falls back to today's prices for answers saved before pricing", () => {
    expect(savedOrderTotalCents([meal], { meal: { label: 'meal', answer: 'bowl' } })).toBe(1200);
  });

  it('keeps a saved price after its question is deleted', () => {
    expect(
      savedOrderTotalCents([notes], { gone: { label: 'old', answer: 'x', priceCents: 900 } }),
    ).toBe(900);
  });

  it('is null when nothing is priced', () => {
    expect(savedOrderTotalCents([notes], { notes: { label: 'notes', answer: 'hi' } })).toBeNull();
  });
});

describe('orderLabel', () => {
  it('names a single pick, and totals several', () => {
    expect(orderLabel([meal, notes], { meal: 'bowl' })).toBe('bowl · $12');
    expect(orderLabel([extras], { extras: ['drink', 'dessert'] })).toBe('total: $7.50');
    expect(orderLabel([meal, extras], { meal: 'bowl' })).toBe('total: $12');
  });

  it('is empty until something priced is picked', () => {
    expect(orderLabel([meal, notes], { notes: 'hi' })).toBeNull();
    expect(orderLabel([extras], { extras: [] })).toBeNull();
  });
});

describe('savedOrderLabel', () => {
  const saved = (label: string, answer: string, priceCents?: number) => ({
    label,
    answer,
    ...(priceCents === undefined ? {} : { priceCents }),
  });

  it('keeps the price a single pick was ordered at', () => {
    expect(savedOrderLabel([meal], { meal: saved('meal', 'bowl', 900) })).toBe('bowl · $9');
  });

  it('totals an order that includes a since-removed question', () => {
    const responses = { meal: saved('meal', 'bowl', 1200), old: saved('old', 'x', 500) };
    expect(savedOrderLabel([meal], responses)).toBe('total: $17');
  });

  it('is empty when nothing priced was picked', () => {
    expect(savedOrderLabel([extras, notes], { notes: saved('notes', 'hi') })).toBeNull();
  });
});
