import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { AnonymousToggle } from './AnonymousToggle';

const TIP = "we'll include your name and profile information with this note";

describe('AnonymousToggle', () => {
  it('keeps the same label whether on or off', () => {
    const { rerender } = render(<AnonymousToggle checked onChange={vi.fn()} />);
    expect(screen.getByText('keep it anonymous')).toBeInTheDocument();
    rerender(<AnonymousToggle checked={false} onChange={vi.fn()} />);
    expect(screen.getByText('keep it anonymous')).toBeInTheDocument();
    expect(screen.getByText('turn off to submit with your name')).toBeInTheDocument();
  });

  it('describes the switch with the hint', () => {
    render(<AnonymousToggle checked onChange={vi.fn()} />);
    expect(
      screen.getByRole('switch', { description: 'turn off to submit with your name' }),
    ).toBeInTheDocument();
  });

  it('shows the tooltip on tap and hides it on escape', () => {
    render(<AnonymousToggle checked onChange={vi.fn()} />);
    const info = screen.getByRole('button', { name: 'what turning it off shares' });
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    fireEvent.click(info);
    expect(screen.getByRole('tooltip')).toHaveTextContent(TIP);
    expect(info).toHaveAttribute('aria-expanded', 'true');
    fireEvent.keyDown(info, { key: 'Escape' });
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });

  it('shows the tooltip on hover', () => {
    render(<AnonymousToggle checked onChange={vi.fn()} />);
    const info = screen.getByRole('button', { name: 'what turning it off shares' });
    fireEvent.mouseEnter(info);
    expect(screen.getByRole('tooltip')).toHaveTextContent(TIP);
    fireEvent.mouseLeave(info);
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });

  it('flips the switch', () => {
    const onChange = vi.fn();
    render(<AnonymousToggle checked onChange={onChange} />);
    fireEvent.click(screen.getByRole('switch'));
    expect(onChange).toHaveBeenCalledWith(false);
  });
});
