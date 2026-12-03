import { useId, useState } from 'react';

import { extractApiErrorOr } from '@/api/apiErrors';
import { AuthReplaySkippedError } from '@/api/authReplaySkipped';
import { usePostWallNote, WALL_NOTE_MAX } from '@/api/ideaWalls';
import { Button } from '@/components/ui/Button';
import { Textarea } from '@/components/ui/Textarea';
import { Toggle } from '@/components/ui/Toggle';
import { TapedNote } from '@/screens/suggestions/TapedNote';

export function WallNoteForm({ wallId }: { wallId: string }) {
  const fieldId = useId();
  const [body, setBody] = useState('');
  // Named by default: on a small invite-only wall an anonymous note is easy to attribute anyway.
  const [anonymous, setAnonymous] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const post = usePostWallNote(wallId);

  function send() {
    const trimmed = body.trim();
    if (!trimmed) {
      setError('write a little something first');
      return;
    }
    setError(null);
    post.mutate(
      { body: trimmed, anonymous },
      {
        onSuccess: () => {
          // keep anything typed while the post was in flight
          setBody((current) => (current.trim() === trimmed ? '' : current));
        },
        onError: (err) => {
          setError(
            err instanceof AuthReplaySkippedError
              ? "you've been signed back in — tap post to the wall again"
              : extractApiErrorOr(err, "couldn't post — try again"),
          );
        },
      },
    );
  }

  return (
    <section className="mt-10">
      <h2 className="mb-4 text-base font-medium">add your idea</h2>
      <TapedNote>
        <Textarea
          id={fieldId}
          label="your idea"
          value={body}
          maxLength={WALL_NOTE_MAX}
          onChange={(e) => {
            setBody(e.target.value);
          }}
          className="bg-paper border-paper-line bg-[linear-gradient(transparent_27px,var(--color-paper-line)_27px)] bg-size-[100%_28px] bg-local bg-position-[0_8px] leading-7"
        />
        <Toggle
          label={anonymous ? 'keep it anonymous' : 'include my name'}
          checked={anonymous}
          onChange={setAnonymous}
        />
        {error ? (
          <p role="alert" className="text-destructive mt-1 text-sm">
            {error}
          </p>
        ) : null}
        <Button className="mt-2 rounded-full" onClick={send} disabled={post.isPending}>
          post to the wall
        </Button>
      </TapedNote>
    </section>
  );
}
