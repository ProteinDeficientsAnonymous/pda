import type { ReactNode } from 'react';

import type { WallNote } from '@/api/ideaWalls';
import { cn } from '@/utils/cn';

const TILTS = ['-rotate-1', 'rotate-0', 'rotate-1'] as const;

// Stable per note so the wall doesn't reshuffle between renders (or screenshots).
export function noteTilt(id: string): string {
  let sum = 0;
  for (const ch of id) sum += ch.charCodeAt(0);
  return TILTS[sum % TILTS.length] ?? 'rotate-0';
}

interface Props {
  note: WallNote;
  actions?: ReactNode;
}

export function WallNoteCard({ note, actions }: Props) {
  return (
    <article
      className={cn(
        'bg-paper border-paper-line relative flex flex-col gap-3 rounded-md border p-3 pt-4 shadow-(--shadow-sm)',
        noteTilt(note.id),
        note.hidden && 'opacity-50',
      )}
    >
      <span
        aria-hidden="true"
        className="bg-tape absolute -top-2 left-1/2 h-3 w-12 -translate-x-1/2 rotate-2 rounded-sm"
      />
      {note.hidden ? <span className="text-muted text-xs">hidden</span> : null}
      <p className="text-sm whitespace-pre-line">{note.body}</p>
      <footer className="text-muted mt-auto flex items-center justify-between gap-2 text-xs">
        <span>{note.authorName ?? 'anonymous'}</span>
        {actions}
      </footer>
    </article>
  );
}
