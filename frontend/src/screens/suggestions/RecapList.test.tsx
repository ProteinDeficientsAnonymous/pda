import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { Recap } from '@/api/suggestions';

import { RecapList } from './RecapList';

const recap: Recap = {
  questionId: 'q1',
  questionText: 'what should we cook?',
  wallId: null,
  intro: 'thanks, everyone',
  items: [
    { text: 'more soup', status: 'thinking' },
    { text: 'bigger tables', status: 'trying' },
    { text: 'a shared playlist', status: 'done' },
  ],
  postedAt: new Date('2026-12-01T12:00:00Z'),
};

describe('RecapList', () => {
  it('renders nothing when there are no recaps', () => {
    const { container } = render(<RecapList recaps={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('shows the heading, question, intro and each item with its status label', () => {
    render(<RecapList recaps={[recap]} />);
    expect(screen.getByRole('heading', { name: 'what we heard' })).toBeInTheDocument();
    expect(screen.getByText('what should we cook?')).toBeInTheDocument();
    expect(screen.getByText('thanks, everyone')).toBeInTheDocument();
    expect(screen.getByText('more soup')).toBeInTheDocument();
    expect(screen.getByText('thinking about it')).toBeInTheDocument();
    expect(screen.getByText('trying it')).toBeInTheDocument();
    expect(screen.getByText('done')).toBeInTheDocument();
  });
});
