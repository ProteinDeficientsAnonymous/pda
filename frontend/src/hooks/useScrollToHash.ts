import { useEffect, useRef } from 'react';

// the browser's own hash scroll fires before async content renders, so redo it once the content is in
export function useScrollToHash(ready: boolean): void {
  const done = useRef(false);
  useEffect(() => {
    if (!ready || done.current) return;
    done.current = true;
    let id: string;
    try {
      id = decodeURIComponent(window.location.hash.slice(1));
    } catch {
      return;
    }
    if (id) document.getElementById(id)?.scrollIntoView();
  }, [ready]);
}
