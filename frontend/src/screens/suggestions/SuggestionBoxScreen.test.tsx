import { fireEvent, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { apiClient } from '@/api/client';
import { renderWithProviders } from '@/test/render';

import SuggestionBoxScreen from './SuggestionBoxScreen';

vi.mock('@/api/client');

const mockedGet = vi.mocked(apiClient.get);

function box(questions: { id: string; text: string; closes_at: string | null }[]) {
  mockedGet.mockResolvedValueOnce({ data: { questions, recaps: [] } });
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe('SuggestionBoxScreen', () => {
  it('shows a heading and plain composer when there are no questions', async () => {
    box([]);
    renderWithProviders(<SuggestionBoxScreen />);
    expect(
      await screen.findByRole('heading', { level: 1, name: "what's on your mind?" }),
    ).toBeInTheDocument();
    expect(screen.queryByText('or tell us anything')).not.toBeInTheDocument();
    expect(screen.queryByText('we have a couple questions for you')).not.toBeInTheDocument();
    expect(screen.getByPlaceholderText('a suggestion, a worry, a thank you…')).toBeInTheDocument();
  });

  it('shows question notes, the divider and the plain composer', async () => {
    box([
      { id: 'q1', text: 'first?', closes_at: '2026-12-15T17:00:00Z' },
      { id: 'q2', text: 'second?', closes_at: null },
    ]);
    renderWithProviders(<SuggestionBoxScreen />);
    expect(await screen.findByText('we have a couple questions for you')).toBeInTheDocument();
    expect(screen.getByText('closes dec 15')).toBeInTheDocument();
    expect(screen.getByText('or tell us anything')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: "what's on your mind?" })).not.toBeInTheDocument();
    expect(screen.getByPlaceholderText('a suggestion, a worry, a thank you…')).toBeInTheDocument();
  });

  it('expands only the tapped question', async () => {
    box([
      { id: 'q1', text: 'first?', closes_at: null },
      { id: 'q2', text: 'second?', closes_at: null },
    ]);
    renderWithProviders(<SuggestionBoxScreen />);
    fireEvent.click(await screen.findByRole('button', { name: /first\?/ }));
    expect(screen.getByRole('button', { name: /first\?/ })).toHaveAttribute(
      'aria-expanded',
      'true',
    );
    expect(screen.getByRole('button', { name: /second\?/ })).toHaveAttribute(
      'aria-expanded',
      'false',
    );
    const [firstAnswer, secondAnswer] = screen.getAllByPlaceholderText('your answer…');
    expect(firstAnswer).toBeVisible();
    expect(secondAnswer).not.toBeVisible();
  });

  it('shows an error when the box fails to load', async () => {
    mockedGet.mockRejectedValueOnce(new Error('boom'));
    renderWithProviders(<SuggestionBoxScreen />);
    expect(await screen.findByRole('alert')).toHaveTextContent("couldn't load the suggestion box");
  });
});
