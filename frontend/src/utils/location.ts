export function isLocationUrl(location: string): boolean {
  return /^https?:\/\/\S+$/i.test(location.trim());
}

export function locationHref(location: string): string {
  if (isLocationUrl(location)) return location.trim();
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(location)}`;
}

const GOOGLE_MAPS_HOSTS = new Set(['maps.app.goo.gl', 'maps.google.com']);
const APPLE_MAPS_HOSTS = new Set(['maps.apple.com', 'maps.apple']);

function mapsAppName(url: URL): string | null {
  const host = url.hostname.replace(/^www\./, '');
  if (GOOGLE_MAPS_HOSTS.has(host)) return 'google maps';
  if (host === 'google.com' && url.pathname.startsWith('/maps')) return 'google maps';
  if (APPLE_MAPS_HOSTS.has(host)) return 'apple maps';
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
