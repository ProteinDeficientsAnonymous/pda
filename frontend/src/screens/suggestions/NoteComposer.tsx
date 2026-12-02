import { useId, useState } from 'react';

import { extractApiErrorOr } from '@/api/apiErrors';
import { AuthReplaySkippedError } from '@/api/authReplaySkipped';
import { SUGGESTION_BODY_MAX, useSubmitSuggestion } from '@/api/suggestions';
import { Button } from '@/components/ui/Button';
import { Textarea } from '@/components/ui/Textarea';
import { Toggle } from '@/components/ui/Toggle';
import { cn } from '@/utils/cn';

interface Props {
  questionId: string | null;
  placeholder: string;
  onSent?: () => void;
}

export function NoteComposer({ questionId, placeholder, onSent }: Props) {
  const [body, setBody] = useState('');
  const [anonymous, setAnonymous] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const submit = useSubmitSuggestion();
  const textareaId = useId();

  function send() {
    const trimmed = body.trim();
    if (!trimmed) {
      setError('write a little something first');
      return;
    }
    setError(null);
    submit.mutate(
      { body: trimmed, questionId, anonymous },
      {
        onSuccess: () => {
          setSent(true);
          onSent?.();
        },
        onError: (err) => {
          setError(
            err instanceof AuthReplaySkippedError
              ? "you've been signed back in — tap send note again"
              : extractApiErrorOr(err, "couldn't send — try again"),
          );
        },
      },
    );
  }

  return (
    <div>
      <div
        aria-hidden={sent}
        inert={sent}
        className={cn(
          'grid transition-all duration-500 ease-in-out',
          sent ? 'grid-rows-[0fr] opacity-0' : 'grid-rows-[1fr] opacity-100',
        )}
      >
        <div className="overflow-hidden">
          <div className="bg-paper border-paper-line relative rounded-md border p-3 shadow-(--shadow-sm)">
            <span className="bg-tape absolute -top-2 left-6 h-4 w-16 -rotate-2 rounded-sm" />
            <Textarea
              id={textareaId}
              label="your note"
              placeholder={placeholder}
              value={body}
              maxLength={SUGGESTION_BODY_MAX}
              onChange={(e) => {
                setBody(e.target.value);
              }}
              className="bg-paper border-paper-line leading-7"
            />
            <Toggle
              label={anonymous ? 'keep it anonymous' : 'include my name'}
              checked={anonymous}
              onChange={setAnonymous}
            />
            {anonymous ? (
              <p className="text-muted-foreground text-xs">
                include your name if you'd like us to follow up
              </p>
            ) : null}
            {error ? (
              <p role="alert" className="text-destructive mt-1 text-sm">
                {error}
              </p>
            ) : null}
            <Button
              className="mt-2 rounded-full"
              onClick={send}
              disabled={submit.isPending || sent}
            >
              send note
            </Button>
          </div>
        </div>
      </div>
      {sent ? <p role="status">got it, thank you for sharing</p> : null}
    </div>
  );
}
