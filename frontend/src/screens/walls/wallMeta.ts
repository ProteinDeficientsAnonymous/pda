import type { IdeaWallSummary } from '@/api/ideaWalls';
import { formatEventTime } from '@/utils/datetime';

export function wallMetaLine(wall: IdeaWallSummary): string {
  const notes = `${String(wall.noteCount)} ${wall.noteCount === 1 ? 'note' : 'notes'}`;
  if (!wall.isOpen) return `closed · ${notes}`;
  if (!wall.closesAt) return notes;
  return `closes ${formatEventTime(wall.closesAt, 'MMM d').toLowerCase()} · ${notes}`;
}
