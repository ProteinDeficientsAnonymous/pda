export const HEADING_ANCHOR_CLASS = 'heading-anchor';

export function slugify(text: string): string {
  const slug = text
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/['’]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
  return slug || 'section';
}

function uniqueSlug(base: string, used: Set<string>): string {
  let slug = base;
  for (let n = 2; used.has(slug); n++) slug = `${base}-${String(n)}`;
  used.add(slug);
  return slug;
}

export function addHeadingAnchors(html: string): string {
  const template = document.createElement('template');
  template.innerHTML = html;
  const used = new Set<string>();
  for (const heading of template.content.querySelectorAll('h1, h2, h3')) {
    const id = uniqueSlug(slugify(heading.textContent), used);
    heading.id = id;
    const anchor = document.createElement('a');
    anchor.className = HEADING_ANCHOR_CLASS;
    anchor.href = `#${id}`;
    anchor.textContent = '#';
    // mouse-only affordance: keeps "#" out of the heading's accessible name and the tab order
    anchor.setAttribute('aria-hidden', 'true');
    anchor.tabIndex = -1;
    heading.append(anchor);
  }
  return template.innerHTML;
}
