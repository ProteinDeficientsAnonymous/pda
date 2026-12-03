import { type IdeaWallDetail, useToggleWallVote, type WallNote } from '@/api/ideaWalls';
import { useSetNoteHidden } from '@/api/ideaWallsAdmin';
import { cn } from '@/utils/cn';

interface Props {
  wall: IdeaWallDetail;
  note: WallNote;
}

export function WallNoteActions({ wall, note }: Props) {
  const vote = useToggleWallVote(wall.id);
  const setHidden = useSetNoteHidden(wall.id);
  return (
    <span className="flex items-center gap-2">
      {wall.canManage ? (
        <button
          type="button"
          className="underline"
          disabled={setHidden.isPending}
          onClick={() => {
            setHidden.mutate({ noteId: note.id, hidden: !note.hidden });
          }}
        >
          {note.hidden ? 'unhide' : 'hide'}
        </button>
      ) : null}
      <button
        type="button"
        aria-pressed={note.votedByMe}
        disabled={!wall.isOpen || vote.isPending}
        onClick={() => {
          vote.mutate({ noteId: note.id, voted: !note.votedByMe });
        }}
        className={cn(
          'rounded-full border px-2 py-0.5',
          note.votedByMe ? 'border-brand-600 bg-brand-600 text-brand-on' : 'border-border-strong',
        )}
      >
        +{String(note.voteCount)} same
      </button>
    </span>
  );
}
