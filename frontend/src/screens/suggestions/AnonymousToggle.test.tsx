import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { AnonymousToggle } from './AnonymousToggle';

const HINT = "when toggled off, we'll submit with your name and profile";

describe('AnonymousToggle', () => {
  it.each([true, false])('keeps the same label and hint when checked=%s', (checked) => {
    render(<AnonymousToggle checked={checked} onChange={vi.fn()} />);
    expect(screen.getByText('keep it anonymous')).toBeInTheDocument();
    expect(screen.getByRole('switch', { description: HINT })).toHaveAttribute(
      'aria-checked',
      String(checked),
    );
  });

  it('flips the switch', () => {
    const onChange = vi.fn();
    render(<AnonymousToggle checked onChange={onChange} />);
    fireEvent.click(screen.getByRole('switch'));
    expect(onChange).toHaveBeenCalledWith(false);
  });
});
