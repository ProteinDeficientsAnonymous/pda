import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { Event } from '@/models/event';
import { renderWithProviders } from '@/test/render';

import { LocationSection } from './EventMemberSection';

describe('LocationSection', () => {
  it('shows the apt/unit line under the address', () => {
    const event = { location: '18 Willow St, Brooklyn', locationDetail: 'apt 4b' } as Event;
    renderWithProviders(<LocationSection event={event} />);
    expect(screen.getByRole('link')).toHaveTextContent('18 Willow St');
    expect(screen.getByText('apt 4b')).toBeInTheDocument();
  });

  it('omits the apt/unit line when blank', () => {
    const event = { location: '18 Willow St', locationDetail: '' } as Event;
    const { container } = renderWithProviders(<LocationSection event={event} />);
    expect(container.querySelector('p')).toBeNull();
  });
});
