import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { searchLocations } from '@/api/geocode';

import { LocationField } from './LocationField';

vi.mock('@/api/geocode', () => ({ searchLocations: vi.fn().mockResolvedValue([]) }));

describe('LocationField', () => {
  it('keeps a pasted map link without searching or waiting for blur', () => {
    const onChange = vi.fn();
    render(
      <LocationField
        label="location"
        value=""
        latitude={null}
        longitude={null}
        onChange={onChange}
      />,
    );
    const link = 'https://maps.app.goo.gl/bzRY2igHNzcbdH1s9?g_st=ic';

    fireEvent.change(screen.getByLabelText('location'), { target: { value: link } });

    expect(onChange).toHaveBeenCalledWith({ location: link, latitude: null, longitude: null });
    expect(searchLocations).not.toHaveBeenCalled();
  });
});
