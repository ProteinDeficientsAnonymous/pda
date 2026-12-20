import { describe, expect, it } from 'vitest';

import { addHeadingAnchors, slugify } from './headingAnchors';

describe('slugify', () => {
  it.each([
    ['Do I have to be vegan to join?', 'do-i-have-to-be-vegan-to-join'],
    ["What's a potluck?", 'whats-a-potluck'],
    ['Don’t   panic — really!', 'dont-panic-really'],
    ['Café & crème brûlée', 'cafe-creme-brulee'],
    ['  --edges--  ', 'edges'],
    ['🌱', 'section'],
  ])('%s → %s', (text, slug) => {
    expect(slugify(text)).toBe(slug);
  });
});

describe('addHeadingAnchors', () => {
  function parse(html: string) {
    const div = document.createElement('div');
    div.innerHTML = addHeadingAnchors(html);
    return div;
  }

  it('gives each h1–h3 a slug id and a link to itself', () => {
    const div = parse('<h2>Do I have to be vegan to join?</h2><p>yes</p><h3>Other</h3>');
    const h2 = div.querySelector('h2');
    expect(h2?.id).toBe('do-i-have-to-be-vegan-to-join');
    expect(h2?.querySelector('a.heading-anchor')?.getAttribute('href')).toBe(
      '#do-i-have-to-be-vegan-to-join',
    );
    expect(div.querySelector('h3')?.id).toBe('other');
  });

  it('makes duplicate headings unique', () => {
    const div = parse('<h2>Rides</h2><h2>Rides</h2><h2>Rides 2</h2><h2>Rides</h2>');
    expect([...div.querySelectorAll('h2')].map((h) => h.id)).toEqual([
      'rides',
      'rides-2',
      'rides-2-2',
      'rides-3',
    ]);
  });

  it('keeps the anchor out of the accessible name and tab order', () => {
    const anchor = parse('<h2>Rides</h2>').querySelector('a.heading-anchor');
    expect(anchor?.getAttribute('aria-hidden')).toBe('true');
    expect(anchor?.getAttribute('tabindex')).toBe('-1');
  });

  it('leaves other elements alone', () => {
    expect(addHeadingAnchors('<p>hi</p>')).toBe('<p>hi</p>');
  });
});
