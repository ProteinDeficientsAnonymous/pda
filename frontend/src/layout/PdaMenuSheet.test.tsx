import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';

import { useAuthStore } from '@/auth/store';
import { makeUser } from '@/test/fixtures';

import { PdaMenuSheet } from './PdaMenuSheet';

function renderMenu() {
  render(
    <MemoryRouter>
      <PdaMenuSheet open onClose={() => undefined} />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  useAuthStore.setState({ status: 'unauthed' });
});

describe('PdaMenuSheet', () => {
  it('shows suggestion box when authed', () => {
    useAuthStore.setState({ status: 'authed' });
    renderMenu();
    expect(screen.getByRole('button', { name: 'suggestion box' })).toBeInTheDocument();
  });

  it('shows idea walls right after suggestion box for people on a wall', () => {
    useAuthStore.setState({ status: 'authed', user: makeUser({ hasIdeaWalls: true }) });
    renderMenu();
    const labels = screen.getAllByRole('button').map((b) => b.textContent);
    expect(labels.indexOf('idea walls')).toBe(labels.indexOf('suggestion box') + 1);
  });

  it('hides idea walls from people on no wall', () => {
    useAuthStore.setState({ status: 'authed', user: makeUser({ hasIdeaWalls: false }) });
    renderMenu();
    expect(screen.queryByRole('button', { name: 'idea walls' })).not.toBeInTheDocument();
  });

  it('hides suggestion box when logged out', () => {
    renderMenu();
    expect(screen.queryByRole('button', { name: 'suggestion box' })).not.toBeInTheDocument();
  });
});
