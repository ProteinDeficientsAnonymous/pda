import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';

import { useAuthStore } from '@/auth/store';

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

  it('hides suggestion box when logged out', () => {
    renderMenu();
    expect(screen.queryByRole('button', { name: 'suggestion box' })).not.toBeInTheDocument();
  });
});
