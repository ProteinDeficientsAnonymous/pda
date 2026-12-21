import { fireEvent, render, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { HtmlContent } from './HtmlContent';

describe('HtmlContent', () => {
  it('renders allowed markup', () => {
    const { container } = render(<HtmlContent html="<p>hello <strong>world</strong></p>" />);
    expect(container.querySelector('strong')?.textContent).toBe('world');
  });

  it('strips script tags', () => {
    const { container } = render(<HtmlContent html='<p>ok</p><script>alert("x")</script>' />);
    expect(container.querySelector('script')).toBeNull();
    expect(container.textContent).toContain('ok');
  });

  it('strips inline event handlers', () => {
    const { container } = render(<HtmlContent html='<a href="#" onclick="alert(1)">click</a>' />);
    const anchor = container.querySelector('a');
    expect(anchor).not.toBeNull();
    expect(anchor?.getAttribute('onclick')).toBeNull();
  });

  it('strips javascript: URLs', () => {
    const { container } = render(<HtmlContent html='<a href="javascript:alert(1)">x</a>' />);
    const anchor = container.querySelector('a');
    // DOMPurify drops the unsafe href attribute entirely rather than rewriting it.
    const href = anchor?.getAttribute('href') ?? '';
    expect(href).not.toMatch(/^javascript:/i);
  });

  it('strips iframes', () => {
    const { container } = render(
      <HtmlContent html='<p>a</p><iframe src="https://evil.example"></iframe>' />,
    );
    expect(container.querySelector('iframe')).toBeNull();
  });

  it('adds heading ids only when asked', () => {
    const html = '<h2>Rides</h2>';
    const plain = render(<HtmlContent html={html} />);
    expect(plain.container.querySelector('h2')?.id).toBe('');
    const anchored = render(<HtmlContent html={html} anchorHeadings />);
    expect(anchored.container.querySelector('h2')?.id).toBe('rides');
  });

  it('copies the section link when its anchor is clicked', async () => {
    window.history.replaceState({}, '', '/faq');
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    const { container } = render(<HtmlContent html="<h2>Rides</h2>" anchorHeadings />);
    const anchor = container.querySelector('a.heading-anchor');
    if (!anchor) throw new Error('missing anchor');

    fireEvent.click(anchor);

    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/faq#rides`);
    });
  });
});
