import { describe, expect, it } from 'vitest';

import { isLocationUrl, locationHref, locationLabel } from './location';

const GOOGLE_SHARE = 'https://maps.app.goo.gl/bzRY2igHNzcbdH1s9?g_st=ic';
const APPLE_SHARE = 'https://maps.apple.com/?address=95%20Prospect%20Park%20W&ll=40.67,-73.97';

describe('isLocationUrl', () => {
  it('detects pasted map links', () => {
    expect(isLocationUrl(GOOGLE_SHARE)).toBe(true);
    expect(isLocationUrl(`  ${APPLE_SHARE} `)).toBe(true);
  });

  it('treats addresses and bare text as not a url', () => {
    expect(isLocationUrl('123 Main St, Brooklyn, ny')).toBe(false);
    expect(isLocationUrl('maps.app.goo.gl/abc')).toBe(false);
    expect(isLocationUrl('meet at https://example.com or the park')).toBe(false);
  });
});

describe('locationHref', () => {
  it('opens a map link directly', () => {
    expect(locationHref(GOOGLE_SHARE)).toBe(GOOGLE_SHARE);
  });

  it('searches google maps for an address', () => {
    expect(locationHref('123 Main St, Brooklyn')).toBe(
      'https://www.google.com/maps/search/?api=1&query=123%20Main%20St%2C%20Brooklyn',
    );
  });
});

describe('locationLabel', () => {
  it('names the maps app for known map links', () => {
    expect(locationLabel(GOOGLE_SHARE)).toBe('open in google maps');
    expect(locationLabel('https://www.google.com/maps/place/x')).toBe('open in google maps');
    expect(locationLabel(APPLE_SHARE)).toBe('open in apple maps');
  });

  it('shows the real host for lookalike map domains', () => {
    expect(locationLabel('https://maps.google.evil.com/x')).toBe('maps.google.evil.com');
    expect(locationLabel('https://google.evil.com/maps')).toBe('google.evil.com');
  });

  it('falls back to the host for other links', () => {
    expect(locationLabel('https://www.example.com/where')).toBe('example.com');
  });

  it('shows the first segment of an address', () => {
    expect(locationLabel('123 Main St, Brooklyn, ny')).toBe('123 Main St');
  });
});
