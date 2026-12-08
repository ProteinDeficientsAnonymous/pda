import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AdminQuestion, InboxItem } from '@/api/suggestionsAdmin';

import SuggestionsAdminScreen from './SuggestionsAdminScreen';

const useInbox = vi.fn();
const item = (o: Partial<InboxItem>): InboxItem => ({
  id: 'i1',
  body: 'more tofu',
  questionId: null,
  questionText: null,
  authorName: null,
  createdAt: new Date('2026-03-05T05:00:00Z'),
  ...o,
});
const question = { id: 'q1', text: 'what to cook?' } as AdminQuestion;

vi.mock('@/api/suggestionsAdmin', async (orig) => ({
  ...(await orig<object>()),
  useSuggestionInbox: (id: string): unknown => useInbox(id),
  useSuggestionQuestions: () => ({ data: [question] }),
}));

describe('SuggestionsAdminScreen', () => {
  beforeEach(() => {
    useInbox.mockReset();
    useInbox.mockReturnValue({
      data: [
        item({}),
        item({
          id: 'i2',
          body: 'hi',
          authorName: 'sam',
          createdAt: new Date('2026-03-06T19:30:00Z'),
        }),
      ],
      isPending: false,
      isError: false,
    });
  });

  it('copies the public suggestion box link', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    render(<SuggestionsAdminScreen />);
    await userEvent.click(screen.getByRole('button', { name: 'copy suggestion box link' }));
    expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/suggestions`);
  });

  it('shows anonymous rows with a day only and named rows with a time', () => {
    render(<SuggestionsAdminScreen />);
    expect(screen.getByText('anonymous', { exact: false })).toHaveTextContent(
      'plain box · anonymous · mar 5',
    );
    expect(screen.getByText('anonymous', { exact: false })).not.toHaveTextContent(/\d:\d\d/);
    expect(screen.getByText('sam', { exact: false })).toHaveTextContent('mar 6, 2:30 pm');
  });

  it.each([
    [{ isPending: true }, 'loading…'],
    [{ isError: true }, "couldn't load suggestions — try refreshing"],
    [{ data: [] }, 'nothing here yet'],
  ])('renders the %o state', (state, text) => {
    useInbox.mockReturnValue({ data: [], isPending: false, isError: false, ...state });
    render(<SuggestionsAdminScreen />);
    expect(screen.getByText(text)).toBeInTheDocument();
  });

  it('queries with the chosen filter', async () => {
    render(<SuggestionsAdminScreen />);
    expect(useInbox).toHaveBeenLastCalledWith('all');
    await userEvent.selectOptions(screen.getByLabelText('filter'), 'q1');
    expect(useInbox).toHaveBeenLastCalledWith('q1');
  });
});
