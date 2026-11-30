import { fireEvent, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { renderWithProviders } from '@/test/render';

import { QuestionNote } from './QuestionNote';

vi.mock('@/api/client');

const base = { id: 'q1', text: 'what should we cook?' };

describe('QuestionNote', () => {
  it('shows a lowercase close date and the tap prompt', () => {
    renderWithProviders(
      <QuestionNote question={{ ...base, closesAt: new Date('2026-12-15T17:00:00Z') }} />,
    );
    expect(screen.getByText('closes dec 15')).toBeInTheDocument();
    expect(screen.getByText('tap to answer')).toBeInTheDocument();
  });

  it('omits the close date when none is set', () => {
    renderWithProviders(<QuestionNote question={{ ...base, closesAt: null }} />);
    expect(screen.queryByText(/closes/)).not.toBeInTheDocument();
  });

  it('expands and collapses its composer', () => {
    renderWithProviders(<QuestionNote question={{ ...base, closesAt: null }} />);
    const toggle = screen.getByRole('button', { name: /what should we cook/ });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByRole('button', { name: 'send note' })).not.toBeInTheDocument();
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByRole('button', { name: 'send note' })).toBeInTheDocument();
    fireEvent.click(toggle);
    expect(screen.queryByRole('button', { name: 'send note' })).not.toBeInTheDocument();
  });
});
