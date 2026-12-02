import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { TapedNote } from './TapedNote';

describe('TapedNote', () => {
  it('renders children on a paper card with tape', () => {
    const { container } = render(
      <TapedNote rotate="-rotate-1" className="extra">
        hello
      </TapedNote>,
    );
    expect(screen.getByText('hello')).toBeInTheDocument();
    const card = container.firstElementChild as HTMLElement;
    expect(card).toHaveClass('bg-paper', '-rotate-1', 'extra');
    expect(card.querySelector('.bg-tape')).not.toBeNull();
  });
});
