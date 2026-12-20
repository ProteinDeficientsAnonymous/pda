export function isLocationUrl(location: string): boolean {
  return /^https?:\/\/\S+$/i.test(location.trim());
}

export function locationHref(location: string): string {
  if (isLocationUrl(location)) return location.trim();
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(location)}`;
}

function mapsAppName(url: URL): string | null {
  const host = url.hostname.replace(/^www\./, '');
  if (host === 'maps.app.goo.gl' || host === 'goo.gl' || host.startsWith('maps.google.')) {
    return 'google maps';
  }
  if (host.startsWith('google.') && url.pathname.startsWith('/maps')) return 'google maps';
  if (host === 'maps.apple.com' || host === 'maps.apple') return 'apple maps';
  return null;
}

export function locationLabel(location: string): string {
  if (!isLocationUrl(location)) return location.split(', ')[0] ?? location;
  try {
    const url = new URL(location.trim());
    const app = mapsAppName(url);
    return app ? `open in ${app}` : url.hostname.replace(/^www\./, '').toLowerCase();
  } catch {
    return location;
  }
}
