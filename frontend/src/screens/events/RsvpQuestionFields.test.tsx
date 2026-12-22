import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { RsvpQuestionFields } from './RsvpQuestionFields';
import type { RsvpQuestionDraft } from './rsvpQuestions';

const questions: RsvpQuestionDraft[] = [
  {
    id: 'q-text',
    label: 'notes',
    fieldType: 'textarea',
    options: [],
    required: false,
  },
  {
    id: 'q-one',
    label: 'transport',
    fieldType: 'select',
    options: ['car', 'bus'],
    required: true,
  },
  {
    id: 'q-multi',
    label: 'help with',
    fieldType: 'checkbox',
    options: ['setup', 'cleanup'],
    required: false,
  },
];

describe('RsvpQuestionFields', () => {
  it('marks optional free response in the label', () => {
    render(
      <RsvpQuestionFields questions={questions} answers={{}} onChange={vi.fn()} errors={{}} />,
    );
    expect(screen.getByLabelText('notes')).toBeInTheDocument();
  });

  it('renders select one as a select and reports changes', () => {
    const onChange = vi.fn();
    render(
      <RsvpQuestionFields questions={questions} answers={{}} onChange={onChange} errors={{}} />,
    );
    const select = screen.getByRole('combobox', { name: 'transport · required' });
    fireEvent.change(select, { target: { value: 'car' } });
    expect(onChange).toHaveBeenCalledWith('q-one', 'car');
  });

  it('toggles checkbox options as a list', () => {
    const onChange = vi.fn();
    render(
      <RsvpQuestionFields
        questions={questions}
        answers={{ 'q-multi': 'setup' }}
        onChange={onChange}
        errors={{}}
      />,
    );
    fireEvent.click(screen.getByRole('checkbox', { name: 'cleanup' }));
    expect(onChange).toHaveBeenCalledWith('q-multi', ['setup', 'cleanup']);
    fireEvent.click(screen.getByRole('checkbox', { name: 'setup' }));
    expect(onChange).toHaveBeenCalledWith('q-multi', []);
  });

  it('shows per-question errors', () => {
    render(
      <RsvpQuestionFields
        questions={questions}
        answers={{}}
        onChange={vi.fn()}
        errors={{ 'q-one': 'required' }}
      />,
    );
    expect(screen.getByText('required', { selector: 'p' })).toBeInTheDocument();
  });

  it('shows each price on its own option, with the live total', () => {
    const priced: RsvpQuestionDraft[] = [
      { ...questions[1]!, optionPrices: [500, 250] },
      { ...questions[2]!, optionPrices: [1000, 1250] },
    ];
    render(
      <RsvpQuestionFields
        questions={priced}
        answers={{ 'q-one': 'car', 'q-multi': ['setup', 'cleanup'] }}
        onChange={vi.fn()}
        errors={{}}
      />,
    );

    expect(screen.getByRole('option', { name: 'car · $5' })).toHaveValue('car');
    expect(screen.getByRole('option', { name: 'bus · $2.50' })).toHaveValue('bus');
    expect(screen.getByRole('checkbox', { name: 'setup · $10' })).toBeInTheDocument();
    expect(screen.getByRole('checkbox', { name: 'cleanup · $12.50' })).toBeInTheDocument();
    expect(screen.getByText('total: $27.50')).toBeInTheDocument();
  });

  it('shows no total when only one option can be picked', () => {
    render(
      <RsvpQuestionFields
        questions={[{ ...questions[1]!, optionPrices: [500, 0] }]}
        answers={{ 'q-one': 'car' }}
        onChange={vi.fn()}
        errors={{}}
      />,
    );
    expect(screen.queryByText(/total/)).not.toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'bus · free' })).toBeInTheDocument();
  });

  it('waits for a pick before showing a total', () => {
    render(
      <RsvpQuestionFields
        questions={[{ ...questions[2]!, optionPrices: [1000, 1250] }]}
        answers={{}}
        onChange={vi.fn()}
        errors={{}}
      />,
    );
    expect(screen.queryByText(/total/)).not.toBeInTheDocument();
  });

  it('saves the option without its price', () => {
    const onChange = vi.fn();
    render(
      <RsvpQuestionFields
        questions={[{ ...questions[2]!, optionPrices: [1000, 1250] }]}
        answers={{}}
        onChange={onChange}
        errors={{}}
      />,
    );
    fireEvent.click(screen.getByRole('checkbox', { name: 'cleanup · $12.50' }));
    expect(onChange).toHaveBeenCalledWith('q-multi', ['cleanup']);
  });

  it('shows no total without priced questions', () => {
    render(
      <RsvpQuestionFields questions={questions} answers={{}} onChange={vi.fn()} errors={{}} />,
    );
    expect(screen.queryByText(/total/)).not.toBeInTheDocument();
  });
});
